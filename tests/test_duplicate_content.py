import json,tempfile,unittest
from pathlib import Path
from deduplicate import migrate

class DuplicateContentTests(unittest.TestCase):
    def test_drop_duplicate_outgoing_keep_inbound_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=Path(directory)
            nodes=[{'id':i,'name':name,'key':name.lower(),'status':status,'first_parent':None} for i,name,status in [('q0000','Africa','done'),('q0001','Arrica','done'),('q0002','Virgil','queued')]]
            for ident in ['q0000','q0001']:(lab/(ident+'.png')).touch()
            state={'nodes':nodes,'queue':['q0002'],'policy':{},'mentions':[{'source':'q0000','target':'q0001','literal_name':'Arrica'},{'source':'q0001','target':'q0002','literal_name':'Virgil'},{'source':'q0000','target':'q0002','literal_name':'Virgil','original_source':'q0001'}]}
            (lab/'state.json').write_text(json.dumps(state))
            report=migrate(lab,apply=True);result=json.loads((lab/'state.json').read_text())
            self.assertEqual(report['discarded_duplicate_mentions'],2)
            self.assertEqual(result['mentions'],[{'source':'q0000','target':'q0000','literal_name':'Arrica'}])
            self.assertEqual(result['redirects']['q0001'],'q0000')
