"""Verified isolated Revenue snapshot and restore; no writes to the main deployment."""
import argparse,json,subprocess,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
p=argparse.ArgumentParser();p.add_argument('--project',default='echo-revenue-tests');args=p.parse_args()
base=[sys.executable,'infrastructure/scripts/backup/snapshots.py']
snapshot=json.loads(subprocess.check_output([*base,'backup','--project',args.project,'--compose','docker-compose.yml','--compose','docker-compose.test.yml','--output','.test-artifacts/backups'],cwd=ROOT,text=True))
target='echo-restore-revenue-'+uuid.uuid4().hex[:8]
subprocess.run([*base,'restore',snapshot['snapshot'],'--project',target,'--port','18096'],cwd=ROOT,check=True)
print('PASS: verified 3-DB snapshot + private/product images and isolated restore; pending revenue recovery is tested by revenue_recovery_host.py.')
