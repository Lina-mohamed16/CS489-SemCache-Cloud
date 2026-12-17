"""Trigger a real benchmark, poll status and download evidence."""
import argparse,json,time,urllib.request,pathlib,csv
p=argparse.ArgumentParser();p.add_argument('url');p.add_argument('--pairs',type=int,default=8);p.add_argument('--runs',type=int,default=1);p.add_argument('--seed',type=int,default=42);a=p.parse_args();url=a.url.rstrip('/')
def call(path,body=None):
    req=urllib.request.Request(url+path,data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'});return json.load(urllib.request.urlopen(req,timeout=120))
j=call('/api/experiment',{'pairs':a.pairs,'runs':a.runs,'seed':a.seed})['job'];print('Job:',j,flush=True)
while True:
    s=call('/api/experiment/'+j);print(s,flush=True)
    if s['state']=='complete':break
    if s['state']=='error':raise SystemExit(s)
    time.sleep(5)
r=call('/api/experiment/'+j+'/report');out=pathlib.Path('evidence')/j;out.mkdir(parents=True,exist_ok=True);(out/'report.json').write_text(json.dumps(r,indent=2));
with (out/'summary.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=r['summary'][0].keys());w.writeheader();w.writerows(r['summary'])
with (out/'human-review.csv').open('w') as f:
    fields=['mode','run','pair_index','prompt','matched_prompt','answer','label','answer_correct_0_or_1','reviewer','reason'];w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(x for x in r['rows'] if x['hit'] and x['kind']=='pair')
print('Evidence:',out)
