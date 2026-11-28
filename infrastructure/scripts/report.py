"""Legacy command wrapper. Report files are disabled at the user's request."""
import argparse
from pathlib import Path
import subprocess
parser = argparse.ArgumentParser()
parser.add_argument('--title', default='Verification')
parser.add_argument('--stage', default='')
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ['--'] else args.command
if not command:
    parser.error('A command is required')
print(args.title, flush=True)
raise SystemExit(subprocess.call(command, cwd=Path(__file__).resolve().parents[2]))
