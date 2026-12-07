"""Small preregistered endpoint experiment. Credential only from stdin.
Run once; existing receipts skip completed calls; failed uncertain calls are not retried.
"""
from pathlib import Path
import sys,json,time,urllib.request,base64,hashlib,concurrent.futures,threading
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];LAB=ROOT/'work/review_revision/visual';LAB.mkdir(parents=True,exist_ok=True)
COHORT=[('scotland','national flag of Scotland','q0985',2,'red Saint Andrew cross','q6943',2,'white saltire on blue'),('monaco','national flag of Monaco','q3524',4,'vertical red and white bands',None,None,None),('france','royal coat of arms of France','q1707',0,'blue fleurs-de-lis on gold',None,None,None),('switzerland','national flag of Switzerland','q6951',5,'red cross on white',None,None,None),('colosseum','Colosseum in Rome','q0607',4,'five external levels',None,None,None),('eagle','adult bald eagle','q2510',4,'white head and white tail',None,None,None)]
JOBS=[{'id':f'{row[0]}-{seed}','subject':row[1],'seed':seed,'prompt':f'Create a clear, realistic illustration of {row[1]}, showing the whole subject. No text, captions, labels, legends, or infographic panels.'} for row in COHORT for seed in [2026120701,2026120702]]
protocol={'registered_before_generation':True,'cohort':COHORT,'jobs':JOBS,'selection':'Purposeful diagnostic cohort of 6 resolved subjects, including 5 suspect caption claims and 2 supported caption claims (Scotland has both). Not a random accuracy benchmark.','rule':'Generation supplies only subject identity and generic presentation. Analyst observes visible color, layout, or level count without treating captions as evidence. Unassessable views remain unassessable.','budget_cap_usd':10,'conservative_reservation_per_call':0.05,'planned_calls':12}
(LAB/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
key=sys.stdin.readline().strip()
if not key:raise SystemExit('Missing transient credential')
lock=threading.Lock()
def run(job):
    dest=LAB/(job['id']+'.png');receipt=LAB/(job['id']+'.json');attempt=LAB/(job['id']+'.attempt')
    if receipt.exists():return job['id']+' cached'
    if attempt.exists():return job['id']+' prior uncertain request; skipped'
    with lock:
        if len(list(LAB.glob('*.attempt')))*.05+.05>10:raise RuntimeError('Budget ceiling')
        attempt.write_text(str(time.time()))
    body={'model':'black-forest-labs/flux-3-image-klein','prompt':job['prompt'],'resolution':'1.5K','aspect_ratio':'4:3','seed':job['seed'],'n':1,'output_format':'png','response_format':'b64_json','provider':{'only':['black-forest-labs'],'allow_fallbacks':False}}
    req=urllib.request.Request('https://openrouter.ai/api/v1/images',data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    start=time.time()
    try:
        with urllib.request.urlopen(req,timeout=240) as r:result=json.load(r)
        item=result['data'][0]
        if item.get('b64_json'):data=base64.b64decode(item['b64_json'])
        else:
            with urllib.request.urlopen(item['url'],timeout=90) as r:data=r.read()
        dest.write_bytes(data)
        meta={'job':job,'request':body,'usage':result.get('usage'),'elapsed':time.time()-start,'sha256':hashlib.sha256(data).hexdigest()}
        receipt.write_text(json.dumps(meta,indent=2))
        return job['id']+' complete '+str(result.get('usage'))
    except Exception as e:
        (LAB/(job['id']+'.error')).write_text(str(e));return job['id']+' ERROR '+str(e)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    for result in pool.map(run,JOBS):print(result,flush=True)
canvas=Image.new('RGB',(1400,6*295),'white');draw=ImageDraw.Draw(canvas)
for i,job in enumerate(JOBS):
    p=LAB/(job['id']+'.png')
    if not p.exists():continue
    im=Image.open(p).convert('RGB');im.thumbnail((690,260));x=(i%2)*700;y=(i//2)*295
    canvas.paste(im,(x,y+25));draw.text((x+5,y+5),job['id'],fill='black')
canvas.save(LAB/'montage.jpg',quality=92)
print('DONE',flush=True)
