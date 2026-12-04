"""Versioned release/rollback with backup, serialized migration and schema checks."""
import argparse,contextlib,json,os,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent/'backup'))
from snapshots import backup,sql

@contextlib.contextmanager
def deployment_lock(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as stream:
        if os.name=='nt':
            import msvcrt
            stream.seek(0);stream.write(b'0');stream.flush();stream.seek(0)
            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            if os.name=='nt':stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)

def check(command):
    result=subprocess.run(command,cwd=ROOT,stderr=subprocess.PIPE,stdout=subprocess.DEVNULL)
    if result.returncode:raise RuntimeError('Release step failed; details withheld because Compose may include secrets. Inspect service logs by request ID.')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['deploy','rollback']);parser.add_argument('--version',required=True);parser.add_argument('--project',default='echo-rent-production');parser.add_argument('--env-file',default='.env.production');parser.add_argument('--compat-file',type=Path,default=ROOT/'infrastructure/releases/compatibility.json');parser.add_argument('--compose',action='append',default=[]);args=parser.parse_args()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]+',args.project):raise ValueError('Invalid Compose project name.')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{1,80}',args.version) or args.version=='latest':raise ValueError('Use an immutable release version.')
    matrix=json.loads(args.compat_file.read_text())
    if args.version not in matrix:raise ValueError('Version has no reviewed schema compatibility contract; refusing deployment/rollback.')
    if (set(matrix[args.version])-{'notes'})!={'rental','equipment','revenue'}:raise ValueError('Legacy payment release cannot run against the Revenue architecture; use its isolated restore instead.')
    environment=dict(line.split('=',1) for line in (ROOT/args.env_file).read_text().splitlines() if '=' in line and not line.startswith('#'))
    for name in ('RENTAL_DB_PASSWORD','EQUIPMENT_DB_PASSWORD','REVENUE_DB_PASSWORD','INTERNAL_TOKEN'):
        value=environment.get(name,'')
        if len(value)<32 or value=='CHANGE_ME':raise ValueError('Production secrets must be configured independently before release: '+name)
    os.environ['APP_VERSION']=args.version
    files=['docker-compose.yml','docker-compose.production.yml',*args.compose]
    command=['docker','compose','-p',args.project,'--env-file',args.env_file]
    for filename in files:command+=['-f',filename]
    state=ROOT/'storage/releases';state.mkdir(parents=True,exist_ok=True)
    with deployment_lock(state/(args.project+'.lock')):
        check([*command,'config','--quiet'])
        if args.action=='deploy':
            if (state/(args.version+'.json')).exists():raise ValueError('Release version already exists; choose a new immutable version.')
            check([*command,'build'])
            # Detect immutable tag reuse. Existing release records must keep the same image IDs.
            images={s:subprocess.check_output(['docker','image','inspect',f'echo-rent-{s}:{args.version}','--format','{{.Id}}'],text=True).strip() for s in ('rental','equipment','revenue','frontend')}
            record_path=state/(args.version+'.json')
            if record_path.exists() and json.loads(record_path.read_text())['images']!=images:raise ValueError('Version tag was reused for different images; choose a new version.')
        else:
            record_path=state/(args.version+'.json')
            if not record_path.exists():raise ValueError('No verified release record for rollback target.')
            images=json.loads(record_path.read_text())['images']
            for service,image in images.items():
                actual=subprocess.check_output(['docker','image','inspect',f'echo-rent-{service}:{args.version}','--format','{{.Id}}'],text=True).strip()
                if actual!=image:raise ValueError('Rollback image does not match verified release record.')
        running=subprocess.check_output([*command,'ps','--services','--status','running'],text=True).splitlines()
        if args.action=='rollback':
            revisions={s:sql(command,s,'SELECT version_num FROM alembic_version') for s in ('rental','equipment','revenue')}
            if any(revision not in matrix[args.version][s] for s,revision in revisions.items()):
                raise ValueError('Schema is incompatible; rollback refused before stopping writers. No database downgrade was attempted. Legacy Payment code cannot run against Revenue schemas.')
        if all(s+'-db' in running for s in ('rental','equipment','revenue')):
            backup(argparse.Namespace(project=args.project,compose=files,env_file=args.env_file,key=ROOT/'.secrets/backup.key',output=ROOT/'backups',offsite=None,daily=7,weekly=4))
        elif args.action=='rollback':raise ValueError('Rollback requires existing databases; no destructive restore will run.')
        check([*command,'stop','--timeout','60','nginx','rental','equipment','revenue'])
        check([*command,'up','-d','--wait','rental-db','equipment-db','revenue-db'])
        if args.action=='deploy':
            for service in ('rental','equipment','revenue'):check([*command,'run','--rm','--no-deps',service,'python','-m','common.migrate'])
        revisions={s:sql(command,s,'SELECT version_num FROM alembic_version') for s in ('rental','equipment','revenue')}
        for service,revision in revisions.items():
            if revision not in matrix[args.version][service]:raise ValueError('Schema is incompatible; maintenance remains active. No database downgrade was attempted.')
        check([*command,'up','-d','--no-build','--wait'])
        record={'version':args.version,'images':images,'schemas':revisions,'verified_at':datetime.now(timezone.utc).isoformat(),'project':args.project}
        record_path.write_text(json.dumps(record,indent=2),encoding='utf-8');(state/(args.project+'-current.json')).write_text(json.dumps(record,indent=2),encoding='utf-8')
        print(f'PASS: {args.action} {args.version}; compatible schemas and healthy services; no DB downgrade.')
if __name__=='__main__':main()
