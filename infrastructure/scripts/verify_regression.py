"""Sequential regression with results printed to the terminal only."""
from pathlib import Path
import subprocess
import re
import time
import os
import sys

sys.stdout.reconfigure(encoding='utf-8',errors='replace')
sys.stderr.reconfigure(encoding='utf-8',errors='replace')
root = Path(__file__).resolve().parents[2]
python = sys.executable
commands = [[python, 'infrastructure/scripts/test_stack.py', session] for session in
            ('infra', 'stabilization', 'equipment', 'equipment-db', 'gateway', 'rental-db', 'sagas', 'workers', 'recovery', 'migration')]
commands += [
    [python, 'tests/manual_refund_host.py'],
    [python, 'tests/manual_migration_host.py'],
    [python, '-m', 'pytest', 'tests/security', '-v', '--tb=short'],
    [python, '-m', 'pytest', 'tests/unit', '-v', '--tb=short'],
    ['npm.cmd' if sys.platform == 'win32' else 'npm', 'test', '--prefix', 'frontend'],
    ['npm.cmd' if sys.platform == 'win32' else 'npm', 'run', 'build', '--prefix', 'frontend'],
]
failed = []
for index,command in enumerate(commands,1):
    title=' '.join(command[1:]);expected='Exit 0; all applicable tests/checks pass; no skipped failures hidden'
    print(f'\nVerification {index}/{len(commands)}: {title}\nComponents: isolated service stack / frontend / policies as selected\nCommand: {subprocess.list2cmdline(command)}\nExpected: {expected}',flush=True)
    started=time.monotonic();lines=[]
    with subprocess.Popen(command,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf-8'}) as process:
        for line in process.stdout:print(line,end='',flush=True);lines.append(line)
        code=process.wait()
    summaries=[line for line in lines if re.search(r'\d+ (?:passed|failed|skipped|errors?)',line) and 'Files' not in line and 'session' not in line]
    counts={key:0 for key in ('passed','failed','skipped','errors')}
    if summaries:
        for number,label in re.findall(r'(\d+) (passed|failed|skipped|errors?)',summaries[-1]):counts['errors' if label in ('error','errors') else label]=int(number)
    if code:failed.append(command)
    print(f"Actual: {'FAIL' if code else 'PASS'} (exit {code}); Total={sum(counts.values()) if summaries else 'N/A (build/config)'}; Passed={counts['passed']}; Failed={counts['failed']}; Skipped={counts['skipped']}; Errors={counts['errors']}; Duration={time.monotonic()-started:.2f}s; Discovered issues={'see terminal output above' if code else 'none in this run'}; Environment limits=local isolated Docker; no public server or real external gateway acceptance",flush=True)
print(f'Completed {len(commands)} verification sessions; failed sessions: {len(failed)}',flush=True)
raise SystemExit(bool(failed))
