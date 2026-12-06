"""Retention pruning for nightly pg_dump files."""
import os
import sys


def prune_old_backups(dir: str, keep: int) -> list[str]:
    """Delete all but the `keep` newest *.sql.gz in `dir`; return deleted names.

    File names embed a timestamp (ielts-YYYYmmdd-HHMMSS.sql.gz), so a plain
    name sort is chronological.
    """
    names = sorted(n for n in os.listdir(dir) if n.endswith(".sql.gz"))
    doomed = names[: max(len(names) - max(keep, 0), 0)]
    for n in doomed:
        os.remove(os.path.join(dir, n))
    return doomed


if __name__ == "__main__":
    deleted = prune_old_backups(os.environ["BACKUP_DIR"], int(os.environ["BACKUP_KEEP"]))
    for n in deleted:
        print(f"pruned {n}", file=sys.stderr)
