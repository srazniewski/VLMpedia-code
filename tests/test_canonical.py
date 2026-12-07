import json
import random
import tempfile
import unittest
from pathlib import Path
from canonical import LabelIndex, norm, numerals, within_one
from deduplicate import migrate

def distance(a, b):
    row = list(range(len(b)+1))
    for i, ca in enumerate(a, 1):
        nxt = [i]
        for j, cb in enumerate(b, 1):
            nxt.append(min(nxt[-1]+1, row[j]+1, row[j-1]+(ca != cb)))
        row = nxt
    return row[-1]

class CanonicalTests(unittest.TestCase):
    def test_examples_and_protected_numerals(self):
        idx = LabelIndex()
        idx.add(norm('Baixa'), 'a')
        self.assertEqual(idx.find(norm('baixas')), 'a')
        self.assertEqual(idx.find(norm('baixo')), 'a')
        for a,b in [('Louis XIV','Louis XV'),('World War I','World War II'),
                    ('Boeing 747','Boeing 737'),('Henry V','Henry')]:
            idx = LabelIndex(); idx.add(norm(a), 'a')
            self.assertIsNone(idx.find(norm(b)))
        idx = LabelIndex(); idx.add(norm('Louis XIV'), 'a')
        self.assertEqual(idx.find(norm('Loui XIV')), 'a')

    def test_index_matches_exhaustive_reference(self):
        rng = random.Random(12)
        idx = LabelIndex(); keys=[]
        for i in range(500):
            key = ''.join(rng.choices('abcef ',k=rng.randrange(2,9))).strip()
            if not key: continue
            expected = next((str(j) for j,k in enumerate(keys)
                             if numerals(k)==numerals(key) and distance(k,key)<=1),None)
            self.assertEqual(idx.find(key), expected, key)
            if expected is None:
                idx.add(key,str(len(keys)));keys.append(key)

    def test_migration_discards_duplicate_edges_and_preserves_retained_image(self):
        with tempfile.TemporaryDirectory() as d:
            lab=Path(d)
            nodes=[{'id':f'q{i:04d}','name':n,'key':norm(n),'status':'queued',
                    'first_parent':None,'depth':0} for i,n in enumerate(['Baixa','Baixas','Louis XIV','Louis XV'])]
            (lab/'q0001.png').write_bytes(b'original')
            state={'nodes':nodes,'queue':[n['id'] for n in nodes],
                   'mentions':[{'source':'q0000','target':'q0001','literal_name':'Baixas'}], 'policy':{}}
            (lab/'state.json').write_text(json.dumps(state))
            report=migrate(lab,True)
            self.assertEqual(report['merged_labels'],1)
            out=json.loads((lab/'state.json').read_text())
            self.assertEqual(out['redirects']['q0000'],'q0001')
            self.assertEqual(out['mentions'],[])
            self.assertEqual((lab/'q0001.png').read_bytes(),b'original')

if __name__=='__main__': unittest.main()
