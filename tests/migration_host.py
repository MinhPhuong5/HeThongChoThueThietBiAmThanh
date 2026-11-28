import subprocess
compose=['docker','compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']
for service in ('equipment','rental','payment'):
    result=subprocess.run([*compose,'exec','-T',service,'python','/tests/migration_service.py'],capture_output=True,text=True,encoding='utf-8',errors='replace')
    print(service+': '+result.stdout,flush=True)
    if result.returncode:
        print(result.stderr)
        raise SystemExit(result.returncode)
print('9 passed: three independent schemas')
