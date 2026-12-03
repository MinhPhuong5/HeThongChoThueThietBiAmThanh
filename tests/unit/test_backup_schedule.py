import importlib.util,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'infrastructure/scripts/backup'))
import schedule,scheduled_run

def test_windows_task_explicit_timezone_no_overlap_and_full_paths():
    import xml.etree.ElementTree as ET
    data=schedule.render('windows','audio-rental',python='C:/Program Files/Python/python.exe')
    tree=ET.fromstring(data);ns={'s':'http://schemas.microsoft.com/windows/2004/02/mit/task'}
    assert tree.find('.//s:StartBoundary',ns).text.endswith('T02:00:00+07:00')
    assert tree.find('.//s:MultipleInstancesPolicy',ns).text=='IgnoreNew'
    assert tree.find('.//s:Command',ns).text=='C:/Program Files/Python/python.exe'
    assert '--compose docker-compose.yml' in tree.find('.//s:Arguments',ns).text

def test_linux_schedules_have_vietnam_timezone_and_watchdog():
    units=schedule.render('systemd','audio-rental')
    assert 'Asia/Ho_Chi_Minh' in units['timer'] and 'Persistent=true' in units['timer']
    assert 'scheduled_run.py' in units['service'] and 'TimeoutStartSec=25min' in units['service']
    assert schedule.render('cron','audio-rental').startswith('CRON_TZ=Asia/Ho_Chi_Minh\n0 2 ')

def test_watchdog_restores_only_its_own_writers(tmp_path,monkeypatch):
    monkeypatch.setattr(scheduled_run,'ROOT',tmp_path)
    folder=tmp_path/'storage/operations';folder.mkdir(parents=True)
    marker=folder/'backup-active-audio-rental.json'
    marker.write_text(json.dumps({'job_id':'own','writer_ids':['container-original']}))
    calls=[];monkeypatch.setattr(scheduled_run,'run',lambda args,**kw:calls.append(args))
    assert not scheduled_run.recover('audio-rental','foreign') and marker.exists()
    assert scheduled_run.recover('audio-rental','own') and not marker.exists()
    assert calls==[['docker','start','container-original']]
