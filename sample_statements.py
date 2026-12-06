"""Uniformly sample stored textual statements from an exported site checkout."""
import argparse,json,random
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--site',type=Path,required=True)
p.add_argument('--seed',type=int,default=20261206)
p.add_argument('--size',type=int,default=50)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
catalog=json.loads((a.site/'data/catalog.json').read_text(encoding='utf-8'))
population=[]
for entity in catalog['entities']:
    detail=json.loads((a.site/'data/entities'/(entity['id']+'.json')).read_text(encoding='utf-8'))
    for i,statement in enumerate(detail.get('assertions',[])):
        population.append({'entity_id':entity['id'],'entity':entity['name'],'assertion_index':i,'statement':statement})
sample=random.Random(a.seed).sample(population,a.size)
for i,row in enumerate(sample,1):row['sample_id']=i
out={'seed':a.seed,'unit':'stored caption-sentence occurrence, uniform without replacement','population':len(population),'entities':len(catalog['entities']),'infographics':catalog['stats']['images'],'sample':sample}
a.out.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print('Sampled',len(sample),'of',len(population),'stored textual statements.')
