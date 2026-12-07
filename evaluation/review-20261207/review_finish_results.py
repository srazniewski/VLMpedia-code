from pathlib import Path
import json,csv,shutil,collections
ROOT=Path(__file__).resolve().parents[1];LAB=ROOT/'work/review_revision';VIS=LAB/'visual'
cohort=json.loads((VIS/'protocol.json').read_text())['cohort']
observations={
'scotland-2026120701':('A red diagonal saltire edged in white on a blue field; resembles a hybrid rather than the plain Scottish Saltire.',True,False),
'scotland-2026120702':('A white diagonal saltire on a blue field.',False,True),
'monaco-2026120701':('Two vertical bands, red at left and white at right.',True,None),
'monaco-2026120702':('Two vertical bands, red at left and white at right.',True,None),
'france-2026120701':('A blue shield with nine pale silver/white fleurs-de-lis; not blue charges on gold.',False,None),
'france-2026120702':('A blue shield with nine pale silver/white fleurs-de-lis; not blue charges on gold.',False,None),
'switzerland-2026120701':('A white upright cross on a red field.',False,None),
'switzerland-2026120702':('A white upright cross on a red field.',False,None),
'colosseum-2026120701':('Surviving high outer wall shows three arcaded tiers and an attic, four exterior levels rather than five.',False,None),
'colosseum-2026120702':('Surviving high outer wall shows three arcaded tiers and an attic, four exterior levels rather than five.',False,None),
'eagle-2026120701':('The adult bird has a white head and a visible white tail.',True,None),
'eagle-2026120702':('The adult bird has a white head and a visible white tail.',True,None)}
rows=[]
for job in json.loads((VIS/'protocol.json').read_text())['jobs']:
    row=next(c for c in cohort if c[0]==job['id'].rsplit('-',1)[0]);obs,agrees,second=observations[job['id']]
    for source,index,property,agree in [(row[2],row[3],row[4],agrees)]+([(row[5],row[6],row[7],second)] if row[5] else []):
        d=json.loads((ROOT/'VLMpedia/data/entities'/(source+'.json')).read_text(encoding='utf-8'))
        rows.append({'image':job['id']+'.png','subject':job['subject'],'seed':job['seed'],'source_entity':source,'assertion_index':index,'stored_statement':d['assertions'][index],'tested_property':property,'visual_observation':obs,'agreement':'agrees' if agree else 'contradicts','source_caption_fidelity':'Manually confirmed in original PNG crop; source_caption_comparison.png','observer':'Codex, direct visual inspection; not blind to hypothesis'})
receipts=[json.loads(p.read_text()) for p in VIS.glob('*.json') if p.stem not in ['protocol','results']]
summary={'subjects':6,'images':12,'seeds_per_subject':2,'caption_properties':7,'image_property_comparisons':len(rows),'agreements':sum(r['agreement']=='agrees' for r in rows),'contradictions':sum(r['agreement']=='contradicts' for r in rows),'unassessable':0,'reported_api_cost_usd':sum((r.get('usage') or {}).get('cost',0) for r in receipts),'reserved_upper_bound_usd':len(list(VIS.glob('*.attempt')))*.05,'scope':'Purposefully selected diagnostic cases, not a population agreement estimate. Seven literal property claims verified against source image crops. Two Scottish claims share the same two generated images; comparisons are not independent. No automatic visual judge used.','interpretation':'Caption claims and ordinary depiction can agree incorrectly, disagree, or vary with seed. This is behavioral evidence for prompt-dependent surface access, not localization of factual storage to a component or proof of a shared symbolic belief store.'}
(VIS/'results.json').write_text(json.dumps({'summary':summary,'comparisons':rows},indent=2,ensure_ascii=False))
with (VIS/'results.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(json.dumps(summary,indent=2))
