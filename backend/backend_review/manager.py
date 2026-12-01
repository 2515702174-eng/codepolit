import asyncio
import time
from contextlib import suppress
from .registry import RUNNERS
from .adapters import read_contract
from .repository import coverage


class ReviewManager:
    def __init__(self,repository):self.repository=repository;self.wake=asyncio.Event()
    async def start(self):
        self.repository.initialize()
        self.worker=asyncio.create_task(self.run())
    async def close(self):
        self.worker.cancel()
        with suppress(asyncio.CancelledError):await self.worker
    async def run(self):
        while True:
            self.wake.clear()
            task=self.repository.claim()
            if not task:
                try:await asyncio.wait_for(self.wake.wait(),30)
                except asyncio.TimeoutError:pass
                continue
            await asyncio.sleep(0)
            tid=task['taskId'];started=time.monotonic()
            ticks=0
            def checkpoint():
                nonlocal ticks
                ticks+=1
                if time.monotonic()-started>self.repository.settings.task_timeout_seconds:raise TimeoutError()
                if ticks%64==0:
                    with self.repository.repo.connect() as db:row=db.execute('SELECT status FROM backend_reviews WHERE id=?',(tid,)).fetchone()
                    if not row or row[0]!='running':raise RuntimeError('task_stopped')
            try:
                material=self.repository.material(tid)
                parsed={}
                if material:
                    if material['openapi'] is not None:parsed=await asyncio.to_thread(read_contract,material['openapi'],checkpoint)
                    parsed.update(limitations=material['limitations'],referenceCount=material['referenceCount'])
                results=[];findings=[];timed_out=False
                for rule_id in task['checks']:
                    if timed_out:result=dict(ruleId=rule_id,outcome='not_tested',reasonCode='task_budget_exceeded')
                    elif material is None:result=dict(ruleId=rule_id,outcome='not_tested',reasonCode='material_expired')
                    else:
                        try:
                            checkpoint()
                            result,extra=await asyncio.to_thread(RUNNERS[rule_id],material,checkpoint)
                            parsed.update(extra)
                        except Exception as exc:
                            timed_out=isinstance(exc,TimeoutError)
                            result=dict(ruleId=rule_id,outcome='error',reasonCode='task_budget_exceeded' if timed_out else 'execution_error')
                    for finding in result.pop('findings',[]):
                        finding.update(id=f'{tid}-{len(findings)+1}',taskId=tid);findings.append(finding)
                    results.append(result)
                    current=self.repository.transition(tid,('running',),results=list(results),findings=list(findings),coverage=coverage(results,len(task['checks'])),**parsed)
                    if current is None:break
                outcomes={r['outcome'] for r in results}
                status='timeout' if timed_out else 'failed' if outcomes=={'error'} else 'partial' if outcomes & {'error','not_tested','inconclusive'} else 'completed'
                changes=dict(status=status,reasonCode='task_budget_exceeded' if timed_out else 'coverage_incomplete' if status=='partial' else 'execution_error' if status=='failed' else None)
            except Exception as exc:
                timed_out=isinstance(exc,TimeoutError)
                reason='task_budget_exceeded' if timed_out else 'execution_error'
                results=[dict(ruleId=rule_id,outcome='error' if index==0 else 'not_tested',reasonCode=reason if index==0 else 'execution_aborted') for index,rule_id in enumerate(task['checks'])]
                changes=dict(status='timeout' if timed_out else 'failed',reasonCode=reason)
            self.repository.transition(tid,('running',),**changes,results=results,coverage=coverage(results,len(task['checks'])),stage='finished',isFinal=True)
