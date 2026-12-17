import os, json, time, uuid, socket, threading, logging, random, io, statistics, csv
from decimal import Decimal
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from engine import Models, MODES, serve, normalize
import boto3

ROOT=Path(__file__).parent; BUCKET=os.getenv('BUCKET',''); TABLE=os.getenv('CACHE_TABLE',''); GROUP=os.getenv('LOG_GROUP',''); HOST=socket.gethostname(); models=Models(); lock=threading.Lock(); local={}; status={}; active=False
s3=boto3.client('s3') if BUCKET else None
db=boto3.resource('dynamodb').Table(TABLE) if TABLE else None
cw=boto3.client('logs') if GROUP else None
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
if cw:
    try: cw.create_log_stream(logGroupName=GROUP,logStreamName=HOST)
    except cw.exceptions.ResourceAlreadyExistsException: pass

def log(event,**kw):
    message=json.dumps({'event':event,'host':HOST,**kw}); logging.info(message)
    if cw:
        try: cw.put_log_events(logGroupName=GROUP,logStreamName=HOST,logEvents=[{'timestamp':int(time.time()*1000),'message':message}])
        except Exception: logging.exception('CloudWatch log delivery failed')

def put(key,data):
    b=json.dumps(data,ensure_ascii=False,indent=2).encode()
    if s3: s3.put_object(Bucket=BUCKET,Key=key,Body=b,ContentType='application/json')
    else: p=ROOT/'local_data'/key; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b)
def get(key):
    if s3: return json.loads(s3.get_object(Bucket=BUCKET,Key=key)['Body'].read())
    return json.loads((ROOT/'local_data'/key).read_text())

def entries(mode):
    if not db: return list(local.get(mode,{}).values())
    from boto3.dynamodb.conditions import Key
    r=db.query(KeyConditionExpression=Key('mode').eq(mode),ConsistentRead=True,Limit=100)
    return [dict(x,embedding=[float(v) for v in x['embedding']]) for x in r['Items']]
def save_entry(mode,e):
    if db:
        # TTL bounds retention; query also excludes expired items below if desired.
        db.put_item(Item={**e,'mode':mode,'embedding':[Decimal(str(v)) for v in e['embedding']], 'expires':int(time.time())+86400})
    else: local.setdefault(mode,{})[e['id']]=e

