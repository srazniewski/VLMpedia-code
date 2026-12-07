import os
"""Build the full static collection from the crawl and cached OCR.

No secrets, paid models, or generation requests. First run geocode.py, then
ocr.py; this exporter also works before OCR finishes, with empty hotspot lists.
"""
from pathlib import Path
import json,sys,collections,concurrent.futures,urllib.request,io
from PIL import Image
HERE=Path(os.environ.get('VLMPEDIA_SITE',str(Path(__file__).resolve().parents[2]/'VLMpedia'))).resolve()
LAB=Path(sys.argv[1]) if len(sys.argv)>1 else HERE.parent/'work/infographic_queue_crawl'
state=json.loads((LAB/'state.json').read_text(encoding='utf-8'));nodes=state['nodes'];ids={n['id'] for n in nodes}
geos=json.loads((HERE/'data/geolocations.json').read_text(encoding='utf-8'))
for path in ['data/entities','images/thumbs','vendor/images']:(HERE/path).mkdir(parents=True,exist_ok=True)
mentions=collections.defaultdict(list);merged_mentions=collections.defaultdict(list);incoming=collections.defaultdict(list);merged_incoming=collections.defaultdict(list)
byid={n['id']:n for n in state['nodes']}
assertions=collections.defaultdict(list)
# Reuse sentences already extracted during the earlier dataset work. Never
# invoke a model or generate new assertions as part of the website build.
for path in (HERE.parent/'work/short_paper_data').glob('assertions_*.json'):
    raw=json.loads(path.read_text(encoding='utf-8'))
    for assertion in raw.get('accepted',[]):
        ident=assertion['source'];sentence=assertion['sentence']
        if ident in ids and sentence not in assertions[ident]:assertions[ident].append(sentence)
for m in state['mentions']:
    if m['source'] in ids:
        if m.get('original_source',m['source'])==m['source']:mentions[m['source']].append({'target':m['target'],'name':m['literal_name']})
        else:merged_mentions[m['source']].append({'target':m['target'],'name':m['literal_name'],'sourceImage':m['original_source']})
    if m['source'] in ids and m['target'] in ids:
        if m.get('original_source',m['source'])==m['source']:incoming[m['target']].append({'source':m['source'],'name':byid[m['source']]['name']})
        else:merged_incoming[m['target']].append({'source':m['source'],'name':byid[m['source']]['name'],'sourceImage':m['original_source']})
IMAGE_SIDE,IMAGE_QUALITY=map(int,os.environ.get('VLMPEDIA_IMAGE_PROFILE','1400:80').split(':'))
THUMB_SIDE,THUMB_QUALITY=400,78
available=[n for n in nodes if (LAB/(n['id']+'.png')).exists()]
if len(available)>4000:
    # Estimate with a small deterministic spread across the actual corpus.
    # Leave room for entity JSON, vendor assets and archived preview files.
    sample=[available[round(i*(len(available)-1)/15)] for i in range(16)]
    for side,quality,thumb_side,thumb_quality in [(900,60,320,60),(900,50,320,55),(800,55,300,55),(750,50,280,50)]:
        sizes=[]
        for n in sample:
            im=Image.open(LAB/(n['id']+'.png')).convert('RGB');im.thumbnail((side,side))
            out=io.BytesIO();im.save(out,'WEBP',quality=quality,method=4)
            im.thumbnail((thumb_side,round(thumb_side*.75)))
            thumb=io.BytesIO();im.save(thumb,'WEBP',quality=thumb_quality,method=4)
            sizes.append(out.tell()+thumb.tell())
        IMAGE_SIDE,IMAGE_QUALITY,THUMB_SIDE,THUMB_QUALITY=side,quality,thumb_side,thumb_quality
        if sum(sizes)/len(sizes)*len(available)<780*1024**2:break
    print('Preview profile',IMAGE_SIDE,IMAGE_QUALITY,THUMB_SIDE,THUMB_QUALITY,flush=True)
