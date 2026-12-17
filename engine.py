import re, time, threading, hashlib, os
import numpy as np

MODES = ['no_cache','exact','semantic_065','semantic_080','semantic_090','verified']
THRESHOLDS = {'semantic_065':.65,'semantic_080':.80,'semantic_090':.90,'verified':.80}
def normalize(s): return ' '.join(s.casefold().split())
def guard(a,b):
    # Conservative, explainable heuristic, not a proof of equivalence.
    def features(s):
        s=normalize(s)
        return (sorted(re.findall(r'\b\d+(?:\.\d+)?\b',s)), bool(re.search(r"\b(?:not|never|without|no|cannot)\b|n't\b",s)))
    return features(a)==features(b)
def match(q, entries, mode, embed):
    if mode=='no_cache': return None, None, 'Cache bypassed'
    for e in entries:
        if normalize(q)==normalize(e['prompt']): return e,1.0,'Exact match'
    if mode=='exact' or not entries: return None,None,'No exact match' if mode=='exact' else 'Empty cache'
    v=embed(q); scores=[float(np.dot(v,e['embedding'])) for e in entries]; i=int(np.argmax(scores)); score=scores[i]; e=entries[i]
    if score < THRESHOLDS[mode]: return None,score,'Below similarity threshold'
    if mode=='verified' and not guard(q,e['prompt']): return None,score,'Safety guard rejected numeric/negation mismatch'
    return e,score,'Semantic match accepted'

class Models:
    def __init__(self):
        self.lock=threading.RLock(); self.ready=False
    def load(self):
        import torch
        from transformers import AutoTokenizer, AutoModel, AutoModelForCausalLM
        torch.set_num_threads(int(os.getenv('TORCH_THREADS','2')))
        self.torch=torch
        self.et=AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')
        self.em=AutoModel.from_pretrained('sentence-transformers/all-MiniLM-L6-v2').eval()
        self.gt=AutoTokenizer.from_pretrained('HuggingFaceTB/SmolLM2-135M-Instruct')
        self.gm=AutoModelForCausalLM.from_pretrained('HuggingFaceTB/SmolLM2-135M-Instruct',torch_dtype=torch.float32).eval()
        self.ready=True
    def embed(self,q):
        with self.lock,self.torch.inference_mode():
            x=self.et(q,return_tensors='pt',truncation=True,max_length=256); h=self.em(**x).last_hidden_state; mask=x['attention_mask'].unsqueeze(-1); v=(h*mask).sum(1)/mask.sum(1).clamp(min=1); return self.torch.nn.functional.normalize(v,p=2,dim=1)[0].tolist()
    def generate(self,q):
        with self.lock,self.torch.inference_mode():
            text=self.gt.apply_chat_template([{'role':'user','content':q+' Answer briefly and clearly.'}],tokenize=False,add_generation_prompt=True)
            x=self.gt(text,return_tensors='pt',truncation=True,max_length=384); out=self.gm.generate(**x,max_new_tokens=40,do_sample=False,pad_token_id=self.gt.eos_token_id); n=x['input_ids'].shape[1]; answer=self.gt.decode(out[0,n:],skip_special_tokens=True).strip(); return answer or '(Model produced no text)',int(n),int(out.shape[1]-n)

def serve(q,mode,entries,models,save):
    start=time.perf_counter(); e,score,reason=match(q,entries,mode,models.embed)
    if e:
        answer=e['answer']; it=ot=0
    else:
        answer,it,ot=models.generate(q)
        if mode!='no_cache': save({'prompt':q,'answer':answer,'embedding':models.embed(q) if mode!='exact' else [],'id':hashlib.sha256(normalize(q).encode()).hexdigest()})
    return {'prompt':q,'mode':mode,'answer':answer,'hit':e is not None,'matched_prompt':e['prompt'] if e else None,'similarity':round(score,4) if score is not None else None,'reason':reason,'latency_ms':round((time.perf_counter()-start)*1000,2),'llm_calls':int(e is None),'input_tokens':it,'output_tokens':ot}
