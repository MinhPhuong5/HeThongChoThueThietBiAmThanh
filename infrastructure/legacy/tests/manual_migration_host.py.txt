"""A new project/DB for every migration rehearsal; never downgrade a used database."""
import json,subprocess,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
project='echo-manual-migration-'+uuid.uuid4().hex[:10]
base=['docker','compose','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']
sys.path.insert(0,str(ROOT/'infrastructure/scripts/backup'))
from snapshots import container_image
image=container_image('audio-rental-tests-payment-1')
override=ROOT/'.test-artifacts'/(project+'.yml');override.parent.mkdir(exist_ok=True)
override.write_text('services:\n  payment:\n    build: !reset null\n    image: '+image+'\n    pull_policy: never\n')
compose=[*base,'-p',project,'-f',str(override)]
try:
    subprocess.run([*compose,'up','-d','--wait','payment-db'],cwd=ROOT,check=True)
    result=subprocess.run([*compose,'run','--rm','--no-deps','--entrypoint','python','payment','/tests/manual_migration_service.py'],cwd=ROOT)
    raise SystemExit(result.returncode)
finally:
    subprocess.run([*compose,'stop'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
