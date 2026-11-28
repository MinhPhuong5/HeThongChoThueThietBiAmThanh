"""Create real demonstration stock through APIs. Never replaces existing accounts or data."""
import json
from pathlib import Path
import secrets
import subprocess
import httpx

root=Path(__file__).resolve().parents[2]
account=root/'.secrets/demo-account.json'
if not account.exists():
    account.write_text(json.dumps({'email':'admin@amthanh.local','password':secrets.token_urlsafe(24)},indent=2),encoding='utf-8')
credentials=json.loads(account.read_text(encoding='utf-8'))
result=subprocess.run(['docker','compose','exec','-T','rental','python','-m','app.manage','create-admin','--email',credentials['email'],'--password-stdin'],input=credentials['password']+'\n',capture_output=True,text=True,cwd=root)
if result.returncode and 'Account exists' not in result.stdout+result.stderr:
    raise SystemExit('Cannot create administrator; inspect service status.')
result=subprocess.run(['docker','compose','exec','-T','equipment','python','-m','app.seed'],cwd=root)
raise SystemExit(result.returncode)
