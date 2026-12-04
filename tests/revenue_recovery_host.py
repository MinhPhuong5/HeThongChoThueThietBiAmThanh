"""Real Revenue outage + Rental restart recovery, only in the isolated test project."""
import subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=['docker','compose','-p','echo-revenue-tests','-f','docker-compose.yml','-f','docker-compose.test.yml']
def run(args,**kw):return subprocess.run([*C,*args],cwd=ROOT,check=True,**kw)
try:
 run(['stop','revenue'])
 run(['exec','-T','rental','python','-m','pytest','/tests/integration/test_offline_revenue.py','-q','-p','no:cacheprovider','-k','revenue_down'])
 run(['restart','rental'])
finally:run(['up','-d','--no-build','--wait','rental','revenue'])
for _ in range(150):
 result=run(['exec','-T','rental-db','psql','-U','rental','-d','rental_db','-At','-c',"select count(*) from saga_operations where kind='REVENUE_SYNC' and state='PENDING'"],capture_output=True,text=True)
 if result.stdout.strip()=='0':break
 time.sleep(1)
else:raise RuntimeError('Pending revenue obligations did not drain after restart')
print('PASS: physical operations finish during outage; durable obligations survive Rental restart and drain after Revenue recovery.')
