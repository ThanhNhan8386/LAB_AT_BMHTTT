"""Offline unit/negative checks; integration is the 06 --smoke run."""
import importlib.util
from pathlib import Path
import zipfile
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/06_experiment.py'
spec = importlib.util.spec_from_file_location('experiment06', SCRIPT)
exp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)

@pytest.fixture
def sample(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    (root / 'a.bin').write_bytes(b'original A')
    (root / 'b.bin').write_bytes(b'original B')
    return root, exp.manifest(root)

@pytest.mark.parametrize('scenario', ['normal','data_loss','corruption','ransomware_sim'])
def test_fixture_and_source_integrity(tmp_path, sample, scenario):
    source, expected = sample
    dst = tmp_path / 'fixture'
    affected = set() if scenario == 'normal' else {'a.bin'}
    exp.build_fixture(source, dst, sorted(expected), affected, scenario)
    assert exp.correct(exp.manifest(dst), expected) == (2 if scenario == 'normal' else 1)
    assert exp.manifest(source) == expected


def test_negative_hash_mismatch(tmp_path, sample):
    source, expected = sample
    assert exp.correct({'a.bin':'wrong','b.bin':expected['b.bin']}, expected) == 1
    assert exp.correct({}, expected) == 0


def test_archive_roundtrip(tmp_path, sample):
    source, expected = sample
    archive = tmp_path / 'repo.zip'
    exp.archive_repo(source, archive)
    target = tmp_path / 'restored'
    with zipfile.ZipFile(archive) as z:
        z.extractall(target)
    assert exp.manifest(target) == expected
