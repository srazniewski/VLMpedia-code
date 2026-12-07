"""Reversible graph migration. Raw infographics and API records are untouched."""
import argparse
import collections
import datetime
import json
import shutil
from pathlib import Path
from canonical import LabelIndex, norm

POLICY = ('Unicode accent/case/punctuation/whitespace normalization, then greedy '
          'Levenshtein distance <=1 to a canonical representative. Arabic digit '
          'sequences and Roman-numeral tokens must match exactly. Prefer already '
          'elicited representatives, then earliest discovery ID. No semantic '
          'linking. Exact aliases retained; no transitive fuzzy chains.')

def migrate(lab, apply=False):
    lab = Path(lab)
    path = lab/'state.json'
    state = json.loads(path.read_text(encoding='utf-8'))
    index = LabelIndex()
    ordered = sorted(state['nodes'], key=lambda n: (
        not (lab/(n['id']+'.png')).exists(), int(n['id'][1:])))
    redirects = dict(state.get('redirects', {}))
    kept, removed = {}, []
    for node in ordered:
        key = norm(node['name'])
        target = index.find(key)
        if target is None:
            index.add(key, node['id'])
            kept[node['id']] = node
        else:
            redirects[node['id']] = target
            removed.append({**node, 'canonical_id': target})
            index.alias(key, target)
    def resolve(ident):
        seen = set()
        while ident in redirects:
            if ident in seen:
                raise ValueError('Redirect cycle')
            seen.add(ident)
            ident = redirects[ident]
        return ident
    redirects = {key: resolve(value) for key, value in redirects.items()}
    aliases = dict(state.get('label_aliases', {}))
    for node in removed:
        aliases[node['key']] = resolve(node['id'])
    aliases = {key: resolve(value) for key, value in aliases.items()}
    for n in kept.values():
        p = resolve(n.get('first_parent'))
        if p == n['id']:
            p = None if n['id'] == 'q0000' else 'q0000'
        n['first_parent'] = p
    mentions = []
    for mention in state['mentions']:
        old_source = mention['source']
        # A duplicate poster contributes no outgoing facts or mentions.
        # Only inbound names redirect to the retained representative.
        if (mention.get('original_source', old_source) != old_source
                or resolve(old_source) != old_source):
            continue
        mention['target'] = resolve(mention['target'])
        mention.pop('original_source', None)
        mentions.append(mention)
    discarded_mentions = len(state['mentions']) - len(mentions)
    state['mentions'] = mentions
    before = len(state['nodes'])
    state['nodes'] = sorted(kept.values(), key=lambda n: int(n['id'][1:]))
    state['queue'] = list(dict.fromkeys(resolve(q) for q in state['queue']
                                      if kept[resolve(q)]['status'] == 'queued'))
    state['redirects'] = redirects
    state['label_aliases'] = aliases
    state['next_node_number'] = max([int(n['id'][1:]) for n in state['nodes']]
                                   +[int(q[1:]) for q in redirects]+[-1])+1
    state['policy']['normalization'] = POLICY
    state.pop('summary', None)
    report = {'before_labels': before, 'after_labels': len(kept),
              'merged_labels': len(removed),
              'discarded_duplicate_mentions': discarded_mentions,
              'merged_elicited_labels': sum((lab/(n['id']+'.png')).exists() for n in removed),
              'remaining_elicited': sum((lab/(n['id']+'.png')).exists() for n in kept.values()),
              'remaining_queued': len(state['queue']),
              'examples': [{'label': n['name'], 'target': kept[resolve(n['id'])]['name'],
                            'id': n['id'], 'canonical_id': resolve(n['id'])} for n in removed]}
    if apply:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        archive = lab/'deduplication'/stamp
        archive.mkdir(parents=True)
        shutil.copyfile(path, archive/'state_before.json')
        (archive/'removed_nodes.json').write_text(json.dumps(removed, ensure_ascii=False, indent=2), encoding='utf-8')
        (archive/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp.replace(path)
    return report

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--data', required=True)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    print(json.dumps(migrate(args.data, args.apply), ensure_ascii=True, indent=2))
