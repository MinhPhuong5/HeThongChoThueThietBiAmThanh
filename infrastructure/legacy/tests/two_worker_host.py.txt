import subprocess,sys,uuid,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
compose=['docker','compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']
marker=uuid.uuid4().hex;processes=[]
try:
    for service in ('rental','equipment'):
        processes.append((service,subprocess.Popen([*compose,'exec','-T',service,'python','/tests/extra_worker.py','600',marker],cwd=root,stdout=subprocess.DEVNULL)))
    for service,process in processes:
        for _ in range(30):
            if process.poll() is not None:raise RuntimeError('Additional business worker exited before the tests')
            ready=subprocess.run([*compose,'exec','-T',service,'python','-c',"from pathlib import Path;raise SystemExit(not Path('/tmp/echo-test-worker-ready-"+marker+"').exists())"],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if ready.returncode==0:break
            time.sleep(.2)
        else:raise RuntimeError('Additional business worker did not become ready')
    result=subprocess.run([*compose,'exec','-T','rental','python','-m','pytest','/tests/integration/test_equipment.py','/tests/integration/test_business_replay.py','-q','--tb=short','-p','no:cacheprovider'],cwd=root)
    if result.returncode:raise SystemExit(result.returncode)
    print('PASS: two concurrent Rental/Equipment business workers; REST allocation races and intent replay retain unique records/debts. Financial workers unchanged.',flush=True)
finally:
    for service,process in processes:
        subprocess.run([*compose,'exec','-T',service,'python','-c',"from pathlib import Path;Path('/tmp/echo-test-worker-stop-"+marker+"').touch()"],cwd=root,check=True)
        if process.wait(timeout=40)!=0:raise RuntimeError('Additional business worker failed')
