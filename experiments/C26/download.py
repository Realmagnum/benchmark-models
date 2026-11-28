"""Resume the pinned public artifact without exposing partial weights as a GGUF.

Uses the user's existing HF login automatically, never stores credentials.
This downloader does not start GPU inference or modify the live gateway.
"""
import argparse, concurrent.futures, hashlib, json, os, pathlib, threading, time
import requests
from huggingface_hub import get_token
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--workers',type=int,default=32,choices=range(1,65),metavar='1..64')
args=parser.parse_args()

ROOT=pathlib.Path(r'D:\AI\models\sage-a15-apex-miniplus')
FINAL=ROOT/'Sage-A1.5.APEX-I-MiniPlus-V2.1.gguf'
PARTIAL=FINAL.with_suffix('.gguf.partial')
STATE=PARTIAL.with_suffix('.partial.ranges1.json')
SIZE=15230815712
SHA='70af13c8e8914d79fe217b68f40879a07dfe8c2a1cb88e6d0de13af17f329842'
URL='https://huggingface.co/IsValorum/Sage-A1.5-APEX-I-MiniPlus-V2.1-GGUF/resolve/d7a48aec858865a85b31f7d6848a134d1abdebec/'+FINAL.name
CHUNK=1048576
EVIDENCE=pathlib.Path(r'D:\AI\evidence\benchmark-models\C26\20261026')
EVIDENCE.mkdir(parents=True,exist_ok=True)
ROOT.mkdir(parents=True,exist_ok=True)
instance_lock=(ROOT/'.download.lock').open('a+b')
if instance_lock.tell()==0:instance_lock.write(b'0');instance_lock.flush()
instance_lock.seek(0)
if os.name=='nt':
    import msvcrt
    msvcrt.locking(instance_lock.fileno(),msvcrt.LK_NBLCK,1)
else:
    import fcntl
    fcntl.flock(instance_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
if FINAL.exists():
    with FINAL.open('rb') as existing:existing_hash=hashlib.file_digest(existing,'sha256').hexdigest()
    if existing_hash!=SHA:raise RuntimeError('An unexpected final artifact exists; it was preserved')
    FINAL.with_suffix('.gguf.sha256').write_text(SHA+'\n',encoding='ascii')
    (EVIDENCE/'download-progress.json').write_text(json.dumps({'status':'verified','verified_complete':True,'downloaded_bytes':SIZE,'expected_bytes':SIZE}),encoding='utf-8')
    print('Pinned Sage artifact is already verified.',flush=True)
    raise SystemExit(0)
done=set(json.loads(STATE.read_text(encoding='utf-8'))) if STATE.exists() else set()
if not PARTIAL.exists():
    with PARTIAL.open('wb') as f:f.truncate(SIZE)
lock=threading.Lock();local=threading.local();token=get_token();started=time.time()
def progress(status):
    data={'status':status,'verified_complete':status=='verified','completed_chunks':len(done),'total_chunks':(SIZE+CHUNK-1)//CHUNK,'downloaded_bytes':sum(min(CHUNK,SIZE-i*CHUNK) for i in done),'expected_bytes':SIZE,'elapsed_s':round(time.time()-started,1)}
    tmp=EVIDENCE/'download-progress.tmp';tmp.write_text(json.dumps(data,indent=2),encoding='utf-8');os.replace(tmp,EVIDENCE/'download-progress.json')
def fetch(i):
    if not hasattr(local,'session'):local.session=requests.Session()
    a=i*CHUNK;b=min(SIZE,a+CHUNK)-1
    headers={'Range':f'bytes={a}-{b}','User-Agent':'benchmark-models-C26'}
    if token:headers['Authorization']='Bearer '+token
    for attempt in range(8):
        try:
            with local.session.get(URL,headers=headers,timeout=(20,40)) as response:
                response.raise_for_status()
                if response.status_code!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):raise RuntimeError('Unexpected range')
                data=response.content
            if len(data)!=b-a+1:raise RuntimeError('Short range')
            with PARTIAL.open('r+b') as f:f.seek(a);f.write(data)
            with lock:
                done.add(i);tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(sorted(done)),encoding='utf-8');os.replace(tmp,STATE);progress('downloading')
                if len(done)%128==0:print('Completed MiB:',len(done),flush=True)
            return
        except Exception as error:
            if attempt==7:
                with lock:progress('download_error')
                raise RuntimeError(f'Chunk {i} failed: {type(error).__name__}') from None
            time.sleep(min(2**attempt,30))
progress('downloading')
with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
    list(pool.map(fetch,(i for i in range((SIZE+CHUNK-1)//CHUNK) if i not in done)))
with PARTIAL.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
if actual!=SHA:
    progress('hash_failed');raise RuntimeError('Artifact SHA256 mismatch; partial file preserved')
os.replace(PARTIAL,FINAL)
FINAL.with_suffix('.gguf.sha256').write_text(SHA+'\n',encoding='ascii')
progress('verified');print('Sage MiniPlus verified. GPU tests remain a separate step.',flush=True)
