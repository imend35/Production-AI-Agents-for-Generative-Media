"""Run from Module 3 code in the course checkout."""
import json,time,math
from datetime import datetime,UTC
from pathlib import Path

def remaining(rows,done):
    return [r for r in rows if r['id'] not in done]

def recovery(before,after,drawn):
    return dict(regenerated_count=len(set(before)&set(drawn)),
                changed_ids=sorted(i for i,v in before.items() if after.get(i,{}).get('sha256')!=v['sha256']))

async def run(batch, orders, budget, hourly, input_price, output_price, reserve, minutes=120, minimum=.8):
    import batch_jobs as bj
    from spot_resume import fingerprints,drawn_order_ids,cancel_and_wait,job_info,picture_keys,finished_time,save_json
    from batch_costs import review_picture
    from module2 import live_judge
    assert all(math.isfinite(x) and x>0 for x in (budget,hourly,input_price,output_price,reserve,minutes))
    assert 0<=minimum<=1 and reserve<budget
    assert len(orders)==len(set(r['id'] for r in orders))==200
    if any(batch.folder.iterdir()) or batch.s3.list_objects_v2(Bucket=batch.bucket,Prefix=batch.prefix+'/',MaxKeys=1).get('KeyCount'):
        raise ValueError('Existing run. Inspect receipts before doing anything else.')
    judge=live_judge()
    evidence=dict(budget=budget,hourly=hourly,input_per_million=input_price,output_per_million=output_price,
                  reserve=reserve,minutes=minutes,minimum=minimum,attempts=[])
    save_json(batch,'evidence.json',evidence)
    s=dict(records=200,completed_records=0,outcome='running',job_ids=[],peak_parallel_jobs=0,
           actual_wall_min=None,total_cost_usd=0,accepted_illustrations=0,reviewed_illustrations=0,
           completed_before_interruption=[],generated_on_resume=[],regenerated_count=None)
    start=time.monotonic()
    evidence['start_utc']=datetime.now(UTC).isoformat()
    elapsed=lambda:time.monotonic()-start
    saved={}
    cost=0.
    class Stop(Exception): pass
    def save():
        s.update(actual_wall_min=round(elapsed()/60,4),total_cost_usd=round(cost,7),completed_records=len(saved))
        for name,data in [('evidence.json',evidence),('summary.json',s)]:
            (batch.folder/name).write_text(json.dumps(data,indent=2))
            save_json(batch,name,data)
    def attempt(label,rows):
        nonlocal cost
        available=budget-cost-(reserve if not s['reviewed_illustrations'] else 0)
        seconds=min(3600,int(minutes*60-elapsed()),int(available*3600/hourly))
        if seconds<60: raise Stop('deadline or remaining budget below one minute')
        old=bj.JOB_TIMEOUT
        try:
            bj.JOB_TIMEOUT=f'{seconds//60}m'
            jid=batch.submit(label,rows)
        finally:
            bj.JOB_TIMEOUT=old
        s['job_ids'].append(jid)
        print(label,jid,flush=True)
        try:
            while True:
                state=job_info(jid)['status']['state']
                if state in bj.TERMINAL: break
                if elapsed()>=minutes*60: break
                if label=='first' and sum(1 for _ in picture_keys(batch,label))>=5: break
                time.sleep(4)
        finally:
            state=cancel_and_wait(jid,label)
            observed=datetime.now(UTC)
            job=job_info(jid)
            created=datetime.fromisoformat(job['metadata']['created_at'])
            try: end=finished_time(batch,label,job)
            except ValueError: end=observed
            fee=(end-created).total_seconds()*hourly/3600
            cost+=fee
            evidence['attempts'].append(dict(label=label,id=jid,state=state,created=created.isoformat(),end=end.isoformat(),usd=fee))
        pics=fingerprints(batch,label)
        if pics or job['status'].get('started_at') or state=='COMPLETED': s['peak_parallel_jobs']=1
        for i in pics: saved.setdefault(i,(label,jid))
        evidence[label]=pics
        save()
        return pics
    try:
        first=attempt('first',orders[:25])
        s['completed_before_interruption']=sorted(first)
        save()
        if not 0<len(first)<25: raise Stop('no partial checkpoint')
        attempt('resume',remaining(orders[:25],first))
        drawn=drawn_order_ids(batch,'resume')
        s['generated_on_resume']=sorted(drawn)
        after=fingerprints(batch,'first')
        evidence['after']=after
        result=recovery(first,after,drawn)
        s['regenerated_count']=result['regenerated_count']
        if result['changed_ids']:
            evidence['changed_ids']=result['changed_ids']
            for i in first.keys()-after.keys():
                if i not in evidence['resume']: saved.pop(i,None)
            raise Stop('original fingerprints changed')
        if elapsed()>=minutes*60 or cost+reserve>budget: raise Stop('deadline or review reserve')
        order=next(r for r in orders if r['id'] in first)
        label,jid=saved[order['id']]
        brief=f"Storybook scene: {order['prompt']}\nMust show a young person visibly using {order['wish']}. No lettering, logos or watermark."
        review=await review_picture(batch,label,jid,order,judge,brief=brief)
        evidence['review']=review
        cost+=(review['tokens_in']*input_price+review['tokens_out']*output_price)/1e6
        if review['verdict'] in ('INVALID','MISSING'): raise Stop('sample unavailable')
        s.update(reviewed_illustrations=1,accepted_illustrations=int(review['verdict']=='PASS'))
        save()
        if s['accepted_illustrations']<minimum: raise Stop('sample below minimum pass rate')
        for i in range(25,200,25):
            attempt(f'group-{i//25+1:02}',orders[i:i+25])
        s['outcome']='complete' if len(saved)==200 else 'partial: inspect attempts'
        if elapsed()>minutes*60 or cost>budget: s['outcome']+=' (limit exceeded)'
    except Stop as exc: s['outcome']=str(exc)
    except BaseException as exc:
        s['outcome']='incomplete: verify jobs, billing and evidence before submission / '+type(exc).__name__
        raise
    finally:
        save()
    return s
