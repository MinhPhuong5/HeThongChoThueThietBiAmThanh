"""Render/install/check/uninstall an operator-owned backup schedule. Render is the default."""
import argparse,os,re,shlex,subprocess,sys,tempfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
from xml.sax.saxutils import escape
ROOT=Path(__file__).resolve().parents[3]

def render(kind,project,hour='02:00',python=sys.executable,extra=()):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*',project):raise ValueError('Invalid project name')
    datetime.strptime(hour,'%H:%M')
    args=[str(ROOT/'infrastructure/scripts/backup/scheduled_run.py'),'--project',project,'--compose','docker-compose.yml',*extra]
    if kind=='windows':
        # Interactive current-user task: Docker Desktop must be running in this session.
        day=(datetime.now(timezone(timedelta(hours=7)))+timedelta(days=1)).date()
        return f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
<Triggers><CalendarTrigger><StartBoundary>{day}T{hour}:00+07:00</StartBoundary><Enabled>true</Enabled><ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger></Triggers>
<Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><StartWhenAvailable>true</StartWhenAvailable><ExecutionTimeLimit>PT1H</ExecutionTimeLimit></Settings>
<Actions Context="Author"><Exec><Command>{escape(str(python))}</Command><Arguments>{escape(subprocess.list2cmdline(args))}</Arguments><WorkingDirectory>{escape(str(ROOT))}</WorkingDirectory></Exec></Actions></Task>'''
    command=shlex.join([str(python),*args])
    if kind=='cron':return f'CRON_TZ=Asia/Ho_Chi_Minh\n{int(hour[3:])} {int(hour[:2])} * * * cd {shlex.quote(str(ROOT))} && {command}\n'
    # systemd ExecStart has its own quoting and expands %, not shell syntax.
    def quoted(value):return '"'+str(value).replace('\\','\\\\').replace('"','\\"').replace('%','%%')+'"'
    executable=' '.join(quoted(x) for x in [python,*args])
    return {'service':f'[Unit]\nDescription=Echo Rent verified encrypted backup ({project})\n[Service]\nType=oneshot\nWorkingDirectory={quoted(ROOT)}\nExecStart={executable}\nTimeoutStartSec=25min\n',
            'timer':f'[Unit]\nDescription=Daily Echo Rent backup\n[Timer]\nOnCalendar=*-*-* {hour}:00 Asia/Ho_Chi_Minh\nPersistent=true\nUnit=echo-rent-backup-{project}.service\n[Install]\nWantedBy=timers.target\n'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['render','install','check','uninstall'],default='render',nargs='?')
    parser.add_argument('--kind',choices=['windows','cron','systemd'],default='windows' if os.name=='nt' else 'systemd');parser.add_argument('--project',default='audio-rental');parser.add_argument('--time',default='02:00');parser.add_argument('--replace',action='store_true');parser.add_argument('--python',default=sys.executable)
    args,extra=parser.parse_known_args();content=render(args.kind,args.project,args.time,args.python,extra)
    name='echo-rent-backup-'+args.project
    if args.action=='render':
        if isinstance(content,dict):
            for extension,value in content.items():print(name+'.'+extension+'\n'+value)
        else:print(content)
        return
    if args.kind=='cron':
        if os.name=='nt':raise ValueError('cron requires Linux')
        current=subprocess.run(['crontab','-l'],capture_output=True,text=True)
        if current.returncode not in (0,1):raise RuntimeError('Cannot read current crontab')
        text=current.stdout;begin='# BEGIN '+name;end='# END '+name
        pattern=re.compile(r'(?m)^'+re.escape(begin)+r'\n.*?^'+re.escape(end)+r'\n?',re.S|re.M)
        match=pattern.search(text)
        if args.action=='check':print(match.group() if match else 'Schedule not installed');raise SystemExit(0 if match else 1)
        if args.action=='install' and match and not args.replace:raise ValueError('Cron schedule exists; inspect or explicitly use --replace')
        clean=pattern.sub('',text)
        if args.action=='install':
            prior=re.findall(r'(?m)^CRON_TZ=(.*)$',clean)
            restore=prior[-1] if prior else ''
            clean=clean.rstrip('\n')+'\n'+begin+'\n'+content+'CRON_TZ='+restore+'\n'+end+'\n'
        subprocess.run(['crontab','-'],input=clean,text=True,check=True);return
    if args.kind=='windows':
        if os.name!='nt':raise ValueError('Windows Task Scheduler requires Windows')
        exists=subprocess.run(['schtasks','/Query','/TN',name],capture_output=True).returncode==0
        if args.action=='check':
            if not exists:print('Schedule not installed: '+name);raise SystemExit(1)
            raise SystemExit(subprocess.call(['schtasks','/Query','/TN',name,'/V','/FO','LIST']))
        if args.action=='uninstall':raise SystemExit(subprocess.call(['schtasks','/Delete','/TN',name,'/F']))
        if exists and not args.replace:raise ValueError('Task exists; inspect it or explicitly use --replace')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'backup.xml';path.write_text(content,encoding='utf-16')
            subprocess.run(['schtasks','/Create','/TN',name,'/XML',str(path),*(['/F'] if args.replace else [])],check=True)
    else:
        if os.name=='nt':raise ValueError('systemd requires Linux')
        directory=Path.home()/'.config/systemd/user';unit=name+'.timer'
        if args.action=='check':raise SystemExit(subprocess.call(['systemctl','--user','status',unit]))
        if args.action=='uninstall':
            subprocess.run(['systemctl','--user','disable','--now',unit],check=True)
            for extension in ('timer','service'):(directory/(name+'.'+extension)).unlink(missing_ok=True)
        else:
            directory.mkdir(parents=True,exist_ok=True)
            if any((directory/(name+'.'+x)).exists() for x in content) and not args.replace:raise ValueError('Units exist; inspect or explicitly use --replace')
            for extension,value in content.items():(directory/(name+'.'+extension)).write_text(value)
        subprocess.run(['systemctl','--user','daemon-reload'],check=True)
        if args.action=='install':subprocess.run(['systemctl','--user','enable','--now',unit],check=True)
if __name__=='__main__':main()
