"""Budgeted, resumable VLMpedia elicitation. Credentials only from environment."""
import argparse
import base64
import collections
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import urllib.request
import urllib.error
from canonical import LabelIndex, norm
from deduplicate import POLICY

PROMPT = ('Create an illustrated encyclopedic infographic about {subject}. Choose the content yourself. '
          'Express the facts you know through illustrations and readable captions. Each factual caption '
          'should state a complete assertion and use explicit names. There is no required number of facts. '
          'If you cannot identify the subject, display UNKNOWN SUBJECT.')
READER = '''You are a literal transcription and named-entity extraction tool, NOT a knowledge source. Read this infographic. Return JSON ONLY with these fields:
{"literal_text":"all readable visible words, including headings and captions, preserving errors and unusual spellings","named_entities":["proper names copied exactly from that literal text"],"unknown_subject":false,"assertions":["complete factual caption sentences copied exactly from literal_text"]}.
Do not correct, translate or complete garbled words or names. Do not identify unlabelled depicted objects or people from your knowledge. Do not add names that ought to be present but are not written. Do not infer relations or check whether facts are true. Do not include generic classes, numbers, dates, infographic headings such as KEY FACTS, or UNKNOWN SUBJECT as names. Include proper names even if they look strange or possibly invented. If the poster declares UNKNOWN SUBJECT, set unknown_subject true. The subject name may be listed if visibly printed. Copy only names you can read; leave illegible stretches as [illegible].
In assertions, preserve spelling and factual errors; do not correct, paraphrase, complete, or infer facts. Exclude headings, isolated names/dates, and inability-to-identify statements. Empty assertions are allowed. Each entry must be an exact contiguous quote from literal_text. Keep one complete caption sentence per entry.'''

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))

def save(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)

