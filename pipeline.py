"""Run paid recursion, overlapping local OCR, geolocation, export and publication."""
import argparse
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
from crawl import load, save, now

ROOT=Path(__file__).resolve().parent

def main(args):
    data=Path(args.data).resolve();site=Path(args.site).resolve()
    run=data/'runs'/args.run_id;run.mkdir(parents=True,exist_ok=True)
    report_path=run/'pipeline.json'
    report=load(report_path) if report_path.exists() else {'started_utc':now(),'started_epoch':time.time(),'ocr_passes':[],'stages':{}}
    if report.get('complete'):print('PIPELINE ALREADY COMPLETE',flush=True);return
    env={**os.environ,'VLMPEDIA_SITE':str(site),'PYTHONIOENCODING':'utf-8'}
    def stage(name,command):
        start=time.time();print('START '+name,flush=True)
        with (run/(name+'.log')).open('a',encoding='utf-8') as log:
            result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT)
        item={'started_epoch':start,'wall_seconds':time.time()-start,'exit_code':result.returncode,'finished_utc':now()}
        report['stages'].setdefault(name,[]).append(item)
        save(report_path,report)
        if result.returncode:raise RuntimeError(name+' failed; see '+str(run/(name+'.log')))
        print('DONE '+name+' '+str(round(item['wall_seconds'],1))+'s',flush=True)
    crawl=[sys.executable,'-u',str(ROOT/'crawl.py'),'--data',str(data),'--run-id',args.run_id,
           '--budget',str(args.budget),'--target',str(args.target),'--workers',str(args.workers)]
    with (run/'elicitation.log').open('a',encoding='utf-8') as log:
        proc=subprocess.Popen(crawl,env=env,stdout=log,stderr=subprocess.STDOUT)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            ocr=None;last=-1000;pass_number=len(report['ocr_passes'])
            while proc.poll() is None:
                if ocr and ocr.done():
                    ocr.result();report['ocr_passes'].append(pass_number);pass_number+=1;ocr=None
                count=len(list(data.glob('q*.png')))
                if ocr is None and count-last>=200:
                    last=count
                    ocr=pool.submit(stage,'ocr_'+str(pass_number),[sys.executable,'-u',str(ROOT/'scripts/ocr.py'),str(data),'--overlap-pass'])
                time.sleep(20)
            if ocr:ocr.result()
        if proc.returncode:raise RuntimeError('Elicitation failed; inspect elicitation.log')
    report['elicitation']=load(run/'run.json');save(report_path,report)
    stage('ocr_final',[sys.executable,'-u',str(ROOT/'scripts/ocr.py'),str(data)])
    stage('geolocation',[sys.executable,'-u',str(ROOT/'scripts/geocode.py'),str(data/'state.json')])
    # Keep previews within GitHub Pages' site limit as the corpus grows.
    # Full-resolution PNGs are kept separately without alteration.
    current=load(data/'state.json')
    image_count=sum((data/(n['id']+'.png')).exists() for n in current['nodes'])
    if image_count>4000:env.setdefault('VLMPEDIA_IMAGE_PROFILE','900:60')
    stage('export',[sys.executable,'-u',str(ROOT/'scripts/prepare.py'),str(data)])
    stage('validation',[sys.executable,'-u',str(ROOT/'scripts/check.py')])
    catalog=load(site/'data/catalog.json')
    public=[p for p in site.rglob('*') if p.is_file() and not any(k in ('.git','.cache','__pycache__') for k in p.relative_to(site).parts)]
    sizes={'raw_png_images':sum(p.stat().st_size for p in data.glob('q*.png')),
           'published_site':sum(p.stat().st_size for p in public),
           'ocr_cache':sum(p.stat().st_size for p in (site/'.cache/ocr').glob('*.json')),
           'geolocation_cache':sum(p.stat().st_size for p in (site/'.cache/geocoding').glob('*.json'))}
    if sizes['published_site']>950*1024**2:raise RuntimeError('Site exceeds GitHub Pages safety ceiling')
    report['stats']=catalog['stats'];report['filesizes_bytes']=sizes
    public_report={'run_id':args.run_id,'stats':catalog['stats'],'filesizes_bytes':sizes,
                   'elicitation':report['elicitation'],'processing_stages':report['stages'],
                   'note':'OCR partly overlaps elicitation. Raw PNGs include retained archived duplicates. Frontier labels do not appear on the map.'}
    save(site/'data/run-summary.json',public_report);save(report_path,report)
    if args.publish:
        from publish import publish
        start=time.time()
        report['publication']={**publish(site,catalog['stats']),'wall_seconds':time.time()-start}
    report['complete']=True;report['finished_utc']=now();report['wall_seconds']=time.time()-report['started_epoch']
    save(report_path,report);print('PIPELINE COMPLETE '+json.dumps({'stats':report['stats'],'filesizes_bytes':sizes,'wall_seconds':report['wall_seconds']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('data','site','run-id'):p.add_argument('--'+key,required=True)
    p.add_argument('--budget',type=float,required=True)
    p.add_argument('--target',type=int,default=10000)
    p.add_argument('--workers',type=int,default=32)
    p.add_argument('--publish',action='store_true')
    main(p.parse_args())
