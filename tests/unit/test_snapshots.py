import importlib.util,io,json,sys,tarfile
from pathlib import Path
import pytest
from cryptography.exceptions import InvalidTag
spec=importlib.util.spec_from_file_location('snapshots',Path(__file__).resolve().parents[2]/'infrastructure/scripts/backup/snapshots.py')
snapshots=importlib.util.module_from_spec(spec);spec.loader.exec_module(snapshots)

def source(folder):
    for service in snapshots.DBS:(folder/(service+'.dump')).write_bytes(b'custom-format-fixture')
    for storage in ('products','evidence'):
        with tarfile.open(folder/(storage+'.tar'),'w') as archive:
            entry=tarfile.TarInfo('photo.png');entry.size=3;archive.addfile(entry,io.BytesIO(b'abc'))
    data={'files':{k:snapshots.tar_inventory(folder/(k+'.tar')) for k in ('products','evidence')},'checksums':{p.name:snapshots.sha(p) for p in folder.iterdir()}}
    (folder/'manifest.json').write_text(json.dumps(data))
    return data

def test_encrypted_snapshot_roundtrip_and_tamper_rejection(tmp_path):
    folder=tmp_path/'source';folder.mkdir();expected=source(folder);key=b'K'*32;backup=tmp_path/'sample.erbackup';snapshots.seal(folder,backup,key)
    output=tmp_path/'restore';output.mkdir();assert snapshots.open_snapshot(backup,output,key)==expected
    raw=bytearray(backup.read_bytes());raw[-1]^=1;backup.write_bytes(raw)
    with pytest.raises(InvalidTag):snapshots.open_snapshot(backup,output,key)

def test_refuse_live_or_existing_restore_name_without_running_docker():
    from types import SimpleNamespace
    with pytest.raises(ValueError,match='new echo-restore'):snapshots.restore(SimpleNamespace(project='audio-rental'))


def test_refund_database_metadata_must_match_private_files():
    data={'format':3,'databases':{'payment':{'counts':{'refund_evidence':1}}},'files':{'refund-evidence':{'photo.webp':'expected'}},'refund_evidence_inventory':[{'filename':'photo.webp','file_hash':'expected'}]}
    snapshots.validate_refund_inventory(data)
    data['refund_evidence_inventory'][0]['file_hash']='corrupted'
    with pytest.raises(ValueError,match='metadata/file hash'):snapshots.validate_refund_inventory(data)


@pytest.mark.parametrize('tag_moved',[False,True])
def test_containerd_backup_uses_runnable_exact_image_not_stale_config_digest(monkeypatch,tag_moved):
    from types import SimpleNamespace
    info={'Image':'unrunnable-config','Config':{'Image':'mutable-tag'},'ImageManifestDescriptor':{'digest':'original-manifest','platform':{'os':'linux','architecture':'amd64'}}}
    def run(command,**kwargs):
        if command[:2]==['docker','inspect']:value=json.dumps([info])
        elif command[1:3]==['image','ls']:value='retained-index\n'
        else:
            reference=command[-3]
            if reference=='unrunnable-config':raise RuntimeError('Config ID unavailable after restart')
            if '--platform' in command:value='newer-manifest' if reference=='mutable-tag' and tag_moved else 'original-manifest'
            else:value='retained-index' if reference=='retained-index' else 'current-index'
        return SimpleNamespace(stdout=value.encode())
    monkeypatch.setattr(snapshots,'run',run)
    assert snapshots.container_image('container')==('retained-index' if tag_moved else 'current-index')


def test_classic_docker_image_id_needs_no_platform_flag(monkeypatch):
    from types import SimpleNamespace
    calls=[]
    def run(command,**kwargs):
        calls.append(command)
        return SimpleNamespace(stdout=json.dumps([{'Image':'exact-config','Config':{'Image':'tag'}}]).encode() if command[1]=='inspect' else b'exact-config')
    monkeypatch.setattr(snapshots,'run',run)
    assert snapshots.container_image('container')=='exact-config'
    assert not any('--platform' in command for command in calls)

