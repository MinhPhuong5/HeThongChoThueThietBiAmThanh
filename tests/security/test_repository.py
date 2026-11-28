from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def test_local_secrets_are_ignored():
    paths = ['.env', '.secrets/private.pem', '.secrets/demo-account.json', '.secrets/test-gateway.env']
    result = subprocess.run(['git', 'check-ignore', *paths], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0
    assert set(result.stdout.splitlines()) == set(paths)


def test_no_secret_files_are_tracked():
    result = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True)
    tracked = [p.decode('utf-8').replace('\\', '/') for p in result.stdout.split(b'\0') if p]
    assert not any(p == '.env' or p.startswith('.secrets/') or p.endswith('/private.pem') for p in tracked)
