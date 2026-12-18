"""Recovery after the Gemma 400. Run from the existing HW3 notebook."""
import base64,json,time
from pathlib import Path
from datetime import datetime,UTC
from types import SimpleNamespace

class SingleMessageJudge:
    async def run(self,parts,*,usage):
        from module2 import judge_model,INSTRUCTIONS,Review,VISION_MODEL
        brief,png=parts
        url="data:image/png;base64,"+base64.b64encode(png.data).decode()
        answer=await judge_model().client.with_options(max_retries=0,timeout=90).chat.completions.create(
            model=VISION_MODEL,temperature=0,
            messages=[dict(role="user",content=[
                dict(type="text",text=INSTRUCTIONS+"\n"+brief+"\nReturn JSON with verdict (PASS or RETRY), problems (string array), fix (string)."),
                dict(type="image_url",image_url=dict(url=url))])],
            response_format={"type":"json_schema","json_schema":{"name":"review","schema":Review.model_json_schema()}})
        if answer.usage is None:
            raise RuntimeError("No usage receipt; check Token Factory before retrying")
        usage.input_tokens=answer.usage.prompt_tokens
        usage.output_tokens=answer.usage.completion_tokens
        return SimpleNamespace(output=Review.model_validate_json(answer.choices[0].message.content))

async def finish(batch,orders,*,live=False):
    import batch_jobs as bj
    from spot_resume import fingerprints,drawn_order_ids,cancel_and_wait,job_info,finished_time,save_json
    from batch_costs import review_picture
    read=lambda name:json.loads((batch.folder/name).read_text())
    evidence,s=read('evidence.json'),read('summary.json')
    attempts=evidence['attempts']
    if [a['label'] for a in attempts]!=['first','pause02','resume'] or s['job_ids']!=[a['id'] for a in attempts] or s['reviewed_illustrations'] or list(batch.folder.glob('group-*-job.json')):
        raise RuntimeError("State changed. Inspect summary and Jobs before continuing.")
    if len(orders)!=200 or len({r['id'] for r in orders})!=200 or bj.read_rows(Path('orders.csv'))!=orders:
        raise ValueError("Orders changed")
    ids=[r['id'] for r in orders]
    saved={}
    for a,expected in zip(attempts,[ids[:25],ids[25:30],ids[30:50]]):
        label=a['label']
        pics=fingerprints(batch,label)
        if set(pics)!=set(expected) or any(pics[i]['sha256']!=evidence[label][i]['sha256'] for i in expected):
            raise RuntimeError('PNG or hash mismatch: '+label)
        saved.update({i:(label,a['id']) for i in expected})
    first=evidence['pause02']
    drawn=drawn_order_ids(batch,'resume')
    overlap=set(first)&drawn
    print('Verified PNGs:',len(saved),'| unchanged SHA-256: 50/50')
    print('Before:',sorted(first),'| Drawn:',sorted(drawn),'| Redraws:',len(overlap))
    if drawn!=set(ids[30:50]) or s['regenerated_count']!=len(overlap):
        raise RuntimeError('Check timings and summary')
    budget,hourly,input_price,output_price,reserve,minutes,minimum=[evidence[k] for k in ('budget','hourly','input_per_million','output_per_million','reserve','minutes','minimum')]
    cost=sum(a['usd'] for a in attempts)
    elapsed=lambda:(datetime.now(UTC)-datetime.fromisoformat(evidence['start_utc'])).total_seconds()
    print('Remaining minutes:',round(minutes-elapsed()/60,1),'| GPU estimate USD:',round(cost,4))
    if not live: return
    if elapsed()<0 or elapsed()>minutes*60-60 or cost+reserve>=budget:
        raise ValueError('Check clock, deadline and remaining budget')
    for name in ['summary.json','evidence.json']:
        p=batch.folder/('before-judge-'+name)
        if not p.exists(): p.write_bytes((batch.folder/name).read_bytes())
    judge=SingleMessageJudge()
    s['outcome']='running'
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
        order=next(r for r in orders if r['id'] in first)
        label,jid=saved[order['id']]
        brief=f"Storybook scene: {order['prompt']}\nMust show a young person visibly using {order['wish']}. No lettering, logos or watermark."
        review=await review_picture(batch,label,jid,order,judge,brief=brief)
        print('Judge:',review['verdict'],review.get('reasons',[]))
        evidence['review']=review
        cost+=(review['tokens_in']*input_price+review['tokens_out']*output_price)/1e6
        if review['verdict'] in ('INVALID','MISSING'): raise Stop('sample unavailable')
        s.update(reviewed_illustrations=1,accepted_illustrations=int(review['verdict']=='PASS'))
        save()
        if s['accepted_illustrations']<minimum: raise Stop('sample below minimum pass rate')
        for i in range(50,200,25):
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