def test_storage_tar_rejects_traversal_and_symlink(tmp_path):
    path=tmp_path/'unsafe.tar'
    with tarfile.open(path,'w') as archive:
        entry=tarfile.TarInfo('../escape');entry.size=3;archive.addfile(entry,io.BytesIO(b'abc'))
    with pytest.raises(ValueError,match='Unsafe'):snapshots.tar_inventory(path)

def test_retention_never_removes_another_project_legacy_or_partial_backup(tmp_path):
    for day in range(1,13):
        for project in ('alpha','beta'):(tmp_path/f'echo-202611{day:02}T010000-{project}.erbackup').write_bytes(b'verified-fixture')
    legacy=tmp_path/'echo-20261101T010000.erbackup';legacy.write_bytes(b'legacy')
    partial=tmp_path/'echo-20261113T010000-alpha.partial';partial.write_bytes(b'incomplete')
    snapshots.retain(tmp_path,'alpha',daily=2,weekly=1)
    assert len(list(tmp_path.glob('*-beta.erbackup')))==12
    assert legacy.exists() and partial.exists()
    assert {p.name for p in tmp_path.glob('*-alpha.erbackup')}=={'echo-20261111T010000-alpha.erbackup','echo-20261112T010000-alpha.erbackup'}

def test_invalid_retention_cannot_remove_all_verified_backups(tmp_path):
    existing=tmp_path/'echo-20261112T010000-alpha.erbackup';existing.write_bytes(b'verified-fixture')
    with pytest.raises(ValueError):snapshots.retain(tmp_path,'alpha',daily=0,weekly=0)
    assert existing.read_bytes()==b'verified-fixture'


def test_stream_cipher_remains_compatible_and_includes_refund_evidence(tmp_path):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    folder=tmp_path/'source';folder.mkdir();data=source(folder)
    (folder/'revenue.dump').rename(folder/'payment.dump')
    with tarfile.open(folder/'refund-evidence.tar','w') as archive:
        item=tarfile.TarInfo('private-proof.webp');item.size=4;archive.addfile(item,io.BytesIO(b'test'))
    data['files']['refund-evidence']=snapshots.tar_inventory(folder/'refund-evidence.tar')
    data['checksums']={p.name:snapshots.sha(p) for p in folder.iterdir() if p.name!='manifest.json'}
    (folder/'manifest.json').write_text(json.dumps(data));key=b'K'*32;archive=tmp_path/'new.erbackup';snapshots.seal(folder,archive,key)
    raw=archive.read_bytes();offset=len(snapshots.MAGIC)
    assert AESGCM(key).decrypt(raw[offset:offset+12],raw[offset+12:],snapshots.MAGIC).startswith(b'\x1f\x8b')
    output=tmp_path/'restored';output.mkdir();restored=snapshots.open_snapshot(archive,output,key)
    assert restored['files']['refund-evidence']=={'private-proof.webp':snapshots.hashlib.sha256(b'test').hexdigest()}


def test_offsite_copy_verifies_checksum_without_claiming_same_disk_as_real_offsite(tmp_path):
    original=tmp_path/'echo-test.erbackup';original.write_bytes(b'encrypted-fixture');target=tmp_path/'copy'
    with pytest.raises(ValueError,match='Real offsite'):snapshots.copy_offsite(original,target)
    result=snapshots.copy_offsite(original,target,test_mode=True)
    assert result['offsite_copy_verified'] is True and result['offsite_verified'] is False and result['offsite_mode']=='simulation'
    assert (target/original.name).read_bytes()==original.read_bytes()
    (target/original.name).write_bytes(b'different')
    with pytest.raises(ValueError,match='different archive'):snapshots.copy_offsite(original,target,test_mode=True)
    assert original.read_bytes()==b'encrypted-fixture'


def test_preflight_refuses_low_disk_before_stopping_any_writer(tmp_path,monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(snapshots,'sql',lambda *args:'1000000')
    commands=[]
    def run(command,**kwargs):
        commands.append(command);return SimpleNamespace(returncode=0,stdout=b'10000 /data')
    monkeypatch.setattr(snapshots.subprocess,'run',run)
    monkeypatch.setattr(snapshots.shutil,'disk_usage',lambda path:SimpleNamespace(free=1))
    with pytest.raises(ValueError,match='Insufficient free disk'):snapshots.preflight(['docker','compose'],tmp_path)
    assert not any('stop' in command for command in commands)
