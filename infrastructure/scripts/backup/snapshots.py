"""Quiesced, encrypted multi-database + file snapshots. No live restore mode."""
import argparse,contextlib,hashlib,io,json,os,re,secrets,shutil,subprocess,sys,tarfile,tempfile,time
from datetime import datetime,timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT=Path(__file__).resolve().parents[3]
MAGIC=b'ECHORENT-BACKUP-1\n'
DBS=('rental','equipment','payment')

def run(command,**kwargs):
    result=subprocess.run(command,cwd=ROOT,stderr=subprocess.PIPE,**kwargs)
    if result.returncode:raise RuntimeError('Command failed: '+command[0]+' (details withheld to protect configuration)')
    return result

def compose(project,files,env_file='.env'):
    command=['docker','compose','-p',project,'--env-file',env_file]
    if 'docker-compose.test.yml' in files:command+=['--env-file','.secrets/test-gateway.env']
    for filename in files:command+=['-f',str(filename)]
    return command

def private(path):
    if os.name=='nt':
        who=subprocess.check_output(['whoami'],text=True).strip()
        run(['icacls',str(path),'/inheritance:r','/grant:r',who+':F'],stdout=subprocess.DEVNULL)
    else:path.chmod(0o700 if path.is_dir() else 0o600)

def key_bytes(path,create=False):
    if not path.exists():
        if not create:raise ValueError('Recovery key is missing.')
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(secrets.token_bytes(32))
        private(path)
    key=path.read_bytes()
    if len(key)!=32:raise ValueError('Backup key must contain exactly 32 bytes.')
    return key

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def sql(command,service,statement):
    return run([*command,'exec','-T',service+'-db','psql','-U',service,'-d',service+'_db','-At','-c',statement],stdout=subprocess.PIPE).stdout.decode().strip()

def counts(command,service):
    tables=sql(command,service,"SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename").splitlines()
    parts=["SELECT '"+t.replace("'","''")+"' AS name,count(*) AS rows FROM \""+t.replace('"','""')+'"' for t in tables]
    return json.loads(sql(command,service,"SELECT json_object_agg(name,rows) FROM ("+' UNION ALL '.join(parts)+') q'))

def tar_inventory(path):
    inventory={}
    with tarfile.open(path) as archive:
        for entry in archive:
            if entry.isdir():continue
            if not entry.isfile() or '..' in Path(entry.name).parts or entry.name.startswith('/'):raise ValueError('Unsafe storage entry.')
            inventory[entry.name.removeprefix('./')]=hashlib.sha256(archive.extractfile(entry).read()).hexdigest()
    return inventory

def seal(folder,destination,key):
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
        for path in sorted(folder.iterdir()):archive.add(path,arcname=path.name)
    nonce=secrets.token_bytes(12)
    with destination.open('xb') as out:out.write(MAGIC+nonce+AESGCM(key).encrypt(nonce,buffer.getvalue(),MAGIC))
    private(destination)

def open_snapshot(source,folder,key):
    raw=source.read_bytes()
    if not raw.startswith(MAGIC):raise ValueError('Unsupported snapshot format.')
    nonce=raw[len(MAGIC):len(MAGIC)+12]
    plain=AESGCM(key).decrypt(nonce,raw[len(MAGIC)+12:],MAGIC)
    names={'manifest.json','rental.dump','equipment.dump','payment.dump','products.tar','evidence.tar'}
    with tarfile.open(fileobj=io.BytesIO(plain),mode='r:gz') as archive:
        if {entry.name for entry in archive}!=names:raise ValueError('Unexpected snapshot contents.')
        for entry in archive:
            if not entry.isfile() or entry.name not in names:raise ValueError('Unsafe snapshot entry.')
            with (folder/entry.name).open('xb') as out:shutil.copyfileobj(archive.extractfile(entry),out)
    manifest=json.loads((folder/'manifest.json').read_text())
    for filename,digest in manifest['checksums'].items():
        if filename not in names or sha(folder/filename)!=digest:raise ValueError('Snapshot checksum mismatch.')
    for storage in ('products','evidence'):
        if tar_inventory(folder/(storage+'.tar'))!=manifest['files'][storage]:raise ValueError('Image inventory mismatch.')
    return manifest

