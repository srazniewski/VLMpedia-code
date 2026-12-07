from pathlib import Path
import json,re,collections
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];LAB=ROOT/'work/review_revision';RAW=ROOT/'work/infographic_queue_crawl';SITE=ROOT/'VLMpedia'
state=json.loads((RAW/'state.json').read_text(encoding='utf-8'));nodes=state['nodes']
# Mechanical descriptive statistics, never called a semantic classification.
depths=collections.defaultdict(lambda:collections.Counter())
for n in nodes:
    d=depths[n['depth']];d['labels']+=1
    if (RAW/(n['id']+'.png')).exists():d['images']+=1;d['unknown']+=bool(n.get('unknown_subject'));d['stored_assertions']+=len(n.get('assertions') or [])
examples=[];years=0;total=0
for n in nodes:
    p=SITE/'data/entities'/(n['id']+'.json')
    if not (RAW/(n['id']+'.png')).exists():continue
    ss=json.loads(p.read_text(encoding='utf-8'))['assertions']
    depths[n['depth']]['exported_statements']+=len(ss)
    for i,s in enumerate(ss):
        total+=1
        if re.search(r'(?<![\w\d])(?:1\d{3}|20\d{2})(?![\w\d])',s):
            years+=1
            if len(examples)<30:examples.append({'id':n['id'],'statement_index':i,'statement':s})
summary={'depths':dict(depths),'four_digit_year_like_captions':years,'caption_population':total,'caveat':'A lexical count, not a classifier of historical facts: numbers matching 1000–2099 can be non-years. Examples supplied for inspection. Depth counts use current canonical discovery depth, not a causal depth experiment.'}
(LAB/'crawl_analysis.json').write_text(json.dumps({'summary':summary,'examples':examples},indent=2,ensure_ascii=False))
# Source-caption crops inspected for visual-probe fidelity, plus compressed
# counterparts resampled to the same display size to diagnose lost detail.
regions=[('q0985',(350,850,650,1030)),('q3524',(40,1210,680,1300)),('q1707',(240,735,790,865)),('q6951',(980,1050,1390,1220)),('q0607',(1360,265,1730,400)),('q6943',(1200,650,1740,870)),('q2510',(1020,1080,1710,1220)),('q0359',(1300,520,1730,720))]
canvas=Image.new('RGB',(1440,len(regions)*245),'white');draw=ImageDraw.Draw(canvas)
sizes=[]
for i,(ident,box) in enumerate(regions):
    original=Image.open(RAW/(ident+'.png')).convert('RGB');preview=Image.open(SITE/'images'/(ident+'.webp')).convert('RGB')
    sizes.append({'id':ident,'original_size':original.size,'preview_size':preview.size,'original_bytes':(RAW/(ident+'.png')).stat().st_size,'preview_bytes':(SITE/'images'/(ident+'.webp')).stat().st_size})
    for j,im in enumerate([original,preview.resize(original.size,Image.Resampling.LANCZOS)]):
        crop=im.crop(box);crop.thumbnail((700,210));canvas.paste(crop,(j*720+5,i*245+25));draw.text((j*720+5,i*245+5),ident+(' original PNG' if j==0 else ' website WebP at same display scale'),fill='black')
canvas.save(LAB/'source_caption_comparison.png')
(LAB/'image_comparison.json').write_text(json.dumps(sizes,indent=2))
print(json.dumps(summary,indent=2))
