"""Unmodified AsyncRUA model & schedule. Observe returned Prediction times and official episode statistics."""
import sys, os, json, time, asyncio, hashlib, math, datetime
from pathlib import Path as P
D=P(__file__).resolve().parent
sys.path.insert(0,str(D/'AsyncRUA'))
from asyncrua.libero import simulator,episodes
from asyncrua.adapters import DEFAULT_ADAPTER,load_adapter
from asyncrua.schedules import AsyncRUA
work=P(os.environ['WORK_DIR'])
selection=[tuple(e) for e in json.loads((D/'paired240.json').read_text())]
assert len(set(selection))==len(selection)==240 and set(selection)<=set(episodes('libero_pro'))
def key(e):return f'{e[0]}_t{e[1]}_tr{e[2]}'
def frozen():
    for line in (D/'frozen.sha').read_text().splitlines():
        sha,name=line.split('  ',1)
        assert hashlib.sha256((D/'AsyncRUA'/name).read_bytes()).hexdigest()==sha,name
def meta(r):
    return dict(ms=r.duration_ms,tokens=len(r.tokens),fields=r.fields,valid=r.command is not None,command=r.command)
class Observer:
    def __init__(self,engine,sim):
        self.engine=engine
        self.sim=sim
    def reset(self,instruction):
        self.log=[];self.instruction=instruction
        return self.engine.reset(instruction)
    async def correct_command(self,state,frames,draft):
        if not self.log:
            self.frame_hash=[hashlib.sha256(x.tobytes()).hexdigest() for k,x in frames]
        begin=time.perf_counter()
        r=await self.engine.correct_command(state,frames,draft)
        ms=1000*(time.perf_counter()-begin)
        self.log.append(dict(turn=len(self.log)+1,state=state,draft=len(draft),update=meta(r),update_wall_ms=ms))
        return r
    async def forecast_command(self,target):
        begin=time.perf_counter()
        r=await self.engine.forecast_command(target)
        ms=1000*(time.perf_counter()-begin)
        self.log[-1].update(forecast=meta(r),forecast_wall_ms=ms)
        return r
    def step(self,**args):
        r=self.sim(**args)
        if 'action' in args:
            # The upstream caller provides the leftover forecast time and the simulated wait.
            schedule=sys._getframe(1).f_locals
            delay=schedule['delay_ms']
            paused=schedule['paused']
            before=r['idle_before_ms']
            if not paused and before<delay:wait=before
            elif args['provisional'] is not None:wait=delay+r['idle_after_ms']
            elif args['update_ms']>2000:wait=delay+args['update_ms']
            else:wait=before+(delay if paused else 0)
            self.log[-1].update(wait_ms=wait,forecast_delay_ms=delay,
                **{k:r[k] for k in ('execution_steps','idle_steps','provisional_steps','braking_steps','outcome')})
        return r
def save(path,val):
    q=path.with_suffix('.tmp')
    q.write_text(json.dumps(val,ensure_ascii=False,allow_nan=False)+'\n');q.replace(path)
def stamp():return datetime.datetime.now().isoformat(timespec='seconds')
async def main():
    frozen()
    for sub in ('videos','records','events'): (D/sub).mkdir(exist_ok=True)
    adapter,model=load_adapter(DEFAULT_ADAPTER,os.environ['MODEL'],work)
    with simulator(work,'libero_pro') as sim:
        print(stamp(),'sim ready',flush=True)
        policy=adapter(model,use_command_correction=True)
        try:
            await policy.warmup()
            print(stamp(),'warmup complete',flush=True)
            monitor=Observer(policy,sim)
            schedule=AsyncRUA(monitor)
            for i,e in enumerate(selection,1):
                if (D/'HOLD').exists():break
                frozen()
                k=key(e);path=D/'records'/(k+'.json')
                if path.exists():continue
                v=D/'videos'/(k+'.mp4')
                if v.exists():raise RuntimeError('Retain incomplete file separately first '+str(v))
                print(stamp(),i,k,'start',flush=True)
                start=time.monotonic()
                result=await schedule.run(monitor.step,e,video=str(v))
                wall=time.monotonic()-start
                if result['end_reason']=='invalid_command':
                    prior=sum(x['wait_ms'] for x in monitor.log[:-1])
                    monitor.log[-1].update(wait_ms=result['idle_ms']-prior,execution_steps=0,idle_steps=0,provisional_steps=0,braking_steps=0,outcome='invalid_command')
                save(D/'events'/(k+'.json'),monitor.log)
                assert len(monitor.log)==result['num_turns']
                assert abs(sum(x['wait_ms'] for x in monitor.log)-result['idle_ms'])<0.001
                assert abs(result['episode_ms']-result['execution_steps']*50-result['idle_ms'])<.001
                result.update(key=k,method='AsyncRUA',model=P(model).name,wall_s=wall,
                    instruction=monitor.instruction,initial_images=monitor.frame_hash,video=str(v),at=stamp())
                save(path,result)
                print(stamp(),i,k,result['end_reason'],result['num_turns'],round(result['episode_ms']/1000,3),round(wall,2),flush=True)
            frozen()
        finally:policy.close()
if __name__=='__main__':asyncio.run(main())
