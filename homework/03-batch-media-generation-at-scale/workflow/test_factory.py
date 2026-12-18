import asyncio,csv,sys,tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch,AsyncMock
from factory_hw3 import run,recovery
with open('orders.csv',encoding='utf8') as f: orders=list(csv.DictReader(f))
jobs={}
def submit(label,rows):
    jobs[label]=[r['id'] for r in rows]
    return label
def pics(b,label):
    return {i:{'sha256':i} for i in jobs[label][:5 if label=='first' else None]}
def status(j):
    return dict(metadata=dict(created_at='2026-01-01T00:00:00+00:00'),status=dict(state='RUNNING' if j=='first' else 'COMPLETED'))
from datetime import datetime
sr=NS(fingerprints=pics,drawn_order_ids=lambda b,l:set(jobs[l]),cancel_and_wait=lambda j,l:'CANCELLED' if l=='first' else 'COMPLETED',job_info=status,picture_keys=lambda b,l:pics(b,l),finished_time=lambda *a:datetime.fromisoformat('2026-01-01T00:01:00+00:00'),save_json=lambda *a:None)
with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,dict(spot_resume=sr,batch_jobs=NS(TERMINAL={'COMPLETED'},JOB_TIMEOUT='1h'),module2=NS(live_judge=lambda:None),batch_costs=NS(review_picture=AsyncMock(return_value=dict(verdict='PASS',tokens_in=100,tokens_out=50))))):
    b=NS(folder=Path(d),bucket='mock',prefix='mock',s3=NS(list_objects_v2=lambda **kw:{}),submit=submit)
    s=asyncio.run(run(b,orders,10,2,1,2,.1))
    assert (len(jobs),len(jobs['resume']),s['completed_records'],s['regenerated_count'],s['total_cost_usd'])==(9,20,200,0,.3002)
    assert recovery(pics(b,'first'),{},['k01'])==dict(regenerated_count=1,changed_ids=jobs['first'][:5])
    print('Offline simulation OK')
