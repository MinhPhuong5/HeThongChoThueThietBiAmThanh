"""Explicit local administration; never exposes an HTTP role escalation endpoint."""
import argparse
import getpass
import sys
from sqlalchemy import select
from common.runtime import Session
from app.auth import hasher
from app.models import User

parser = argparse.ArgumentParser()
parser.add_argument('action', choices=['create-admin'])
parser.add_argument('--email', required=True)
parser.add_argument('--name', default='Quản trị viên')
parser.add_argument('--password-stdin', action='store_true')
args = parser.parse_args()
password = sys.stdin.readline().rstrip('\r\n') if args.password_stdin else getpass.getpass('Admin password (minimum 12 characters): ')
if len(password) < 12:
    raise SystemExit('Password too short')
with Session.begin() as session:
    if session.scalar(select(User.id).where(User.email == args.email.lower())):
        raise SystemExit('Account exists; refusing to modify it')
    session.add(User(email=args.email.lower(), name=args.name, password_hash=hasher.hash(password), role='ADMIN'))
print('Admin account created; password not logged.')
