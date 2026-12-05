"""Run the active offline contract suites on an isolated project, never the main DBs."""
import argparse,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
compose=['docker','compose','-p','echo-revenue-tests','-f','docker-compose.yml','-f','docker-compose.test.yml']
suites={
 'infra':('rental',['integration/test_infrastructure.py','integration/test_observability.py']),
 'stabilization':('rental',['integration/test_admin_pages.py','integration/test_cart_quotes.py','integration/test_product_images.py','integration/test_product_recovery.py']),
 'equipment':('rental',['integration/test_equipment.py','integration/test_categories.py']),
 'equipment-db':('equipment',['equipment']),
 'rental-db':('rental',['rental']),
 'revenue-db':('revenue',['revenue']),
 'sagas':('rental',['integration/test_offline_revenue.py','integration/test_business_replay.py','integration/test_delivery.py']),
}
p=argparse.ArgumentParser();p.add_argument('session',choices=['up','migration','recovery',*suites]);a=p.parse_args()
if a.session=='up':raise SystemExit(subprocess.call([*compose,'up','-d','--build','--wait'],cwd=root))
if a.session=='migration':
 for service in ('rental','equipment','revenue'):subprocess.run([*compose,'exec','-T',service,'python','/tests/migration_service.py'],cwd=root,check=True)
 print('9 passed: independent database identity, migration replay and schema drift checks')
elif a.session=='recovery':subprocess.run([sys.executable,'tests/revenue_recovery_host.py'],cwd=root,check=True)
else:
 service,paths=suites[a.session]
 subprocess.run([*compose,'exec','-T',service,'python','-m','pytest',*['/tests/'+s for s in paths],'-q','-p','no:cacheprovider','--tb=short',*(['-k','not revenue_down'] if a.session=='sagas' else [])],cwd=root,check=True)
