import json
from pathlib import Path
import pytest
from common.runtime import now,settings
from app.system_health import system

@pytest.mark.parametrize('configured,verified,warning',[(False,False,False),(True,False,True),(True,True,False)])
def test_optional_offsite_does_not_warn_until_configured(monkeypatch,configured,verified,warning):
    assert settings.test_mode
    original=Path.read_text
    def read(path,*args,**kwargs):
        if path.name.startswith('backup-status-'):
            return json.dumps({'verified':True,'at':now().isoformat(),'offsite_configured':configured,'offsite_verified':verified})
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',read)
    codes={a['code'] for a in system()['alerts']}
    assert 'OFFSITE_NOT_CONFIGURED' not in codes
    assert ('OFFSITE_NOT_VERIFIED' in codes)==warning
    assert 'BACKUP_FAILED_OR_STALE' not in codes