def prepare(n,seed):
    import pyarrow.parquet as pq
    raw=s3.get_object(Bucket=BUCKET,Key='raw/qqp-validation.parquet')['Body'].read() if s3 else (ROOT/'local_data/raw/qqp-validation.parquet').read_bytes()
    rows=pq.read_table(io.BytesIO(raw)).to_pylist(); seen=set(); groups={0:[],1:[]}
    for r in rows:
        a,b=r.get('question1'),r.get('question2'); label=r.get('label')
        if not a or not b or label not in groups: continue
        a,b=a.strip(),b.strip(); k=tuple(sorted([normalize(a),normalize(b)]))
        if not a or not b or k[0]==k[1] or k in seen or max(len(a),len(b))>500: continue
        seen.add(k); groups[label].append({'q1':a,'q2':b,'label':label,'idx':r.get('idx')})
    rng=random.Random(seed); selected=[]
    for label,group in groups.items():
        rng.shuffle(group); selected.extend(group[:n//2 if label==0 else n-n//2])
    rng.shuffle(selected)
    if len(selected)!=n: raise RuntimeError('Insufficient labelled pairs')
    return selected

def summarize(rows):
    out=[]
    for mode in MODES:
        r=[x for x in rows if x['mode']==mode]; hits=[x for x in r if x['hit']]; pair_hits=[x for x in hits if x['kind']=='pair']; wrong=sum(x['label']==0 for x in pair_hits); times=sorted(x['latency_ms'] for x in r); calls=sum(x['llm_calls'] for x in r)
        out.append({'mode':mode,'requests':len(r),'hits':len(hits),'hit_rate':round(100*len(hits)/len(r),2),'pair_hits':len(pair_hits),'incorrect_pair_hits':wrong,'pair_error_rate':round(100*wrong/len(pair_hits),2) if pair_hits else None,'mean_ms':round(statistics.mean(times),2),'p95_ms':times[max(0,__import__('math').ceil(.95*len(times))-1)],'llm_calls':calls,'input_tokens':sum(x['input_tokens'] for x in r),'output_tokens':sum(x['output_tokens'] for x in r),'estimated_inference_usd':round(sum(x['input_tokens'] for x in r)*.15/1e6+sum(x['output_tokens'] for x in r)*.60/1e6,8)})
    control=out[0]["estimated_inference_usd"]
    for x in out:
        x["estimated_inference_saved_usd"]=round(control-x["estimated_inference_usd"],8)
        x["estimated_inference_saved_pct"]=round(100*(control-x["estimated_inference_usd"])/control,2) if control else None
    return out

def run_job(job,n,seed,runs):
    global active
    try:
        rows=[]; total=n*runs*len(MODES)*3; put(f'results/{job}/status.json',{'state':'running','done':0,'total':total,'host':HOST})
        for run in range(runs):
            pairs=prepare(n,seed+run); put(f'processed/{job}/pairs-{run}.json',pairs)
            # Randomized mode order per run reduces timing/order bias. Each pair has an isolated cache.
            modes=MODES.copy(); random.Random(seed+run).shuffle(modes)
            for mode in modes:
                for i,p in enumerate(pairs):
                    cache=[]
                    for kind,q,label in [('seed',p['q1'],1),('repeat',p['q1'],1),('pair',p['q2'],p['label'])]:
                        r=serve(q,mode,cache,models,cache.append); rows.append({**r,'run':run,'pair_index':i,'dataset_idx':p['idx'],'kind':kind,'label':label})
                    put(f'results/{job}/status.json',{'state':'running','done':len(rows),'total':total,'host':HOST})
        summary=summarize(rows); result={'job':job,'host':HOST,'cloud':bool(s3),'seed':seed,'pairs_per_run':n,'runs':runs,'model':'HuggingFaceTB/SmolLM2-135M-Instruct','embedding':'sentence-transformers/all-MiniLM-L6-v2','cost_assumption':'Illustrative $0.15/M input and $0.60/M output tokens; not AWS charges or total cache cost','summary':summary,'rows':rows}
        put(f'results/{job}/report.json',result); put(f'results/{job}/status.json',{'state':'complete','done':len(rows),'total':total,'host':HOST}); log('experiment_complete',job=job,rows=len(rows),summary=summary)
    except Exception as e:
        logging.exception('Benchmark failed'); put(f'results/{job}/status.json',{'state':'error','message':str(e),'host':HOST}); log('experiment_failed',job=job,error=str(e))
    finally:
        with lock: active=False

@asynccontextmanager
async def lifespan(app):
    log('model_loading'); models.load(); log('models_ready'); yield
app=FastAPI(title='SemCache Lab',lifespan=lifespan)
@app.get('/')
def home(): return FileResponse(ROOT/'static/index.html')
@app.get('/health')
def health(): return {'ready':models.ready,'host':HOST,'cloud':bool(s3),'storage':'S3 + DynamoDB' if db else 'Local'}
class Ask(BaseModel):
    prompt:str=Field(min_length=1,max_length=500)
    mode:str='verified'
@app.post('/api/ask')
def ask(body:Ask):
    if body.mode not in MODES or not body.prompt.strip(): raise HTTPException(400,'Invalid mode or prompt')
    start=time.perf_counter()
    with lock:
        es=entries(body.mode) if body.mode!='no_cache' else []
        es=[e for e in es if e.get('expires',time.time()+1)>time.time()]
        r=serve(body.prompt.strip(),body.mode,es,models,lambda e:save_entry(body.mode,e)); r['latency_ms']=round((time.perf_counter()-start)*1000,2)
    r['host']=HOST; log('request',mode=body.mode,hit=r['hit'],latency_ms=r['latency_ms']); return r
class Experiment(BaseModel):
    pairs:int=Field(default=8,ge=2,le=40)
    seed:int=Field(default=42,ge=0,le=999999)
    runs:int=Field(default=1,ge=1,le=3)
@app.post('/api/experiment')
def experiment(body:Experiment):
    global active
    with lock:
        if active: raise HTTPException(409,'Experiment already running on this worker')
        active=True; job=uuid.uuid4().hex; put(f'results/{job}/status.json',{'state':'queued','host':HOST}); threading.Thread(target=run_job,args=(job,body.pairs,body.seed,body.runs),daemon=True).start()
    return {'job':job}
@app.get('/api/experiment/{job}')
def job_status(job:str):
    if len(job)!=32 or any(c not in '0123456789abcdef' for c in job): raise HTTPException(400,'Invalid job ID')
    try: return get(f'results/{job}/status.json')
    except Exception: raise HTTPException(404,'Job not found')
@app.get('/api/experiment/{job}/report')
def report(job:str):
    if len(job)!=32 or any(c not in '0123456789abcdef' for c in job): raise HTTPException(400,'Invalid job ID')
    try: return get(f'results/{job}/report.json')
    except Exception: raise HTTPException(404,'Report not available')
