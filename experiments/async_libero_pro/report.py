"""Summarise official logical timing plus measured host time. Run from the batch directory."""
import csv,json,math,statistics,os,sys,subprocess,hashlib
from pathlib import Path as P
from collections import Counter
from statistics import mean,median
def write(file,rows):
    p=P(file+'.csv')
    q=p.with_suffix('.tmp')
    with q.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    q.replace(p)
def load(q):return json.loads(P(q).read_text())
def report():
    manifest=load('paired240.json')
    pre={x['key']:x for x in map(json.loads,P('scenes.jsonl').read_text().splitlines())}
    assert len(pre)==len(manifest)==240 and len(set(map(tuple,manifest)))==240
    episodes=[];turns=[];videos=[]
    check='--check-video' in sys.argv
    if check:P('verified').mkdir(exist_ok=True)
    for suite,t,i in manifest:
        k=f'{suite}_t{t}_tr{i}'
        file=P('records',k+'.json')
        if not file.exists():continue
        r=load(file)
        assert r['key']==k and [r['suite'],r['task_id'],r['trial_id']]==[suite,t,i]
        assert pre[k]['instruction']==r['instruction']
        e=load(P('events',k+'.json'))
        assert len(e)==r['num_turns']
        assert abs(sum(a['wait_ms'] for a in e)-r['idle_ms'])<.001
        assert abs(r['execution_steps']*50+r['idle_ms']-r['episode_ms'])<.001
        for field in ('execution_steps','idle_steps','provisional_steps','braking_steps'):
            assert sum(a[field] for a in e)==r[field]
        base,variant=suite.rsplit('_',1)
        ref=dict(key=k,suite=base,perturbation=variant,task=t,trial=i,success=int(r['success']))
        rr=[]
        for j,a in enumerate(e,1):
            assert a['turn']==j and a['wait_ms']>=-0.001
            u=a['update'];p=a.get('forecast',{})
            rr.append(dict(**ref,turn=j,update_ms=u['ms'],forecast_ms=p.get('ms',''),
                inference_ms=u['ms']+p.get('ms',0),wait_ms=a['wait_ms'],execution_steps=a['execution_steps'],
                idle_steps=a['idle_steps'],provisional_steps=a['provisional_steps'],braking_steps=a['braking_steps'],
                outcome=a['outcome'],update_tokens=u['tokens'],forecast_tokens=p.get('tokens',''),
                update_valid=u['valid'],forecast_valid=p.get('valid',''),forecast_delay_ms=a.get('forecast_delay_ms',''),
                update_wall_ms=a['update_wall_ms'],forecast_wall_ms=a.get('forecast_wall_ms','')))
        turns.extend(rr)
        episodes.append(dict(**ref,reason=r['end_reason'],turns=len(rr),avg_inference_ms=mean(x['inference_ms'] for x in rr),
            wait_s=r['idle_ms']/1000,execution_s=r['execution_steps']*.05,episode_s=r['episode_ms']/1000,wall_s=r['wall_s'],
            idle_steps=r['idle_steps'],execution_steps=r['execution_steps'],
            same_images=int(pre[k]['initial_images']==r['initial_images']),instruction=r['instruction']))
        if check:
            f=P(r['video'])
            v=P('verified',k+'.json')
            state=[f.stat().st_size,f.stat().st_mtime_ns]
            if v.exists() and load(v)['state']==state:meta=load(v)
            else:
                probe=os.environ.get('FFPROBE','ffprobe')
                cmd=[probe,'-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=codec_name,width,height,avg_frame_rate,nb_read_frames','-of','json',str(f)]
                res=subprocess.run(cmd,check=True,capture_output=True)
                assert not res.stderr,(k,res.stderr[:240])
                z=json.loads(res.stdout)['streams'][0]
                assert z['width']==z['height']==512 and z['avg_frame_rate']=='20/1' and z['codec_name']=='h264',z
                meta=dict(state=state,frames=int(z['nb_read_frames']),sha256=hashlib.sha256(f.read_bytes()).hexdigest())
                v.write_text(json.dumps(meta))
            assert meta['frames']==1+r['idle_steps']+r['execution_steps'],(k,meta,r)
            videos.append(dict(**ref,file=str(f),size=state[0],frames=meta['frames'],video_s=meta['frames']/20,sha256=meta['sha256']))
    if not episodes:return
    def group(name,rows):
        keys={x['key'] for x in rows}
        ts=[x for x in turns if x['key'] in keys]
        updates=[x['update_ms'] for x in ts]
        forecasts=[x['forecast_ms'] for x in ts if x['forecast_ms']!='']
        inf=[x['inference_ms'] for x in ts]
        n=len(rows)
        return dict(group=name,episodes=n,successes=sum(x['success'] for x in rows),rate_pct=100*mean(x['success'] for x in rows),
             turns=len(ts),avg_turns=len(ts)/n,update_ms=mean(updates),forecast_ms=mean(forecasts) if forecasts else '',
             inference_ms=mean(inf),p50_ms=median(inf),p95_ms=sorted(inf)[math.ceil(.95*len(inf))-1],
             requests=len(updates+forecasts),request_ms=mean(updates+forecasts),wait_ms_per_turn=mean(x['wait_ms'] for x in ts),
             wait_s=mean(x['wait_s'] for x in rows),episode_s=mean(x['episode_s'] for x in rows),
             wall_s=mean(x['wall_s'] for x in rows),total_wall_s=sum(x['wall_s'] for x in rows),
             steps=sum(x['execution_steps']+x['idle_steps'] for x in rows),same_images=sum(x['same_images'] for x in rows))
    groups=[group('all',episodes)]
    for field in ['perturbation','suite','trial']:
        for value in sorted({x[field] for x in episodes}):
            groups.append(group(str(value),[x for x in episodes if x[field]==value]))
    write('summary',groups);write('episodes',episodes);write('turns',turns)
    if check:write('videos',videos)
    print(json.dumps(groups[0]),Counter(x['reason'] for x in episodes),'videos',len(videos))
    if '--final' in sys.argv:assert len(episodes)==len(videos)==240
if __name__=='__main__':report()
