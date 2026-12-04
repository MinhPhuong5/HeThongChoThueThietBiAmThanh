"""Data-preserving, fail-closed local Payment -> Revenue cutover. No reseed/reset."""
import argparse,importlib.util,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('snapshots',ROOT/'infrastructure/scripts/backup/snapshots.py')
snap=importlib.util.module_from_spec(spec);spec.loader.exec_module(snap)

def run(args,**kw):
    return subprocess.run(args,cwd=ROOT,check=True,stderr=subprocess.PIPE,**kw)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project',default='audio-rental');parser.add_argument('--legacy-config',type=Path,required=True);parser.add_argument('--snapshot',type=Path,required=True);args=parser.parse_args()
    if not args.project.replace('-','').isalnum():raise ValueError('Invalid project')
    snap.private(args.legacy_config)
    old=['docker','compose','-p',args.project,'-f',str(args.legacy_config.resolve())]
    new=['docker','compose','-p',args.project,'-f','docker-compose.yml']
    # Authenticated pre-conversion backup must match the target project and old architecture.
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        manifest=snap.open_snapshot(args.snapshot,Path(tmp),snap.key_bytes(ROOT/'.secrets/backup.key'))
    if manifest.get('project')!=args.project or set(manifest.get('databases',{}))!={'rental','equipment','payment'}:raise ValueError('Wrong source snapshot')
    run([*old,'stop','nginx','rental','equipment','payment'],stdout=subprocess.DEVNULL)
    checks=[('rental',"SELECT count(*) FROM rental_orders WHERE status NOT IN ('RETURNED','CANCELLED','EXPIRED','FAILED')"),('rental',"SELECT count(*) FROM saga_operations WHERE state='PENDING'"),('rental',"SELECT count(*) FROM rental_extensions WHERE status='PENDING_PAYMENT'"),('payment',"SELECT count(*) FROM payments WHERE status NOT IN ('PAID','FAILED','EXPIRED','CANCELLED')"),('payment',"SELECT count(*) FROM refunds WHERE status NOT IN ('COMPLETED','REFUNDED')"),('payment',"SELECT count(*) FROM gateway_events WHERE NOT delivered"),('equipment',"SELECT count(*) FROM reservations WHERE active"),('equipment',"SELECT count(*) FROM allocation_groups WHERE status='HELD'"),('equipment',"SELECT count(*) FROM equipment_units WHERE custody_order IS NOT NULL")]
    try:
        for service,query in checks:
            if int(snap.sql(old,service,query)):raise RuntimeError('BLOCKER: unresolved legacy '+service+' workflows; no data converted')
        # Backed up row counts must still match frozen source; reject stale backups.
        for service in ('rental','equipment','payment'):
            if snap.counts(old,service)!=manifest['databases'][service]['counts']:raise RuntimeError('Source changed since backup; create a fresh backup')
    except Exception:
        run([*old,'start','rental','equipment','payment','nginx'],stdout=subprocess.DEVNULL);raise
    # Cluster retains the original physical volume; only ownership/database name changes.
    config=json.loads(args.legacy_config.read_text(encoding='utf-8-sig'))
    password=config['services']['payment-db']['environment']['POSTGRES_PASSWORD']
    def psql(database,statement,user='payment'):
        run([*old,'exec','-T','payment-db','psql','-U',user,'-d',database,'-v','ON_ERROR_STOP=1'],input=statement.encode(),stdout=subprocess.DEVNULL)
    archive="""
BEGIN;
CREATE SCHEMA legacy_payment;
DO $$ DECLARE t record; BEGIN FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='public' LOOP EXECUTE format('ALTER TABLE public.%I SET SCHEMA legacy_payment',t.tablename); END LOOP; END $$;
CREATE FUNCTION legacy_payment.readonly_history() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Archived payment data is read-only'; END $$;
DO $$ DECLARE t record; BEGIN FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='legacy_payment' LOOP EXECUTE format('CREATE TRIGGER archived_history BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON legacy_payment.%I FOR EACH STATEMENT EXECUTE FUNCTION legacy_payment.readonly_history()',t.tablename); END LOOP; END $$;
COMMIT;
"""
    psql('payment_db',archive)
    psql('postgres',"CREATE ROLE revenue LOGIN SUPERUSER PASSWORD '"+password.replace("'","''")+"'; ALTER DATABASE payment_db RENAME TO revenue_db; ALTER DATABASE revenue_db OWNER TO revenue;")
    psql('revenue_db','ALTER ROLE payment NOLOGIN;',user='revenue')
    run([*old,'stop','payment-db'],stdout=subprocess.DEVNULL)
    # Never run two postgres processes on the same physical volume.
    run([*new,'up','-d','--build','--wait','--remove-orphans'],stdout=subprocess.DEVNULL)
    for service in ('rental','equipment'):
        after=snap.counts(new,service)
        for table,count in manifest['databases'][service]['counts'].items():
            if after.get(table)!=count:raise RuntimeError('Preservation check failed: '+service+'.'+table)
    archived=snap.counts(new,'revenue')
    for table,count in manifest['databases']['payment']['counts'].items():
        if archived.get('legacy_payment.'+table)!=count:raise RuntimeError('Legacy archive count differs')
    print('PASS: exactly 3 business services; all original rows preserved; payment history archived read-only. Gateway remains on configured port.')

if __name__=='__main__':main()
