"""Run from any directory: python3 case_1_elma/analyze.py."""
import sys,json,collections,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common.utils import *
BASE=Path(__file__).resolve().parent
CUT=dt('2026-07-01T00:00:00+03:00')
ROLES={'Проверка заявки':'specialist','Согласование руководителем':'manager','Доработка заявки':'requester','Согласование бюджета':'finance','Проверка договора':'legal','Исполнение заявки':'procurement','Внеплановая проверка':'auditor'}
def main():
 rows=read(BASE/'data/events.csv');g=histories(rows);out=BASE/'results';out.mkdir(exist_ok=True)
 assert len({r['EventId'] for r in rows})==len(rows)
 tasks=grouped([r for r in rows if r['TaskId']],'TaskId');measure=[];samples=collections.defaultdict(list)
 for tid,rs in tasks.items():
  created=[r for r in rs if r['EventType']=='task_created'];closed=[r for r in rs if r['EventType']=='task_completed']
  assert len(created)==1 and len(closed)<=1,(tid,'task lifecycle')
  a=created[0];b=closed[0] if closed else None;end=dt(b['Timestamp']) if b else CUT
  h=hours(dt(a['Timestamp']),end);key=(a['ActivityName'],a['RequestType'])
  if b:samples[key].append(h)
  measure.append(dict(ProcessInstanceId=a['ProcessInstanceId'],TaskId=tid,Activity=a['ActivityName'],RequestType=a['RequestType'],Closed=bool(b),WorkHours=h,CalendarHours=(end-dt(a['Timestamp'])).total_seconds()/3600))
 thresholds={};stats=[]
 for k,vals in sorted(samples.items()):
  q1=quantile(vals,.25);q3=quantile(vals,.75);med=statistics.median(vals)
  thresholds[k]=(q3+6*(q3-q1),med/20,len(vals))
  stats.append(dict(Activity=k[0],RequestType=k[1],N=len(vals),Median=med,Q1=q1,Q3=q3,Upper=thresholds[k][0],Lower=med/20))
 findings=[];review=[]
 def add(pid,typ,exp):findings.append(dict(ProcessInstanceId=pid,AnomalyType=typ,Explanation=exp))
 routes=collections.Counter()
 for pid,rs in g.items():
  assert len({r['EventIndex'] for r in rs})==len(rs)
  assert all(dt(a['Timestamp'])<=dt(b['Timestamp']) for a,b in zip(rs,rs[1:]))
  ts=[r for r in rs if r['EventType']=='task_completed'];names=[r['ActivityName'] for r in ts];routes[' > '.join(names)]+=1
  req=rs[0]['RequestType'];state='Проверка заявки'
  for r in ts:
   name=r['ActivityName']
   if r['Role']!=ROLES.get(name):add(pid,'Несоответствие роли',f"{name}, TaskId={r['TaskId']}: роль {r['Role']}, ожидается {ROLES.get(name)}.")
   if name=='Внеплановая проверка':continue
   if name!=state:add(pid,'Нарушение маршрута',f"EventIndex={r['EventIndex']}: после предыдущих решений ожидался этап «{state}», наблюдается «{name}».")
   if name=='Проверка заявки':state='Согласование руководителем'
   elif name=='Доработка заявки':state='Проверка заявки'
   elif name=='Согласование руководителем':state={'return':'Доработка заявки','reject':'Отказ','accept':'Согласование бюджета'}.get(r['Result'],'Неизвестно')
   elif name=='Согласование бюджета':state='Проверка договора' if req=='contract' else 'Исполнение заявки'
   elif name=='Проверка договора':state='Исполнение заявки'
   elif name=='Исполнение заявки':state='Успех'
  ends=[r for r in rs if r['EventType']=='process_completed']
  if ends:
   expected='Успех' if ends[-1]['Result']=='fulfilled' else 'Отказ'
   if state!=expected:add(pid,'Несогласованное завершение',f"Итог {ends[-1]['Result']}, состояние после наблюдаемого маршрута: {state}.")
  returns=sum(r['Result']=='return' for r in ts)
  if returns>=3:add(pid,'Многократные возвраты',f'{returns} возвратов руководителя; критерий кандидата — не менее 3. Это сигнал для проверки, не доказательство нарушения.')
  audit=sum(n=='Внеплановая проверка' for n in names)
  if audit:review.append(dict(ProcessInstanceId=pid,Reason=f'{audit} внеплановые проверки. Нужны основания проверки; редкость не доказывает нарушение.'))
 for m in measure:
  hi,lo,n=thresholds[m['Activity'],m['RequestType']]
  if n<20:continue
  h=m['WorkHours'];pid=m['ProcessInstanceId'];base=f"{m['Activity']}, TaskId={m['TaskId']}: {h:.4f} рабочих ч.; {m['CalendarHours']:.4f} календарных ч.; группа {m['RequestType']}, n={n}."
  if h>hi:add(pid,'Длительное задание' if m['Closed'] else 'Длительное открытое задание',base+f' Порог Q3+6IQR={hi:.4f} ч.'+('' if m['Closed'] else ' Длительность — нижняя граница до среза.'))
  if m['Closed'] and h<lo:add(pid,'Сверхбыстрое задание',base+f' Порог median/20={lo:.4f} ч. Возможна формальная отметка или особенность регистрации; нужна проверка.')
 findings=sorted({(r['ProcessInstanceId'],r['AnomalyType'],r['Explanation']) for r in findings})
 write(out/'anomalies.csv',['ProcessInstanceId','AnomalyType','Explanation'],[dict(zip(['ProcessInstanceId','AnomalyType','Explanation'],r)) for r in findings])
 write(out/'manual_review.csv',['ProcessInstanceId','Reason'],review)
 write(out/'task_durations.csv',list(measure[0]),measure);write(out/'thresholds.csv',list(stats[0]),stats)
 summary=dict(events=len(rows),processes=len(g),completed=sum(any(r['EventType']=='process_completed' for r in v) for v in g.values()),anomaly_rows=len(findings),candidate_processes=len({r[0] for r in findings}),types=dict(collections.Counter(r[1] for r in findings)),manual_review=len(review),sha256=fingerprint(BASE/'data/events.csv'),top_routes=routes.most_common(5))
 (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
