from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[3]
s=json.loads((ROOT/'work/infographic_queue_crawl/state.json').read_text(encoding='utf-8'))
assert all(m.get('original_source',m['source'])==m['source'] for m in s['mentions'])
d=json.loads((ROOT/'VLMpedia/data/entities/q0321.json').read_text(encoding='utf-8'))
assert 'mergedOutgoing' not in d and 'mergedIncoming' not in d
assert not any(m['name']=='Virgil' for m in d['outgoing'])
assert not (ROOT/'VLMpedia/images/q0359.webp').exists()
a=json.loads((Path(__file__).parent/'atomic_audit.json').read_text(encoding='utf-8'))
assert len(a['sample'])==50 and sum(len(r['atomic_claims']) for r in a['sample'])==113
print('Duplicate poster discarded; Africa links and atomic-audit counts verified.')
