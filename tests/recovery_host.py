"""Actual container stop/start and failed REST recovery in the isolated project."""
import subprocess
import time
import uuid

compose=['docker','compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']


def run(*args):
    result=subprocess.run([*compose,*args],capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:
        raise AssertionError(result.stdout+result.stderr)
    return result.stdout.strip()


def step(service,name,key,*extra):
    result=run('exec','-T',service,'python','/tests/recovery_steps.py',name,key,*extra)
    print(name+': '+result,flush=True)
    return result.splitlines()[-1] if result else ''


try:
    type_id=run('exec','-T','rental','python','/tests/recovery_stock.py')
    key='recovery-'+uuid.uuid4().hex
    run('stop','equipment')
    step('rental','prepare',key,type_id)
    time.sleep(4)
    run('restart','rental')
    run('up','-d','--wait','rental')
    step('rental','pending',key)
    run('up','-d','--wait','equipment')
    payment_id=step('rental','booked',key)
    run('stop','rental')
    step('payment','ipn',payment_id)
    time.sleep(3)
    run('up','-d','--wait','rental')
    step('rental','confirmed',key)
    print('Recovered failed REST retry, Saga restart, paid event redelivery',flush=True)
    type_id=run('exec','-T','rental','python','/tests/recovery_stock.py')
    late='late-'+uuid.uuid4().hex
    step('rental','prepare',late,type_id)
    payment_id=step('rental','booked',late)
    step('equipment','expire',late+'-hold')
    run('stop','rental')
    step('payment','ipn',payment_id)
    step('payment','pre-refund',payment_id)
    run('up','-d','--wait','rental')
    step('rental','late-refund',late)
    print('4 passed: REST recovery, Saga restart, paid event recovery, expired hold refund',flush=True)
finally:
    run('up','-d','--wait','equipment','rental')
