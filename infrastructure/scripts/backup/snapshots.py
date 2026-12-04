"""Quiesced, encrypted multi-database + file snapshots. No live restore mode."""
import argparse,contextlib,hashlib,io,json,os,re,secrets,shutil,subprocess,sys,tarfile,tempfile,time
from datetime import datetime,timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes

ROOT=Path(__file__).resolve().parents[3]
MAGIC=b'ECHORENT-BACKUP-1\n'
DBS=('rental','equipment','revenue')
STORAGES=(('products','equipment'),('evidence','rental'),('legacy-refund-evidence','revenue'))

def run(command,**kwargs):
    result=subprocess.run(command,cwd=ROOT,stderr=subprocess.PIPE,timeout=int(os.environ.get('BACKUP_COMMAND_TIMEOUT','300')),**kwargs)
    if result.returncode:raise RuntimeError('Command failed: '+command[0]+' (details withheld to protect configuration)')
    return result

def compose(project,files,env_file='.env'):
    command=['docker','compose','-p',project,'--env-file',env_file]
    if 'docker-compose.test.yml' in files:command+=['--env-file','.secrets/test-gateway.env']
    for filename in files:command+=['-f',str(filename)]
    return command


def container_image(container):
    """Resolve a runnable immutable image ID, including Docker's containerd store.

    Container .Image can be a config digest unavailable for `docker run` after a
    daemon restart. Match the running platform manifest before trusting a tag.
    """
    info=json.loads(run(['docker','inspect',container],stdout=subprocess.PIPE).stdout)[0]
    try:
        direct=run(['docker','image','inspect',info['Image'],'--format','{{.Id}}'],stdout=subprocess.PIPE).stdout.decode().strip()
        if direct==info['Image']:return direct  # Classic store: exact digest is already runnable.
    except RuntimeError:pass
    descriptor=info.get('ImageManifestDescriptor') or {}
    expected=descriptor.get('digest');platform=descriptor.get('platform') or {}
    target='/'.join(filter(None,[platform.get('os','linux'),platform.get('architecture','amd64'),platform.get('variant')]))
    candidates=[info['Image'],info['Config']['Image']]
    def resolve(reference):
        try:
            if expected:
                actual=run(['docker','image','inspect','--platform',target,reference,'--format','{{.Id}}'],stdout=subprocess.PIPE).stdout.decode().strip()
                if actual!=expected:return None
            result=run(['docker','image','inspect',reference,'--format','{{.Id}}'],stdout=subprocess.PIPE).stdout.decode().strip()
            if not expected and result!=info['Image']:return None
            return result
        except RuntimeError:return None
    for reference in candidates:
        result=resolve(reference)
        if result:return result
    # A mutable tag may have moved since this container started. Find the exact
    # platform manifest among retained images; never substitute a newer build.
    if expected:
        for reference in run(['docker','image','ls','-a','-q','--no-trunc'],stdout=subprocess.PIPE).stdout.decode().splitlines():
            result=resolve(reference)
            if result:return result
    raise ValueError('The exact running image is not available for recovery; retain/load it before backing up.')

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

def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()

def sql(command,service,statement):
    return run([*command,'exec','-T',service+'-db','psql','-U',service,'-d',service+'_db','-At','-c',statement],stdout=subprocess.PIPE).stdout.decode().strip()

