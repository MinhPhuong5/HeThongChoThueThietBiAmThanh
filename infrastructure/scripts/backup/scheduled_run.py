"""Bounded scheduled backup. A watchdog restores only containers stopped by its own job."""
import argparse,json,os,re,signal,subprocess,sys,uuid
from datetime import datetime,timezone
from pathlib import Path
from snapshots import ROOT,run,backup_lock,status

def recover(project,job_id):
    marker=ROOT/'storage/operations'/('backup-active-'+project+'.json')
    if not marker.exists():return False
    state=json.loads(marker.read_text())
    if state.get('job_id')!=job_id:return False
    if state['writer_ids']:run(['docker','start',*state['writer_ids']],stdout=subprocess.DEVNULL)
    marker.unlink();return True

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project',default='audio-rental');parser.add_argument('--timeout',type=int,default=1200)
    args,extra=parser.parse_known_args()
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*',args.project):raise ValueError('Invalid project name')
    if not 60<=args.timeout<=7200:raise ValueError('Backup timeout must be 60..7200 seconds')
    job=uuid.uuid4().hex
    # Independent scheduler lock; snapshots.py also excludes manual/scheduled overlap.
    with backup_lock(args.project+'-scheduler'):
        command=[sys.executable,str(Path(__file__).with_name('snapshots.py')),'backup','--project',args.project,*extra]
        with subprocess.Popen(command,cwd=ROOT,env={**os.environ,'BACKUP_JOB_ID':job},start_new_session=os.name!='nt') as child:
            try:
                code=child.wait(timeout=args.timeout)
                if code:recover(args.project,job)
                return code
            except subprocess.TimeoutExpired:
                if os.name=='nt':subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
                else:os.killpg(child.pid,signal.SIGKILL)
                child.wait();recover(args.project,job)
                status({'project':args.project,'verified':False,'at':datetime.now(timezone.utc).isoformat(),'error':'SCHEDULE_TIMEOUT'})
                print('FAIL: backup timed out; own stopped writers restarted; prior verified backups retained.',flush=True)
                return 1
if __name__=='__main__':raise SystemExit(main())
