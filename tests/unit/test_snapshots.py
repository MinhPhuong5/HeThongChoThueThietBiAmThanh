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