def counts(command,service):
    rows=sql(command,service,"SELECT schemaname||'.'||tablename FROM pg_tables WHERE schemaname IN ('public','legacy_payment') ORDER BY schemaname,tablename").splitlines()
    parts=[]
    for qualified in rows:
        schema,table=qualified.split('.',1);label=table if schema=='public' else qualified
        identifier='"'+schema.replace('"','""')+'"."'+table.replace('"','""')+'"'
        parts.append("SELECT '"+label.replace("'","''")+"' AS name,count(*) AS rows FROM "+identifier)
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
    # AES-GCM wire format stays compatible, while archives no longer occupy RAM in full.
    nonce=secrets.token_bytes(12);encryptor=Cipher(algorithms.AES(key),modes.GCM(nonce)).encryptor();encryptor.authenticate_additional_data(MAGIC)
    with tempfile.TemporaryFile() as buffer:
        with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
            for path in sorted(folder.iterdir()):archive.add(path,arcname=path.name)
        buffer.seek(0)
        with destination.open('xb') as out:
            private(destination);out.write(MAGIC+nonce)
            for chunk in iter(lambda:buffer.read(1024*1024),b''):out.write(encryptor.update(chunk))
            out.write(encryptor.finalize());out.write(encryptor.tag)


def open_snapshot(source,folder,key):
    with source.open('rb') as stream,tempfile.TemporaryFile() as plain:
        header=stream.read(len(MAGIC))
        if header!=MAGIC:raise ValueError('Unsupported snapshot format.')
        nonce=stream.read(12);stream.seek(0,2);size=stream.tell()
        if size<len(MAGIC)+12+16:raise ValueError('Incomplete encrypted snapshot.')
        stream.seek(-16,2);tag=stream.read(16);stream.seek(len(MAGIC)+12)
        decryptor=Cipher(algorithms.AES(key),modes.GCM(nonce,tag)).decryptor();decryptor.authenticate_additional_data(MAGIC)
        remaining=size-len(MAGIC)-12-16
        while remaining:
            chunk=stream.read(min(1024*1024,remaining))
            if not chunk:raise ValueError('Incomplete encrypted snapshot.')
            remaining-=len(chunk);plain.write(decryptor.update(chunk))
        plain.write(decryptor.finalize());plain.seek(0)
        base={'manifest.json','rental.dump','equipment.dump','payment.dump','products.tar','evidence.tar'}
        with tarfile.open(fileobj=plain,mode='r:gz') as archive:
            members=archive.getmembers();names={entry.name for entry in members}
            newbase=(base-{'payment.dump'})|{'revenue.dump'}
            if len(members)!=len(names) or names not in (base,base|{'refund-evidence.tar'},newbase,newbase|{'legacy-refund-evidence.tar'}):raise ValueError('Unexpected snapshot contents.')
            for entry in members:
                if not entry.isfile() or entry.name not in names:raise ValueError('Unsafe snapshot entry.')
                with (folder/entry.name).open('xb') as out:shutil.copyfileobj(archive.extractfile(entry),out)
    manifest=json.loads((folder/'manifest.json').read_text())
    if set(manifest['checksums'])!=names-{'manifest.json'}:raise ValueError('Incomplete checksum manifest.')
    for filename,digest in manifest['checksums'].items():
        if filename not in names or sha(folder/filename)!=digest:raise ValueError('Snapshot checksum mismatch.')
    expected={'products','evidence'}|({k for k in ('refund-evidence','legacy-refund-evidence') if k+'.tar' in names})
    if set(manifest['files'])!=expected:raise ValueError('Storage inventory mismatch.')
    if 'refund-evidence' not in expected and manifest.get('databases',{}).get('payment',{}).get('counts',{}).get('refund_evidence',0):raise ValueError('Refund evidence is missing from the archive.')
    for storage in expected:
        if tar_inventory(folder/(storage+'.tar'))!=manifest['files'][storage]:raise ValueError('Image inventory mismatch.')
    validate_refund_inventory(manifest)
    return manifest


def validate_refund_inventory(manifest):
    if manifest.get('format',1)<3:return  # Older authenticated archives remain readable.
    references=manifest.get('refund_evidence_inventory',[])
    count=manifest.get('databases',{}).get('payment',manifest.get('databases',{}).get('revenue',{})).get('counts',{}).get('refund_evidence',0)
    if 'revenue' in manifest.get('databases',{}):
        count=manifest['databases']['revenue']['counts'].get('legacy_payment.refund_evidence',0)
    inventory=manifest['files'].get('refund-evidence',manifest['files'].get('legacy-refund-evidence',{}))
    if len(references)!=count or len({r['filename'] for r in references})!=count:raise ValueError('Refund evidence metadata inventory mismatch.')
    if any(inventory.get(r['filename'])!=r['file_hash'] for r in references):raise ValueError('Refund evidence metadata/file hash mismatch.')


