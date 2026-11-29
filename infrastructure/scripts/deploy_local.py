"""Update the existing local checkout after a verified backup, without reseeding/resetting DBs."""
import argparse,hashlib,json,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
from backup.snapshots import ROOT,open_snapshot,key_bytes,private,tar_inventory
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
COMPOSE=['docker','compose','-p','audio-rental','--env-file','.env','-f','docker-compose.yml']
def run(command,**kwargs):
    result=subprocess.run(command,cwd=ROOT,stderr=subprocess.PIPE,**kwargs)
    if result.returncode:raise RuntimeError('Local deployment step failed: '+command[0]+'; no database reset or downgrade was attempted.')
    return result
def scalar(service,query):return run([*COMPOSE,'exec','-T',service+'-db','psql','-U',service,'-d',service+'_db','-At','-c',query],stdout=subprocess.PIPE).stdout
def fingerprints():
    equipment="SELECT jsonb_build_object('categories',(SELECT jsonb_agg(to_jsonb(t) ORDER BY id) FROM equipment_categories t),'products',(SELECT jsonb_agg(to_jsonb(t) ORDER BY id) FROM equipment_types t),'units',(SELECT jsonb_agg(to_jsonb(t) ORDER BY id) FROM equipment_units t))"
    users="SELECT jsonb_agg(jsonb_build_object('id',id,'name',name,'email',email,'role',role,'password_hash',password_hash,'created_at',created_at) ORDER BY id) FROM users"
    return {'catalogue_and_units':hashlib.sha256(scalar('equipment',equipment)).hexdigest(),'existing_accounts':hashlib.sha256(scalar('rental',users)).hexdigest()}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--snapshot',type=Path,required=True);args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='echo-local-update-') as temporary:
        folder=Path(temporary);private(folder)
        manifest=open_snapshot(args.snapshot,folder,key_bytes(ROOT/'.secrets/backup.key'))
        if manifest['project']!='audio-rental':raise ValueError('Refuse to deploy local using a test-project backup.')
        run([*COMPOSE,'build'],stdout=subprocess.DEVNULL)
        # Controlled local maintenance; snapshot was already verified before touching writer processes.
        run([*COMPOSE,'stop','--timeout','60','nginx','rental','equipment','payment'],stdout=subprocess.DEVNULL)
        before=fingerprints()
        config=json.loads(run([*COMPOSE,'config','--format','json'],stdout=subprocess.PIPE).stdout)
        target=Path(next(v['source'] for v in config['services']['equipment']['volumes'] if v['target']=='/data/products')).resolve();target.mkdir(parents=True,exist_ok=True)
        equipment=run([*COMPOSE,'ps','-aq','equipment'],stdout=subprocess.PIPE).stdout.decode().strip()
        current=folder/'current-products.tar'
        with current.open('wb') as out:copied=subprocess.run(['docker','cp',equipment+':/data/products/.','-'],cwd=ROOT,stdout=out,stderr=subprocess.PIPE)
        if copied.returncode:
            frontend=run([*COMPOSE,'ps','-aq','frontend'],stdout=subprocess.PIPE).stdout.decode().strip()
            with current.open('wb') as out:run(['docker','cp',frontend+':/usr/share/nginx/html/demo/products/.','-'],stdout=out)
        tar_inventory(current)
        with tarfile.open(current) as archive:
            for entry in archive:
                if not entry.isfile():continue
                name=entry.name.removeprefix('./');path=(target/name).resolve()
                if not path.is_relative_to(target):raise ValueError('Unsafe product image path.')
                path.parent.mkdir(parents=True,exist_ok=True)
                try:
                    with path.open('xb') as out:out.write(archive.extractfile(entry).read())
                except FileExistsError:pass  # Preserve existing edited files; never overwrite them.
        for service in ('rental','equipment','payment'):
            run([*COMPOSE,'run','--rm','--no-deps',service,'python','-m','common.migrate'],stdout=subprocess.DEVNULL)
        after=fingerprints()
        if before!=after:raise ValueError('Catalogue/unit/account fields changed during migration; maintenance kept active for inspection.')
        run([*COMPOSE,'up','-d','--no-build','--wait'],stdout=subprocess.DEVNULL)
        run([*COMPOSE,'exec','-T','nginx','nginx','-t'],stdout=subprocess.DEVNULL)
        run([*COMPOSE,'exec','-T','nginx','nginx','-s','reload'],stdout=subprocess.DEVNULL)
        images={}
        for service in ('rental','equipment','payment','frontend'):
            container=run([*COMPOSE,'ps','-q',service],stdout=subprocess.PIPE).stdout.decode().strip()
            images[service]=run(['docker','inspect',container,'--format','{{.Image}}'],stdout=subprocess.PIPE).stdout.decode().strip()
        release={'project':'audio-rental','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'worktree_changes':bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()),'images':images,'preserved_fingerprints':after,'deployed_at_epoch':int(time.time())}
        record=ROOT/'storage/releases';record.mkdir(parents=True,exist_ok=True);(record/'local-current.json').write_text(json.dumps(release,indent=2),encoding='utf-8')
        print('PASS: local services healthy; catalogue, prices, units and account fields unchanged through migrations; existing images preserved; no reseed/reset/downgrade.')
if __name__=='__main__':main()
