"""Forward deploy the Revenue architecture after a verified backup. No reset or reseed."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
legacy=subprocess.check_output(['docker','ps','-aq','--filter','label=com.docker.compose.project=audio-rental','--filter','label=com.docker.compose.service=payment'],text=True).strip()
if legacy:raise SystemExit('Legacy Payment deployment detected. Use revenue_cutover.py with its verified source backup; refusing automatic conversion.')
subprocess.run([sys.executable,'infrastructure/scripts/backup/snapshots.py','backup','--project','audio-rental','--compose','docker-compose.yml'],cwd=ROOT,check=True)
subprocess.run(['docker','compose','up','-d','--build','--wait'],cwd=ROOT,check=True)
print('PASS: backed up and deployed Rental/Equipment/Revenue; no database reset/reseed.')