def copy_offsite(source,target,test_mode=False,external_confirmed=False):
    target=target.resolve();target.mkdir(parents=True,exist_ok=True)
    same_device=source.stat().st_dev==target.stat().st_dev
    if not test_mode and (same_device or not external_confirmed):raise ValueError('Real offsite requires a verified external target on a different device/share; use --offsite-test for a local copy rehearsal.')
    final=target/source.name
    if final.exists():
        if sha(final)!=sha(source):raise ValueError('Offsite target already contains a different archive.')
    else:
        with tempfile.NamedTemporaryFile(prefix=source.name+'.',suffix='.partial',dir=target,delete=False) as out:
            staged=Path(out.name);private(staged)
            with source.open('rb') as src:shutil.copyfileobj(src,out,1024*1024)
        if sha(staged)!=sha(source):raise ValueError('Offsite copy checksum failed; local archive retained.')
        staged.rename(final)
    return {'offsite_configured':True,'offsite_copy_verified':True,'offsite_verified':not test_mode,'offsite_mode':'simulation' if test_mode else 'operator-confirmed-external','offsite_at':datetime.now(timezone.utc).isoformat()}


def preflight(command,output):
    # Conservative disk estimate, checked before ingress/writers are stopped.
    estimate=sum(int(sql(command,service,"SELECT pg_database_size(current_database())")) for service in DBS)
    for storage,service in STORAGES:
        result=subprocess.run([*command,'exec','-T',service,'du','-sb','/data/'+storage],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=300)
        if result.returncode:
            container=run([*command,'ps','-aq',service],stdout=subprocess.PIPE).stdout.decode().strip()
            if container:
                image=container_image(container)
                result=subprocess.run(['docker','run','--rm','--network','none','--volumes-from',container+':ro','--entrypoint','du',image,'-sb','/data/'+storage],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=300)
        if result.returncode==0:estimate+=int(result.stdout.split()[0])
        elif storage=='refund-evidence' and sql(command,'payment','SELECT version_num FROM alembic_version')=='0001':pass
        elif storage=='products':
            frontend=run([*command,'ps','-aq','frontend'],stdout=subprocess.PIPE).stdout.decode().strip()
            image=container_image(frontend)
            legacy=run(['docker','run','--rm','--network','none','--volumes-from',frontend+':ro','--entrypoint','du',image,'-sb','/usr/share/nginx/html/demo/products'],stdout=subprocess.PIPE).stdout
            estimate+=int(legacy.split()[0])
        else:raise ValueError('Cannot estimate storage before freezing services: '+storage)
    required=estimate*3+256*1024*1024
    for location in (output,Path(tempfile.gettempdir())):
        if shutil.disk_usage(location).free<required:raise ValueError('Insufficient free disk space for consistent encrypted backup; services were not stopped.')
    return required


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
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*',args.project):raise ValueError('Invalid project name')
    if args.daily<1 or args.weekly<0:raise ValueError('Keep at least one daily backup; weekly retention cannot be negative.')
    with backup_lock(args.project):return _backup(args)

