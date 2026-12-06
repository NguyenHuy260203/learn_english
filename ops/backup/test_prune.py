import os

from prune import prune_old_backups


def _make(tmp_path, names):
    for n in names:
        (tmp_path / n).write_bytes(b"x")


def test_keeps_newest_n(tmp_path):
    names = [f"ielts-2026010{i}-000000.sql.gz" for i in range(1, 6)]
    _make(tmp_path, names)
    deleted = prune_old_backups(str(tmp_path), keep=3)
    assert sorted(deleted) == names[:2]
    assert sorted(os.listdir(tmp_path)) == names[2:]


def test_keep_ge_count_deletes_nothing(tmp_path):
    names = [f"ielts-2026010{i}-000000.sql.gz" for i in range(1, 3)]
    _make(tmp_path, names)
    assert prune_old_backups(str(tmp_path), keep=5) == []
    assert sorted(os.listdir(tmp_path)) == names
