"""Run real manual-refund APIs with isolated accounts and test-only signed provider fixtures."""
import json,subprocess,sys,time
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
COMPOSE=['docker','compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']
def run(*args):return subprocess.check_output([*COMPOSE,*args],cwd=ROOT,text=True,encoding='utf-8')
started=time.monotonic();actors={}
for number in (1,2):
    prepared=json.loads(run('exec','-T','rental','python','/tests/browser_fixture.py','prepare'))
    for role in ('admin','customer'):
        data=prepared[role]
        with httpx.Client(base_url='http://127.0.0.1:18090',timeout=20) as client:
            response=client.post('/api/auth/login',json={k:data[k] for k in ('email','password')});response.raise_for_status()
        result=response.json();actors[role+str(number)]={'id':result['user']['id'],'headers':{'Authorization':'Bearer '+result['access_token']}}
one_shot='--one-shot' in sys.argv[1:]
execution=['run','--rm','--no-deps','-T'] if one_shot else ['exec','-T']
pytest_args=[arg for arg in sys.argv[1:] if arg!='--one-shot']
command=[*COMPOSE,*execution,'-e','REFUND_TEST_ACTORS='+json.dumps(actors),'payment','python','-m','pytest','/tests/payment/test_manual_refunds.py','-v','--tb=short','-p','no:cacheprovider',*pytest_args]
print('Manual-refund HTTP/API/DB security, concurrency and QR tests; isolated TESTONLY; no bank transfer or external gateway calls.',flush=True)
result=subprocess.run(command,cwd=ROOT)
print(f'Actual exit={result.returncode}; elapsed={time.monotonic()-started:.2f}s; counts printed by pytest; private test accounts; no production data modified.',flush=True)
raise SystemExit(result.returncode)
