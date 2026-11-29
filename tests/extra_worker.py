"""A second business worker process for isolated concurrency/recovery tests only."""
import sys,time,threading
from pathlib import Path
import re
sys.path.insert(0,'/code')
from common.runtime import settings
assert settings.vnpay_tmn_code=='TESTONLY','Refuse additional worker outside isolated tests'
if settings.service_name=='rental':
    from common.runtime import Session,now
    from sqlalchemy import select
    from app.models import Saga
    from app.sagas import run,stop
    def worker():
        # Deliberately exclude PAYMENT/DEBT/CANCEL and all financial housekeeping.
        while not stop.wait(2):
            with Session() as db:
                ids=list(db.scalars(select(Saga.id).where(Saga.state=='PENDING',Saga.next_attempt<=now(),Saga.kind.in_(['BOOKING','EXTENSION','HANDOVER','REPLACE','RETURN'])).order_by(Saga.created_at).limit(30)))
            for operation in ids:run(operation)
elif settings.service_name=='equipment':
    from app.main import worker,stop
else:raise SystemExit('Financial workers are explicitly excluded')
thread=threading.Thread(target=worker,daemon=True);thread.start()
marker=sys.argv[2];assert re.fullmatch('[a-f0-9]{32}',marker)
Path('/tmp/echo-test-worker-ready-'+marker).touch()
try:
    deadline=time.monotonic()+min(int(sys.argv[1]),900)
    while time.monotonic()<deadline and not Path('/tmp/echo-test-worker-stop-'+marker).exists():time.sleep(.2)
finally:stop.set();thread.join(timeout=15)
print('PASS: second '+settings.service_name+' business worker exited')