def status(value):
    path=ROOT/'storage'/'operations';path.mkdir(parents=True,exist_ok=True)
    temp=path/('backup-status-'+value['project']+'.tmp');temp.write_text(json.dumps(value),encoding='utf-8');temp.replace(path/('backup-status-'+value['project']+'.json'))

def retain(folder,project,daily=7,weekly=4):
    # Keep the newest daily snapshots and one per ISO week. Only called after verification.
    if daily<1 or weekly<0:raise ValueError('Keep at least one daily backup; weekly retention cannot be negative.')
    # Never prune another project's backups or legacy archives without a project suffix.
    files=sorted(folder.glob('echo-*-'+project+'.erbackup'),reverse=True);keep=set(files[:daily]);weeks=set()
    for path in files:
        stamp=datetime.strptime(path.name[5:20],'%Y%m%dT%H%M%S');week=stamp.isocalendar()[:2]
        if week not in weeks and len(weeks)<weekly:weeks.add(week);keep.add(path)
    for path in files:
        if path not in keep:path.unlink()

@contextlib.contextmanager
def backup_lock(project):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]+',project):raise ValueError('Invalid Compose project name.')
    directory=ROOT/'storage'/'operations';directory.mkdir(parents=True,exist_ok=True)
    with (directory/(project+'.backup.lock')).open('a+b') as stream:
        if os.name=='nt':
            import msvcrt
            stream.seek(0);stream.write(b'0');stream.flush();stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            if os.name=='nt':stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)

def backup(args):
    if args.daily<1 or args.weekly<0:raise ValueError('Keep at least one daily backup; weekly retention cannot be negative.')
    with backup_lock(args.project):return _backup(args)