IMAGE_PROFILE=f'{IMAGE_SIDE}px-q{IMAGE_QUALITY}-thumb{THUMB_SIDE}-q{THUMB_QUALITY}-v2'
image_manifest=HERE/'.cache/web_image_profile.json'
previous_profile=json.loads(image_manifest.read_text()).get('profile') if image_manifest.exists() else None
def images(n):
    ident=n['id'];p=LAB/(ident+'.png');dest=HERE/'images'/(ident+'.webp')
    if p.exists() and (not dest.exists() or previous_profile!=IMAGE_PROFILE):
        im=Image.open(p).convert('RGB');im.thumbnail((IMAGE_SIDE,IMAGE_SIDE));im.save(dest,'WEBP',quality=IMAGE_QUALITY,method=4)
        im.thumbnail((THUMB_SIDE,round(THUMB_SIDE*.75)));im.save(HERE/'images/thumbs'/(ident+'.webp'),'WEBP',quality=THUMB_QUALITY,method=4)
    return p.exists()
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:has_images=dict(zip([n['id'] for n in nodes],pool.map(images,nodes)))
image_manifest.write_text(json.dumps({'profile':IMAGE_PROFILE}),encoding='utf-8')
catalog=[];hotspots=0;with_boxes=0;statement_count=0
for n in nodes:
    ident=n['id'];has_image=has_images[ident];ocr=HERE/'.cache/ocr'/(ident+'.json')
    data=json.loads(ocr.read_text(encoding='utf-8')) if ocr.exists() else {}
    boxes=[b for b in data.get('boxes',[]) if b['target'] in ids and b['target']!=ident]
    hotspots+=len(boxes);with_boxes+=bool(boxes)
    width,height=Image.open(LAB/(ident+'.png')).size if has_image else (0,0)
    record={'id':ident,'name':n['name'],'depth':n['depth'],'status':n['status'],'hasImage':has_image,'unknown':n.get('unknown_subject',False),'parent':n.get('first_parent'),'geo':geos[ident]}
    catalog.append(record)
    sentences=n.get('assertions') or assertions[ident]
    statement_count+=len(sentences)
    literal=n.get('literal_text') or '\n'.join(line['text'] for line in data.get('lines',[]))
    detail={'id':ident,'text':literal,'assertions':sentences,'outgoing':mentions[ident],'mergedOutgoing':merged_mentions[ident],'incoming':incoming[ident],'mergedIncoming':merged_incoming[ident],'boxes':boxes,'width':width,'height':height,'sha256':n.get('image_sha256'),'ocrMethod':data.get('method'),'transcriptionSource':'GPT-4.1-mini' if n.get('literal_text') else 'RapidOCR fallback'}
    (HERE/'data/entities'/(ident+'.json')).write_text(json.dumps(detail,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
stats={'entities':len(nodes),'images':sum(has_images.values()),'hotspots':hotspots,'imagesWithHotspots':with_boxes,'geo':dict(collections.Counter(g['kind'] for g in geos.values())),'mentionEdges':sum(1 for m in state['mentions'] if m['source'] in ids and m['target'] in ids)}
stats['statements']=statement_count
(HERE/'data/catalog.json').write_text(json.dumps({'title':'VLMpedia','seed':'Paris','model':'black-forest-labs/flux-3-image-klein','scope':'Full recursive collection, including unexpanded frontier entities','stats':stats,'entities':catalog,'redirects':state.get('redirects',{})},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
# Keep only matching pilot assertions from the existing offline extraction.
sample=HERE.parent/'work/acl_short/data/assertion_sample.json'
if sample.exists():(HERE/'data/assertion_sample.json').write_bytes(sample.read_bytes())
VENDOR={'leaflet.js':'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js','leaflet.css':'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css','leaflet.LICENSE':'https://raw.githubusercontent.com/Leaflet/Leaflet/v1.9.4/LICENSE','leaflet.markercluster.js':'https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js','MarkerCluster.css':'https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css','markercluster.LICENSE':'https://raw.githubusercontent.com/Leaflet/Leaflet.markercluster/v1.5.3/MIT-LICENCE.txt'}
for name,url in VENDOR.items():
    dest=HERE/'vendor'/name
    if not dest.exists():
        try:
            with urllib.request.urlopen(url,timeout=60) as r:dest.write_bytes(r.read())
        except Exception as e:print('VENDOR WARNING',name,str(e),flush=True)
(HERE/'.nojekyll').touch()
print('EXPORTED',json.dumps(stats),flush=True)
print('Web image bytes',sum(p.stat().st_size for p in (HERE/'images').rglob('*.webp')),flush=True)