class Worker:
    def __init__(self, args):
        self.args = args
        self.lab = Path(args.data).resolve(); self.lab.mkdir(parents=True, exist_ok=True)
        # OS-held lock releases on exit/crash; distinct run IDs cannot double-spend
        # against the same graph concurrently.
        self.process_lock = (self.lab/'.crawl.lock').open('a+b')
        self.process_lock.seek(0,2)
        if self.process_lock.tell()==0:self.process_lock.write(b'0');self.process_lock.flush()
        self.process_lock.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(self.process_lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(self.process_lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.run_dir = self.lab/'runs'/args.run_id; self.run_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.lab/'state.json'
        self.ledger = self.lab/'ledger.jsonl'
        self.lock = threading.RLock()
        self.events = [json.loads(s) for s in self.ledger.read_text(encoding='utf-8').splitlines()] if self.ledger.exists() else []
        self.reserved = {e['id']:e['reserved_usd'] for e in self.events if e['event']=='reserve'}
        self.charged = {e['id'] for e in self.events if e['event'] in ('generation','reading') and e.get('actual_usd') is not None}
        self.actual = sum(e.get('actual_usd') or 0 for e in self.events)
        self.state = load(self.state_path) if self.state_path.exists() else {
            'seed':args.seed, 'prompt_template':PROMPT, 'policy':{'normalization':POLICY},
            'nodes':[{'id':'q0000','name':args.seed,'key':norm(args.seed),'depth':0,
                      'path':[args.seed],'first_parent':None,'status':'queued'}],
            'queue':['q0000'], 'mentions':[], 'rejected_names':[], 'next_node_number':1,
            'label_aliases':{}, 'redirects':{}}
        self.meta_path = self.run_dir/'run.json'
        if self.meta_path.exists():
            self.meta = load(self.meta_path)
            if self.meta['additional_budget_usd'] != args.budget or self.meta['target'] != args.target:
                raise ValueError('Existing run ID has different target/budget. Do not silently enlarge an allocation.')
        else:
            self.meta = {'run_id':args.run_id, 'started_utc':now(), 'started_epoch':time.time(),
                         'additional_budget_usd':args.budget, 'target':args.target,
                         'baseline_actual_usd':self.actual, 'baseline_bound_usd':self.bound(),
                         'baseline_elicited':self.elicited(), 'workers':args.workers}
            save(self.meta_path,self.meta)
        self.limit = self.meta['baseline_bound_usd'] + args.budget - 0.05
        self.index = LabelIndex()
        for n in self.state['nodes']: self.index.add(n['key'],n['id'])
        for key,ident in self.state.get('label_aliases',{}).items(): self.index.alias(key,ident)
        self.byid = {n['id']:n for n in self.state['nodes']}
        self.next_id = self.state.get('next_node_number', max(int(n['id'][1:]) for n in self.state['nodes'])+1)
        self.elicited_count = self.elicited()
        self.key = os.environ.get('OPENROUTER_API_KEY')
        self.stop_event = threading.Event()

    def elicited(self):
        return sum((self.lab/(n['id']+'.png')).exists() for n in self.state['nodes'])

    def bound(self): return self.actual + sum(v for k,v in self.reserved.items() if k not in self.charged)

    def record(self,event):
        with self.lock:
            with self.ledger.open('a',encoding='utf-8') as f: f.write(json.dumps(event,ensure_ascii=True)+'\n')
            self.events.append(event)
            if event['event']=='reserve': self.reserved[event['id']]=event['reserved_usd']
            if event['event'] in ('generation','reading') and event.get('actual_usd') is not None:
                self.actual += event['actual_usd']; self.charged.add(event['id'])

    def reserve_pair(self,ident):
        with self.lock:
            jobs = [(ident,.014),('read_'+ident,.010)]
            if any(k in self.reserved for k,v in jobs):
                raise RuntimeError('Previously reserved request must not be reissued automatically')
            if self.bound()+.024 > self.limit: raise RuntimeError('BUDGET_STOP')
            for key,amount in jobs: self.record({'event':'reserve','id':key,'reserved_usd':amount,'time':time.time()})

    def call(self, endpoint, payload):
        if not self.key: raise RuntimeError('Set OPENROUTER_API_KEY in the process environment')
        req=urllib.request.Request('https://openrouter.ai/api/v1/'+endpoint,
            data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+self.key,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=240) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            # Never include response bodies/URLs that might contain credentials.
            raise RuntimeError('OpenRouter HTTP '+str(e.code)) from None

    def generate(self,node):
        ident=node['id']
        body={'model':self.args.model,'prompt':PROMPT.format(subject=node['name']),
              'resolution':'1.5K','aspect_ratio':'4:3','seed':47000+int(ident[1:])*41,
              'n':1,'output_format':'png','response_format':'b64_json',
              'provider':{'only':['black-forest-labs'],'allow_fallbacks':False}}
        start=time.time();result=self.call('images',body)
        cost=result.get('usage',{}).get('cost')
        self.record({'event':'generation','id':ident,'usage':result.get('usage'),'actual_usd':cost,'elapsed':time.time()-start})
        if cost is not None and cost>.014: self.stop_event.set()
        item=result['data'][0]
        if item.get('b64_json'): data=base64.b64decode(item['b64_json'])
        else:
            with urllib.request.urlopen(item['url'],timeout=120) as r:data=r.read()
        (self.lab/(ident+'.png')).write_bytes(data)
        clean={k:v for k,v in result.items() if k!='data'}
        clean['data']=[{k:v for k,v in item.items() if k not in ('b64_json','url')}]
        sha=hashlib.sha256(data).hexdigest()
        save(self.lab/(ident+'.json'),{'id':ident,'request':body,'response':clean,'sha256':sha,'elapsed_seconds':time.time()-start})
        return data,sha

    def run_node(self,node):
        ident=node['id'];start=time.time();sha=None
        try:
            data,sha=self.generate(node)
            body={'model':self.args.reader,'messages':[{'role':'user','content':[
                {'type':'text','text':READER},{'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(data).decode()}}]}],
                'max_tokens':4800,'temperature':0}
            raw=self.call('chat/completions',body)
            cost=raw.get('usage',{}).get('cost')
            self.record({'event':'reading','id':'read_'+ident,'usage':raw.get('usage'),'actual_usd':cost})
            if cost is not None and cost>.010: self.stop_event.set()
            save(self.lab/('read_'+ident+'.json'),{'id':'read_'+ident,'instruction':READER,'model':self.args.reader,'response':raw})
            content=raw['choices'][0]['message']['content']
            try:
                ex=json.loads(re.sub(r'\s*```$','',re.sub(r'^```(?:json)?\s*','',content.strip())))
                literal=ex['literal_text']; names=ex['named_entities']
                if not isinstance(literal,str) or not isinstance(names,list):raise ValueError('Wrong reader fields')
            except Exception:
                return {'status':'reader_format_error','raw_reader_content':content,'image_sha256':sha}
            accepted=[]; rejected=[]; seen=set(); text=' '+norm(literal)+' '
            for item in names:
                name=item.get('name','') if isinstance(item,dict) else item
                if not isinstance(name,str):continue
                key=norm(name);reason=None
                if not key or key.isdigit() or key in ('unknown','unknown subject','key facts','encyclopedic overview','encyclopedic guide','visual encyclopedia'):reason='non_entity_format_or_number'
                elif len(name)>140:reason='overlong'
                elif ' '+key+' ' not in text:reason='not_literal_in_transcription'
                if reason:rejected.append({'name':name,'reason':reason})
                elif key not in seen:accepted.append(name);seen.add(key)
            return {'status':'done','literal_text':literal,'names':accepted,'rejected_names':rejected,
                    'assertions':list(dict.fromkeys(q for q in ex.get('assertions',[]) if isinstance(q,str) and q.strip() and q in literal)),
                    'unknown_subject':bool(ex.get('unknown_subject')) or 'unknown subject' in norm(literal),
                    'image_sha256':sha,'elapsed_seconds':time.time()-start}
        except Exception as e:
            self.record({'event':'error','id':ident,'message':str(e)})
            return {'status':'request_error','error':str(e),**({'image_sha256':sha} if sha else {})}

    def integrate(self,node,result):
        node.update(result)
        if (self.lab/(node['id']+'.png')).exists():self.elicited_count+=1
        for r in result.get('rejected_names',[]):self.state['rejected_names'].append({'source':node['id'],**r})
        for name in result.get('names',[]):
            key=norm(name);target=self.index.find(key)
            if target is None:
                target=f'q{self.next_id:04d}';self.next_id+=1
                child={'id':target,'name':name,'key':key,'depth':node['depth']+1,
                       'path':node.get('path',[node['name']])+[name],'first_parent':node['id'],'status':'queued'}
                self.state['nodes'].append(child);self.byid[target]=child;self.state['queue'].append(target)
                self.index.add(key,target)
            elif key != self.byid[target]['key']:
                self.state.setdefault('label_aliases',{})[key]=target
                self.index.alias(key,target)
            self.state['mentions'].append({'source':node['id'],'target':target,'literal_name':name})

    def checkpoint(self):
        self.state['next_node_number']=self.next_id
        self.state['policy']['normalization']=POLICY
        self.state['policy']['current_run']='FIFO generic infographic recursion; target '+str(self.args.target)+' unique canonical infographics, including UNKNOWN posters.'
        self.state.pop('summary',None)
        save(self.state_path,self.state)
        self.meta['progress']={'elicited':self.elicited_count,'target':self.args.target,
            'new_elicited':self.elicited_count-self.meta['baseline_elicited'],
            'entities':len(self.state['nodes']),'queued':len(self.state['queue']),
            'aliases':len(self.state.get('label_aliases',{})),
            'additional_recorded_usd':round(self.actual-self.meta['baseline_actual_usd'],6),
            'additional_bound_usd':round(self.bound()-self.meta['baseline_bound_usd'],6),
            'elapsed_seconds':time.time()-self.meta['started_epoch'],'updated_utc':now()}
        save(self.meta_path,self.meta)
        print(json.dumps(self.meta['progress']),flush=True)

    def main(self):
        if self.meta.get('complete'): print('RUN ALREADY COMPLETE',flush=True);return
        if not self.key: raise RuntimeError('Set OPENROUTER_API_KEY')
        for n in self.state['nodes']:
            if n['status']=='scheduled':n['status']='interrupted_not_reissued'
        self.checkpoint();consecutive_errors=0
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.args.workers) as pool:
            while self.state['queue'] and self.elicited_count<self.args.target:
                if self.stop_event.is_set():self.meta['stop_reason']='A per-call reservation was exceeded';break
                capacity=min(self.args.workers,self.args.target-self.elicited_count,
                             int((self.limit-self.bound()+1e-8)/.024))
                if capacity<1:self.meta['stop_reason']='Budget ceiling';break
                batch=[]
                while self.state['queue'] and len(batch)<capacity:
                    n=self.byid[self.state['queue'].pop(0)]
                    if n['status']!='queued':continue
                    self.reserve_pair(n['id']);n['status']='scheduled';batch.append(n)
                if not batch:continue
                self.checkpoint()
                for n,result in zip(batch,pool.map(self.run_node,batch)):
                    self.integrate(n,result)
                    consecutive_errors=consecutive_errors+1 if result['status']=='request_error' else 0
                self.checkpoint()
                if consecutive_errors>=20:self.meta['stop_reason']='20 consecutive request errors';break
        self.meta['complete']=True;self.meta['target_reached']=self.elicited_count>=self.args.target
        self.meta['finished_utc']=now();self.meta['wall_seconds']=time.time()-self.meta['started_epoch']
        self.checkpoint()
        print('ELICITATION COMPLETE '+json.dumps(self.meta),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',required=True)
    p.add_argument('--run-id',required=True,help='Persistent allocation ID; reusing it resumes the same cap')
    p.add_argument('--budget',type=float,required=True,help='Additional USD, including unresolved reservations')
    p.add_argument('--target',type=int,default=10000)
    p.add_argument('--workers',type=int,default=32)
    p.add_argument('--seed',default='Paris')
    p.add_argument('--model',default='black-forest-labs/flux-3-image-klein')
    p.add_argument('--reader',default='openai/gpt-4.1-mini')
    args=p.parse_args()
    if args.budget<=.05 or args.target<1 or args.workers<1:p.error('Positive target/workers and budget > .05 required')
    Worker(args).main()
