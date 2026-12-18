import json
from pathlib import Path
p=Path(__file__).parent
s=json.loads((p/'summary.json').read_text())
e=json.loads((p/'recovery.json').read_text())
a,b=map(set,[s['completed_before_interruption'],s['generated_on_resume']])
assert len(a)==5 and len(b)==20 and len(a&b)==s['regenerated_count']==0
assert set(e['before'])==a and e['before']==e['after']
assert len(e['hashes'])==s['completed_records']==50
import hashlib
for f in (p/'samples').glob('*.png'):
    assert hashlib.sha256(f.read_bytes()).hexdigest()==e['hashes'][f.stem]
print('Verified IDs, unchanged fingerprints and sample PNGs.')
