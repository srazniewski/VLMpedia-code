from pathlib import Path
import json,collections
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'work/infographic_queue_crawl';SITE=ROOT/'VLMpedia'
s=json.loads((RAW/'state.json').read_text(encoding='utf-8'));affected={m['source'] for m in s['mentions'] if m.get('original_source',m['source'])!=m['source']}
missing=[]
for ident in affected:
    d=json.loads((SITE/'data/entities'/(ident+'.json')).read_text(encoding='utf-8'));ms=[m for m in s['mentions'] if m['source']==ident]
    expected=collections.Counter((m['target'],m['literal_name']) for m in ms if m.get('original_source',ident)==ident)
    assert collections.Counter((m['target'],m['name']) for m in d['outgoing'])==expected,ident
    assert len(d['outgoing'])+len(d['mergedOutgoing'])==len(ms),ident
    for m in d['mergedOutgoing']:
        if not (SITE/'images'/(m['sourceImage']+'.webp')).exists():missing.append(m['sourceImage'])
assert not missing,sorted(set(missing))
d=json.loads((SITE/'data/entities/q0321.json').read_text(encoding='utf-8'))
assert not any(m['name'] in ['Roman Aquila','Virgil','Aeneid'] for m in d['outgoing'])
assert {m['sourceImage'] for m in d['mergedOutgoing'] if m['name'] in ['Roman Aquila','Virgil','Aeneid']}=={'q0359'}
a=json.loads((ROOT/'work/review_revision/atomic_audit.json').read_text(encoding='utf-8'));claims=[c for r in a['sample'] for c in r['atomic_claims']]
assert len(a['sample'])==50 and len(claims)==113
assert len({c['claim_id'] for c in claims})==113
assert collections.Counter(c['label'] for c in claims)==a['summary']['labels']
assert all(c['sources'] or c['label']=='insufficient_evidence' for c in claims)
print('Passed: 53 source-provenance pages; all archived source images exist; 50 parent texts / 113 unique annotated claims.')
