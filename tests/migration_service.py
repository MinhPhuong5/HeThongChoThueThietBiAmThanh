"""Run inside each service, inspecting only its own database."""
import sys
sys.path.insert(0,'/code')
from alembic.config import Config
from alembic import command
from sqlalchemy import text
from common.runtime import Session,settings

with Session() as session:
    assert session.scalar(text('select current_database()'))==settings.service_name+'_db'
    expected={'revenue':'rev0001','rental':'0005','equipment':'0008'}[settings.service_name]
    assert session.scalar(text('select version_num from alembic_version'))==expected
command.upgrade(Config('alembic.ini'),'head')
command.check(Config('alembic.ini'))
print('3 passed: owned DB identity, migration replay, no schema drift')
