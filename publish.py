"""Upload image batches before the catalog, avoiding large HTTP push timeouts."""
import json
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

def publish(site,stats,chunk_mib=96):
    site=Path(site).resolve()
    git=['git','-c','safe.directory='+str(site).replace('\\','/'),'-C',str(site)]
    def command(parts,raw=False):
        result=subprocess.run(parts,capture_output=True)
        if result.returncode:raise RuntimeError(result.stderr.decode('utf-8',errors='replace')[-2000:])
        return result.stdout if raw else result.stdout.decode('utf-8',errors='replace').strip()
    def push():
        command(git+['-c','http.sslBackend=openssl','push','origin','main'])
    # A previous invocation may have committed a batch but timed out pushing it.
    head=command(git+['rev-parse','HEAD'])
    remote=command(git+['-c','http.sslBackend=openssl','ls-remote','origin','refs/heads/main']).split()[0]
    if head!=remote:
        print('Resuming unpublished commit '+head[:8],flush=True);push()
    paths=command(git+['ls-files','-z','--modified','--others','--exclude-standard','--','images'],raw=True).decode('utf-8').split('\0')
    paths=list(dict.fromkeys(p for p in paths if p))
    batches=[];batch=[];size=0
    for path in sorted(paths):
        length=(site/path).stat().st_size if (site/path).exists() else 0
        if batch and size+length>chunk_mib*1024**2:
            batches.append(batch);batch=[];size=0
        batch.append(path);size+=length
    if batch:batches.append(batch)
    for i,batch in enumerate(batches,1):
        with tempfile.NamedTemporaryFile(delete=False,suffix='.paths') as f:
            pathfile=Path(f.name);f.write(b'\0'.join(p.encode('utf-8') for p in batch)+b'\0')
        try:command(git+['add','--pathspec-from-file='+str(pathfile),'--pathspec-file-nul'])
        finally:pathfile.unlink()
        command(git+['commit','-m',f'Preload canonical infographic assets: batch {i}/{len(batches)}'])
        print(f'Uploading image batch {i}/{len(batches)} ({len(batch)} files)',flush=True)
        push();print(f'Uploaded image batch {i}/{len(batches)}',flush=True)
    command(git+['add','assets','data','scripts','README.md','.nojekyll'])
    dirty=subprocess.run(git+['diff','--cached','--quiet']).returncode
    if dirty:command(git+['commit','-m',f'Publish canonical VLMpedia catalog: {stats["images"]} infographics'])
    push();sha=command(git+['rev-parse','HEAD']);print('PUSHED FINAL CATALOG '+sha,flush=True)
    triggered=False
    for i in range(150):
        build=json.loads(command(['gh','api','repos/srazniewski/VLMpedia/pages/builds/latest']))
        if build.get('commit')==sha and build.get('status')=='built':break
        if build.get('commit')==sha and build.get('status')=='errored':raise RuntimeError('Pages build failed: '+str(build.get('error')))
        if i>=6 and build.get('commit')!=sha and not triggered:
            command(['gh','api','repos/srazniewski/VLMpedia/pages/builds','--method','POST']);triggered=True
        time.sleep(5)
    else:raise RuntimeError('Pages deployment monitoring timed out')
    url='https://srazniewski.github.io/VLMpedia/'
    with urllib.request.urlopen(url+'data/catalog.json?revision='+sha,timeout=120) as r:live=json.load(r)
    if live['stats']!=stats:raise RuntimeError('Live catalog differs from local catalog')
    return {'commit':sha,'url':url,'verified':True}
