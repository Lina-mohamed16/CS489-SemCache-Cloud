"""Controlled HTTP load through ALB, no extra cloud compute. 1 request/sec default."""
import argparse, concurrent.futures, time, urllib.request, json, collections, statistics
p=argparse.ArgumentParser(); p.add_argument('url');p.add_argument('--minutes',type=int,default=8);p.add_argument('--rps',type=float,default=1);a=p.parse_args();assert 0<a.rps<=3 and 1<=a.minutes<=15
url=a.url.rstrip('/')+'/api/ask'; data=json.dumps({'prompt':'What is cloud computing?','mode':'exact'}).encode(); hosts=collections.Counter(); errors=0; times=[]
def call():
    t=time.perf_counter()
    try:
        r=json.load(urllib.request.urlopen(urllib.request.Request(url,data=data,headers={'Content-Type':'application/json'}),timeout=120));return r['host'],(time.perf_counter()-t)*1000
    except Exception as e: return str(e),None
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    start=time.monotonic(); futures=[]
    while time.monotonic()-start<a.minutes*60:
        futures.append(pool.submit(call));time.sleep(1/a.rps)
    for f in futures:
        h,t=f.result();errors+=t is None
        if t is not None: hosts[h]+=1;times.append(t)
print(json.dumps({'requests':len(futures),'errors':errors,'workers':dict(hosts),'mean_client_ms':statistics.mean(times) if times else None},indent=2))
