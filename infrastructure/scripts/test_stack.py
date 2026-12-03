"""Run a single verification session against an isolated Docker project."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
secret_file = root / '.secrets' / 'test-gateway.env'
secret_file.parent.mkdir(exist_ok=True)
if not secret_file.exists():
    secret_file.write_text('TEST_GATEWAY_SECRET=' + secrets.token_hex(32) + '\n', encoding='utf-8')
parser = argparse.ArgumentParser()
parser.add_argument('session', choices=['up', 'workers', 'stabilization', 'infra', 'equipment', 'equipment-db', 'rental-db', 'sagas', 'gateway', 'recovery', 'migration'])
args = parser.parse_args()
compose = ['docker', 'compose', '-p', 'audio-rental-tests', '--env-file', '.env', '--env-file', '.secrets/test-gateway.env', '-f', 'docker-compose.yml', '-f', 'docker-compose.test.yml']
sessions = {
    'stabilization': ('Customer pagination, diagnostics, quotes and images', 'A-B', ['exec','-T','rental','python','-m','pytest','/tests/integration/test_admin_pages.py','/tests/integration/test_cart_quotes.py','/tests/integration/test_product_images.py','/tests/integration/test_product_recovery.py','/tests/integration/test_observability.py','-v','--tb=short']),
    'up': ('Isolated test stack build and health', '1', ['up', '-d', '--build', '--wait']),
    'infra': ('Isolated real service infrastructure and authentication', '1', ['exec', '-T', 'rental', 'python', '-m', 'pytest', '/tests/integration/test_infrastructure.py', '-v', '--tb=short']),
    'equipment': ('Isolated equipment REST concurrency and lifecycle', '2', ['exec', '-T', 'rental', 'python', '-m', 'pytest', '/tests/integration/test_equipment.py', '/tests/integration/test_categories.py', '-v', '--tb=short']),
    'equipment-db': ('PostgreSQL exclusion constraint and hold expiration', '2', ['exec', '-T', 'equipment', 'python', '-m', 'pytest', '/tests/equipment', '-v', '--tb=short']),
    'rental-db': ('Immutable receipts and operation target idempotency', '6', ['exec', '-T', 'rental', 'python', '-m', 'pytest', '/tests/rental', '-v', '--tb=short']),
    'sagas': ('Real REST Saga workflows with simulated signed IPN - NOT real Sandbox', '3-6', ['exec', '-T', 'rental', 'python', '-m', 'pytest', '/tests/integration/test_sagas.py', '/tests/integration/test_manual_cancellation.py', '-v', '--tb=short']),
    'gateway': ('Existing payment signature contracts; manual refunds never call gateway', '4', ['exec', '-T', 'payment', 'python', '-m', 'pytest', '/tests/payment/test_gateway.py', '-v', '--tb=short']),
    'workers': ('Concurrent business workers and exact intent replay', '8', []),
    'recovery': ('Container restart and network failure Saga recovery - simulated IPN', '8', []),
    'migration': ('Alembic schema drift and database independence', '8', []),
}
title, stage, command = sessions[args.session]
if 'pytest' in command:command += ['-p','no:cacheprovider']
if args.session == 'workers':
    compose,command=[],[sys.executable,'tests/two_worker_host.py']
elif args.session == 'recovery':
    compose, command = [], [sys.executable, 'tests/recovery_host.py']
elif args.session == 'migration':
    compose, command = [], [sys.executable, 'tests/migration_host.py']
print(title, flush=True)
raise SystemExit(subprocess.call([*compose, *command], cwd=root))
