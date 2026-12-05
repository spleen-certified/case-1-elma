"""Small shared, dependency-free helpers."""
import csv,json,collections,datetime,hashlib,re
from pathlib import Path
TZ=datetime.timezone(datetime.timedelta(hours=3))
def read(path):
 with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(path,fields,rows):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def dt(s):
 s=re.sub(r'\.(\d{1,6})(?=[+-]|$)',lambda m:'.'+m[1].ljust(6,'0'),s)
 return datetime.datetime.fromisoformat(s)
def hours(start,end):
 if end<start:raise ValueError('Negative interval')
 start=start.astimezone(TZ);end=end.astimezone(TZ);total=0;day=start.date()
 while day<=end.date():
  if day.weekday()<5:
   a=datetime.datetime.combine(day,datetime.time(9),TZ);b=datetime.datetime.combine(day,datetime.time(18),TZ)
   total+=max(0,(min(end,b)-max(start,a)).total_seconds()/3600)
  day+=datetime.timedelta(days=1)
 return total
def quantile(xs,p):
 xs=sorted(xs);v=(len(xs)-1)*p;i=int(v);return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(v-i)
def grouped(rows,key):
 d=collections.defaultdict(list)
 for r in rows:d[r[key]].append(r)
 return d
def histories(rows):
 g=grouped(rows,'ProcessInstanceId')
 for v in g.values():v.sort(key=lambda r:int(r['EventIndex']))
 return g
def fingerprint(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
