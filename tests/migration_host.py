import subprocess,sys
raise SystemExit(subprocess.call([sys.executable,'infrastructure/scripts/test_stack.py','migration']))
