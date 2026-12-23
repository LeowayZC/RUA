import csv, json, sys, hashlib, time, os
from pathlib import Path
root=Path(__file__).resolve().parent
rows = [(x['suite'],int(x['task']),int(x['trial'])) for x in csv.DictReader(open('manifest.csv'))]
assert len(rows)==len(set(rows))==240
assert len({(k,t) for k,t,_ in rows})==80
assert {i for k,t,i in rows}=={20,21,22}
payload=json.dumps(rows,indent=1)
digest="ce25682bbff2528715b311b094a99eddd48cc030b9e9423c44309e277d00520b"
payload+="\n"
assert hashlib.sha256(payload.encode()).hexdigest()==digest
Path("paired240.json").write_text(payload)
if "--manifest-only" in sys.argv:sys.exit()
sys.path.insert(0,str(root/'AsyncRUA'))
from asyncrua.libero import simulator
work=Path(os.environ['WORK_DIR'])
with simulator(work,'libero_pro') as sim,open('scenes.jsonl','w',buffering=1) as f:
    for i,(suite,task,trial) in enumerate(json.load(open('paired240.json')),1):
        obs=sim(suite=suite,task=task,trial=trial)
        assert len(obs['frames'])==2 and all(x.shape==(512,512,3) and x.std()>1 for k,x in obs['frames'])
        print(json.dumps(dict(key=f'{suite}_t{task}_tr{trial}',initial_images=[hashlib.sha256(x.tobytes()).hexdigest() for k,x in obs['frames']],instruction=obs['instruction'])),file=f)
        if i%20==0:print(time.ctime(),i,flush=True)
print('all complete',flush=True)
