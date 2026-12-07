import os
"""Structural checks for static data, OCR links and published assets."""
from pathlib import Path
import json,re,math
HERE=Path(os.environ.get('VLMPEDIA_SITE',str(Path(__file__).resolve().parents[2]/('VLMpedia' if (Path(__file__).resolve().parents[2]/'VLMpedia').exists() else 'T2Ipedia')))).resolve()
c=json.loads((HERE/'data/catalog.json').read_text(encoding='utf-8'));entities=c['entities'];ids={e['id'] for e in entities}
assert len(entities)>0 and len(ids)==len(entities)
count=0;images=0
for e in entities:
    d=json.loads((HERE/'data/entities'/(e['id']+'.json')).read_text(encoding='utf-8'))
    assert -90<=e['geo']['lat']<=90 and -180<=e['geo']['lon']<=180
    assert e['geo']['kind'] in ['direct','associated','context']
    assert e['geo']['source'].startswith('https://')
    if e['hasImage']:
        assert d.get('ocrMethod'),'Missing OCR: '+e['id']
        assert (HERE/'images'/(e['id']+'.webp')).is_file()
        assert (HERE/'images/thumbs'/(e['id']+'.webp')).is_file();images+=1
    for b in d['boxes']:
        assert b['target'] in ids and b['target']!=e['id']
        assert all(math.isfinite(b[k]) for k in ['x','y','w','h'])
        assert 0<=b['x']<100 and 0<=b['y']<100 and b['w']>0 and b['h']>0
        assert b['x']+b['w']<=100.01 and b['y']+b['h']<=100.01
        assert b['target'] in {n['target'] for n in d['outgoing']};count+=1
assert count==c['stats']['hotspots'] and images==c['stats']['images']
for name in ['leaflet.css','leaflet.js','MarkerCluster.css','leaflet.markercluster.js','leaflet.LICENSE','markercluster.LICENSE']:assert (HERE/'vendor'/name).is_file()
# Check only publishable sources, never local credentials or ignored caches.
for folder in ['data','scripts','assets','.github']:
    for p in (HERE/folder).rglob('*'):
        if p.is_file() and p.suffix in ['.py','.js','.json','.html','.yml']:
            assert not re.search(rb'sk-or-v1-[0-9a-f]{20,}',p.read_bytes()),str(p)
assert count>0,'Run local OCR and re-export before publication.'
print('PASS:',len(entities),'entities,',images,'images, valid coordinates,',count,'bounded clickable links; no API credentials in site data.')
