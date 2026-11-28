"""Sequential regression with results printed to the terminal only."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
python = sys.executable
commands = [[python, 'infrastructure/scripts/test_stack.py', session] for session in
            ('infra', 'equipment', 'equipment-db', 'gateway', 'rental-db', 'sagas', 'recovery', 'migration')]
commands += [
    [python, '-m', 'pytest', 'tests/security', '-v', '--tb=short'],
    [python, '-m', 'pytest', 'tests/unit', '-v', '--tb=short'],
    ['npm.cmd' if sys.platform == 'win32' else 'npm', 'test', '--prefix', 'frontend'],
    ['npm.cmd' if sys.platform == 'win32' else 'npm', 'run', 'build', '--prefix', 'frontend'],
]
failed = []
for command in commands:
    print('\nRunning verification: ' + subprocess.list2cmdline(command), flush=True)
    result = subprocess.run(command, cwd=root)
    if result.returncode:
        failed.append(command)
print(f'Completed {len(commands)} verification sessions; failed sessions: {len(failed)}', flush=True)
raise SystemExit(bool(failed))