def _backup(args):
    command=compose(args.project,args.compose,getattr(args,'env_file','.env'));key=key_bytes(args.key,create=True)
    args.output.mkdir(parents=True,exist_ok=True);private(args.output)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f');destination=args.output/f'echo-{stamp}-{args.project}.erbackup'
    try:preflight(command,args.output)
    except Exception:
        status({'project':args.project,'verified':False,'at':datetime.now(timezone.utc).isoformat(),'error':'PREFLIGHT_FAILED'});raise
    running=run([*command,'ps','--services','--status','running'],stdout=subprocess.PIPE).stdout.decode().splitlines()
    writers=[s for s in ('nginx','rental','equipment','revenue') if s in running]
    writer_ids=[run([*command,'ps','-q',s],stdout=subprocess.PIPE).stdout.decode().strip() for s in writers]
    started=time.monotonic();verified=False;resumed=False
    marker=ROOT/'storage/operations'/('backup-active-'+args.project+'.json')
    marker.parent.mkdir(parents=True,exist_ok=True)
    marker.write_text(json.dumps({'job_id':os.environ.get('BACKUP_JOB_ID','manual'),'writer_ids':writer_ids}));private(marker)
    try:
        # Stop ingress AND all writers/workers before taking any database/file snapshot.
        if writers:run([*command,'stop','--timeout','60',*writers],stdout=subprocess.DEVNULL)
        with tempfile.TemporaryDirectory(prefix='echo-snapshot-') as temporary:
            folder=Path(temporary);private(folder)
            manifest={'format':4,'created_at':datetime.now(timezone.utc).isoformat(),'project':args.project,'consistency':'all ingress, business writers and workers stopped','databases':{},'files':{},'checksums':{},'images':{}}
            for service in DBS:
                with (folder/(service+'.dump')).open('wb') as out:run([*command,'exec','-T',service+'-db','pg_dump','-U',service,'-d',service+'_db','-Fc'],stdout=out)
                manifest['databases'][service]={'counts':counts(command,service),'schema':sql(command,service,'SELECT version_num FROM alembic_version')}
                # Validate the custom-format archive before declaring success.
                with (folder/(service+'.dump')).open('rb') as src:run([*command,'exec','-T',service+'-db','pg_restore','--list'],stdin=src,stdout=subprocess.DEVNULL)
            for storage,service in STORAGES:
                container=run([*command,'ps','-aq',service],stdout=subprocess.PIPE).stdout.decode().strip()
                if not container:raise ValueError('Missing source container: '+service)
                source_path='/data/'+storage
                with (folder/(storage+'.tar')).open('wb') as out:
                    copied=subprocess.run(['docker','cp',container+':'+source_path+'/.','-'],cwd=ROOT,stdout=out,stderr=subprocess.PIPE,timeout=300)
                if copied.returncode and storage=='products':
                    # Legacy installs served assets inside the frontend image before persistent storage existed.
                    frontend=run([*command,'ps','-aq','frontend'],stdout=subprocess.PIPE).stdout.decode().strip()
                    with (folder/'products.tar').open('wb') as out:run(['docker','cp',frontend+':/usr/share/nginx/html/demo/products/.','-'],stdout=out)
                    manifest['legacy_product_images']=True
                elif copied.returncode and storage=='refund-evidence' and manifest['databases']['payment']['schema']=='0001':
                    with tarfile.open(folder/(storage+'.tar'),'w'):pass
                    manifest['legacy_no_refund_evidence']=True
                elif copied.returncode:raise ValueError('Cannot snapshot '+storage)
                manifest['files'][storage]=tar_inventory(folder/(storage+'.tar'))
            manifest['refund_evidence_inventory']=json.loads(sql(command,'revenue',"SELECT coalesce(json_agg(json_build_object('filename',filename,'file_hash',file_hash)),'[]'::json) FROM legacy_payment.refund_evidence")) if 'legacy_payment.refund_evidence' in manifest['databases']['revenue']['counts'] else []
            validate_refund_inventory(manifest)
            for service in ('rental','equipment','revenue','frontend'):
                container=run([*command,'ps','-aq',service],stdout=subprocess.PIPE).stdout.decode().strip()
                manifest['images'][service]=container_image(container)
                # Keep the index addressable when a subsequent local build moves
                # its mutable tag. These pins contain code images, never volumes.
                pin='echo-rent-snapshot-'+service+':'+args.project+'-'+stamp.lower()
                run(['docker','image','tag',manifest['images'][service],pin],stdout=subprocess.DEVNULL)
                manifest.setdefault('image_tags',{})[service]=pin
            manifest['checksums']={p.name:sha(p) for p in folder.iterdir()}
            (folder/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
            # The coherent DB/file capture is complete; encryption and offsite copy
            # can run after ingress/writers resume, shortening maintenance.
            if writer_ids:run(['docker','start',*writer_ids],stdout=subprocess.DEVNULL)
            resumed=True;marker.unlink(missing_ok=True)
            pending=destination.with_suffix('.partial')
            seal(folder,pending,key)
            with tempfile.TemporaryDirectory(prefix='echo-verify-') as verify:open_snapshot(pending,Path(verify),key)
            pending.rename(destination)
            verified=True
    finally:
        if writer_ids and not resumed:run(['docker','start',*writer_ids],stdout=subprocess.DEVNULL)
        marker.unlink(missing_ok=True)
        status({'project':args.project,'verified':verified,'at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.monotonic()-started,2)})
    state={'project':args.project,'verified':verified,'at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.monotonic()-started,2),'offsite_configured':bool(args.offsite),'offsite_verified':False}
    if args.offsite:
        try:state.update(copy_offsite(destination,args.offsite,getattr(args,'offsite_test',False),getattr(args,'offsite_external_confirmed',False)))
        except Exception:
            state['offsite_error']='COPY_FAILED';status(state);raise
    status(state)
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
        services={s:{'image':image,'pull_policy':'never'} for s,image in manifest['images'].items()}
        services['nginx']={'ports':['127.0.0.1:'+str(args.port)+':80'],'networks':['backend','restore-edge']}
        override.write_text(json.dumps({'services':services,'networks':{'backend':{'internal':True,'ipam':{'config':[{'subnet':'10.230.'+str(int(hashlib.sha256(args.project.encode()).hexdigest()[:4],16)%250+1)+'.0/24'}]}},'restore-edge':{'ipam':{'config':[{'subnet':'10.231.'+str(int(hashlib.sha256(args.project.encode()).hexdigest()[4:8],16)%250+1)+'.0/24'}]}}}}),encoding='utf-8');private(override)
        # A clean base override avoids port merging and reuses only verified source images.
        legacy='payment' in manifest.get('databases',{})
        dbs=('rental','equipment','payment') if legacy else DBS
        storages=(('products','equipment'),('evidence','rental'),('refund-evidence','payment')) if legacy else STORAGES
        source_compose='infrastructure/legacy/docker-compose.payment.yml' if legacy else 'docker-compose.yml'
        base=json.loads(run([*compose(args.project,[source_compose],args.env_file),'config','--format','json'],stdout=subprocess.PIPE).stdout)
        if legacy:
            for service in ('rental','payment'):services[service]['environment']={'VNPAY_TMN_CODE':'TESTONLY','GATEWAY_NETWORK_ENABLED':'false','VNPAY_HASH_SECRET':secrets.token_hex(32)}
        base['services']['nginx']['ports']=[]
        base.setdefault('volumes',{})['products']={'name':args.project+'_products'}
        if args.secrets_dir:
            for service in dbs:
                for mount in base['services'][service].get('volumes',[]):
                    if mount['target'] in ('/keys/public.pem','/keys/private.pem'):mount['source']=str(args.secrets_dir.resolve()/Path(mount['target']).name)
        for service,target in [('equipment','/data/products'),('frontend','/usr/share/nginx/html/demo/products')]:
            mounts=base['services'][service].get('volumes',[])
            base['services'][service]['volumes']=[m for m in mounts if m['target']!=target]+[{'type':'volume','source':'products','target':target,'read_only':service=='frontend'}]
        for service in (*dbs,'frontend'):base['services'][service].pop('build',None)
        for mount in base['services'].get('revenue',{}).get('volumes',[]):
            if mount['target']=='/data/legacy-refund-evidence':mount['read_only']=False
        basefile=ROOT/'.test-artifacts'/f'{args.project}-base.json';basefile.write_text(json.dumps(base),encoding='utf-8');private(basefile)
        command=['docker','compose','-p',args.project,'-f',str(basefile),'-f',str(override)]
        run([*command,'up','-d','--no-build','--wait',*[s+'-db' for s in dbs]],stdout=subprocess.DEVNULL)
        for service in dbs:
            with (folder/(service+'.dump')).open('rb') as source:run([*command,'exec','-T',service+'-db','pg_restore','-U',service,'-d',service+'_db','--no-owner','--exit-on-error'],stdin=source,stdout=subprocess.DEVNULL)
            if counts(command,service)!=manifest['databases'][service]['counts']:raise ValueError(service+' restored row counts differ.')
            if sql(command,service,'SELECT version_num FROM alembic_version')!=manifest['databases'][service]['schema']:raise ValueError('Restored schema revision differs.')
        for storage,service in storages:
            if storage not in manifest['files']:continue
            with (folder/(storage+'.tar')).open('rb') as source:run([*command,'run','--rm','--no-deps','--entrypoint','sh',service,'-c','mkdir -p /data/'+storage+' && tar -C /data/'+storage+' -xf -'],stdin=source,stdout=subprocess.DEVNULL)
            check=folder/(storage+'-restored.tar')
            with check.open('wb') as out:run([*command,'run','--rm','--no-deps','--entrypoint','tar',service,'-C','/data/'+storage,'-cf','-','.'],stdout=out)
            if tar_inventory(check)!=manifest['files'][storage]:raise ValueError('Restored '+storage+' files differ.')
        for mount in base['services'].get('revenue',{}).get('volumes',[]):
            if mount['target']=='/data/legacy-refund-evidence':mount['read_only']=True
        basefile.write_text(json.dumps(base),encoding='utf-8')
        if not legacy:run([*command,'up','-d','--no-build','--wait'],stdout=subprocess.DEVNULL)
        else:print('Legacy snapshot restored for isolated DB inspection only; obsolete business workers are not started.')
        print(json.dumps({'restored':True,'project':args.project,'verified_all_row_counts':True,'verified_all_file_hashes':True,'network':'business/data internal; localhost gateway edge; external business gateway calls disabled','rto_seconds':round(time.monotonic()-started,2),'port':args.port,'compose_files':[str(basefile),str(override)]},indent=2))

def main():
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='action',required=True)
    common=argparse.ArgumentParser(add_help=False);common.add_argument('--key',type=Path,default=ROOT/'.secrets/backup.key')
    b=sub.add_parser('backup',parents=[common]);b.add_argument('--project',default='audio-rental');b.add_argument('--env-file',default='.env');b.add_argument('--compose',action='append',default=None);b.add_argument('--output',type=Path,default=ROOT/'backups');b.add_argument('--offsite',type=Path,default=os.environ.get('BACKUP_OFFSITE_DIR'));b.add_argument('--daily',type=int,default=7);b.add_argument('--weekly',type=int,default=4);b.add_argument('--offsite-test',action='store_true');b.add_argument('--offsite-external-confirmed',action='store_true')
    r=sub.add_parser('restore',parents=[common]);r.add_argument('snapshot',type=Path);r.add_argument('--env-file',default='.env');r.add_argument('--secrets-dir',type=Path);r.add_argument('--project',required=True);r.add_argument('--port',type=int,default=18091)
    v=sub.add_parser('verify',parents=[common]);v.add_argument('snapshot',type=Path)
    args=parser.parse_args()
    if args.action=='backup':
        args.compose=args.compose or ['docker-compose.yml'];backup(args)
    elif args.action=='restore':restore(args)
    else:
        with tempfile.TemporaryDirectory() as folder:open_snapshot(args.snapshot,Path(folder),key_bytes(args.key));print('PASS: authenticated encryption, checksums and image inventories')
if __name__=='__main__':main()