def _backup(args):
    command=compose(args.project,args.compose,getattr(args,'env_file','.env'));key=key_bytes(args.key,create=True)
    args.output.mkdir(parents=True,exist_ok=True);private(args.output)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f');destination=args.output/f'echo-{stamp}-{args.project}.erbackup'
    running=run([*command,'ps','--services','--status','running'],stdout=subprocess.PIPE).stdout.decode().splitlines()
    writers=[s for s in ('nginx','rental','equipment','payment') if s in running]
    writer_ids=[run([*command,'ps','-q',s],stdout=subprocess.PIPE).stdout.decode().strip() for s in writers]
    started=time.monotonic();verified=False
    try:
        # Stop ingress AND all writers/workers before taking any database/file snapshot.
        if writers:run([*command,'stop','--timeout','60',*writers],stdout=subprocess.DEVNULL)
        with tempfile.TemporaryDirectory(prefix='echo-snapshot-') as temporary:
            folder=Path(temporary);private(folder)
            manifest={'format':1,'created_at':datetime.now(timezone.utc).isoformat(),'project':args.project,'consistency':'all ingress, business writers and workers stopped','databases':{},'files':{},'checksums':{},'images':{}}
            for service in DBS:
                with (folder/(service+'.dump')).open('wb') as out:run([*command,'exec','-T',service+'-db','pg_dump','-U',service,'-d',service+'_db','-Fc'],stdout=out)
                manifest['databases'][service]={'counts':counts(command,service),'schema':sql(command,service,'SELECT version_num FROM alembic_version')}
                # Validate the custom-format archive before declaring success.
                with (folder/(service+'.dump')).open('rb') as src:run([*command,'exec','-T',service+'-db','pg_restore','--list'],stdin=src,stdout=subprocess.DEVNULL)
            for storage,service in [('products','equipment'),('evidence','rental')]:
                container=run([*command,'ps','-aq',service],stdout=subprocess.PIPE).stdout.decode().strip()
                if not container:raise ValueError('Missing source container: '+service)
                source_path='/data/'+storage
                with (folder/(storage+'.tar')).open('wb') as out:
                    copied=subprocess.run(['docker','cp',container+':'+source_path+'/.','-'],cwd=ROOT,stdout=out,stderr=subprocess.PIPE)
                if copied.returncode and storage=='products':
                    # Legacy installs served assets inside the frontend image before persistent storage existed.
                    frontend=run([*command,'ps','-aq','frontend'],stdout=subprocess.PIPE).stdout.decode().strip()
                    with (folder/'products.tar').open('wb') as out:run(['docker','cp',frontend+':/usr/share/nginx/html/demo/products/.','-'],stdout=out)
                    manifest['legacy_product_images']=True
                elif copied.returncode:raise ValueError('Cannot snapshot '+storage)
                manifest['files'][storage]=tar_inventory(folder/(storage+'.tar'))
            for service in ('rental','equipment','payment','frontend'):
                container=run([*command,'ps','-aq',service],stdout=subprocess.PIPE).stdout.decode().strip()
                manifest['images'][service]=run(['docker','inspect',container,'--format','{{.Image}}'],stdout=subprocess.PIPE).stdout.decode().strip()
            manifest['checksums']={p.name:sha(p) for p in folder.iterdir()}
            (folder/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
            pending=destination.with_suffix('.partial')
            seal(folder,pending,key)
            with tempfile.TemporaryDirectory(prefix='echo-verify-') as verify:open_snapshot(pending,Path(verify),key)
            pending.rename(destination)
            verified=True
    finally:
        if writer_ids:run(['docker','start',*writer_ids],stdout=subprocess.DEVNULL)
        status({'project':args.project,'verified':verified,'at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.monotonic()-started,2)})
    if args.offsite:
        args.offsite.mkdir(parents=True,exist_ok=True);copy=args.offsite/destination.name;shutil.copy2(destination,copy);private(copy)
        if sha(copy)!=sha(destination):raise RuntimeError('Offsite copy checksum failed; retention skipped.')
    retain(args.output,args.project,args.daily,args.weekly)
    print(json.dumps({'verified':True,'snapshot':str(destination),'seconds':round(time.monotonic()-started,2),'row_counts':manifest['databases'],'file_counts':{k:len(v) for k,v in manifest['files'].items()}},indent=2))

def restore(args):
    if not re.fullmatch('echo-restore-[a-z0-9-]+',args.project):raise ValueError('Restore requires a new echo-restore-* project; live restore is deliberately unavailable.')
    existing=run(['docker','ps','-aq','--filter','label=com.docker.compose.project='+args.project],stdout=subprocess.PIPE).stdout.strip()
    volumes=run(['docker','volume','ls','-q','--filter','label=com.docker.compose.project='+args.project],stdout=subprocess.PIPE).stdout.strip()
    if existing or volumes:raise ValueError('Restore target already exists; refusing to overwrite any data.')
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='echo-restore-') as temporary:
        folder=Path(temporary);private(folder);manifest=open_snapshot(args.snapshot,folder,key_bytes(args.key))
        override=ROOT/'.test-artifacts'/f'{args.project}.json';override.parent.mkdir(exist_ok=True)
        services={s:{'image':image} for s,image in manifest['images'].items()}
        for service in DBS:services[service]['environment']={'VNPAY_TMN_CODE':'TESTONLY','GATEWAY_NETWORK_ENABLED':'false'}
        restore_test_secret=secrets.token_hex(32)
        for service in ('rental','payment'):services[service]['environment']['VNPAY_HASH_SECRET']=restore_test_secret
        services['nginx']={'ports':['127.0.0.1:'+str(args.port)+':80'],'networks':['backend','restore-edge']}
        override.write_text(json.dumps({'services':services,'networks':{'backend':{'internal':True},'restore-edge':{}}}),encoding='utf-8');private(override)
        # A clean base override avoids port merging and reuses only verified source images.
        base=json.loads(run([*compose(args.project,['docker-compose.yml'],args.env_file),'config','--format','json'],stdout=subprocess.PIPE).stdout)
        base['services']['nginx']['ports']=[]
        base.setdefault('volumes',{})['products']={'name':args.project+'_products'}
        if args.secrets_dir:
            for service in DBS:
                for mount in base['services'][service].get('volumes',[]):
                    if mount['target'] in ('/keys/public.pem','/keys/private.pem'):mount['source']=str(args.secrets_dir.resolve()/Path(mount['target']).name)
        for service,target in [('equipment','/data/products'),('frontend','/usr/share/nginx/html/demo/products')]:
            mounts=base['services'][service].get('volumes',[])
            base['services'][service]['volumes']=[m for m in mounts if m['target']!=target]+[{'type':'volume','source':'products','target':target,'read_only':service=='frontend'}]
        for service in ('rental','equipment','payment','frontend'):base['services'][service].pop('build',None)
        basefile=ROOT/'.test-artifacts'/f'{args.project}-base.json';basefile.write_text(json.dumps(base),encoding='utf-8');private(basefile)
        command=['docker','compose','-p',args.project,'-f',str(basefile),'-f',str(override)]
        run([*command,'up','-d','--no-build','--wait',*[s+'-db' for s in DBS]],stdout=subprocess.DEVNULL)
        for service in DBS:
            with (folder/(service+'.dump')).open('rb') as source:run([*command,'exec','-T',service+'-db','pg_restore','-U',service,'-d',service+'_db','--no-owner','--exit-on-error'],stdin=source,stdout=subprocess.DEVNULL)
            if counts(command,service)!=manifest['databases'][service]['counts']:raise ValueError(service+' restored row counts differ.')
            if sql(command,service,'SELECT version_num FROM alembic_version')!=manifest['databases'][service]['schema']:raise ValueError('Restored schema revision differs.')
        for storage,service in [('products','equipment'),('evidence','rental')]:
            with (folder/(storage+'.tar')).open('rb') as source:run([*command,'run','--rm','--no-deps','--entrypoint','sh',service,'-c','mkdir -p /data/'+storage+' && tar -C /data/'+storage+' -xf -'],stdin=source,stdout=subprocess.DEVNULL)
            check=folder/(storage+'-restored.tar')
            with check.open('wb') as out:run([*command,'run','--rm','--no-deps','--entrypoint','tar',service,'-C','/data/'+storage,'-cf','-','.'],stdout=out)
            if tar_inventory(check)!=manifest['files'][storage]:raise ValueError('Restored '+storage+' files differ.')
        run([*command,'up','-d','--no-build','--wait'],stdout=subprocess.DEVNULL)
        print(json.dumps({'restored':True,'project':args.project,'verified_all_row_counts':True,'verified_all_file_hashes':True,'network':'business/data internal; localhost gateway edge; external business gateway calls disabled','rto_seconds':round(time.monotonic()-started,2),'port':args.port,'compose_files':[str(basefile),str(override)]},indent=2))

def main():
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='action',required=True)
    common=argparse.ArgumentParser(add_help=False);common.add_argument('--key',type=Path,default=ROOT/'.secrets/backup.key')
    b=sub.add_parser('backup',parents=[common]);b.add_argument('--project',default='audio-rental-tests');b.add_argument('--env-file',default='.env');b.add_argument('--compose',action='append',default=None);b.add_argument('--output',type=Path,default=ROOT/'backups');b.add_argument('--offsite',type=Path,default=os.environ.get('BACKUP_OFFSITE_DIR'));b.add_argument('--daily',type=int,default=7);b.add_argument('--weekly',type=int,default=4)
    r=sub.add_parser('restore',parents=[common]);r.add_argument('snapshot',type=Path);r.add_argument('--env-file',default='.env');r.add_argument('--secrets-dir',type=Path);r.add_argument('--project',required=True);r.add_argument('--port',type=int,default=18091)
    v=sub.add_parser('verify',parents=[common]);v.add_argument('snapshot',type=Path)
    args=parser.parse_args()
    if args.action=='backup':
        args.compose=args.compose or ['docker-compose.yml','docker-compose.test.yml'];backup(args)
    elif args.action=='restore':restore(args)
    else:
        with tempfile.TemporaryDirectory() as folder:open_snapshot(args.snapshot,Path(folder),key_bytes(args.key));print('PASS: authenticated encryption, checksums and image inventories')
if __name__=='__main__':main()
