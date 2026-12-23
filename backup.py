"""Create an explicit, non-overwriting SQLite snapshot in a trusted directory."""
import argparse
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

def backup(source, destination):
    source = Path(source).expanduser().absolute()
    destination = Path(destination).expanduser().absolute()
    # Read-only URI prevents accidentally creating a missing source.
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise sqlite3.DatabaseError("snapshot failed quick_check")
        except BaseException:
            destination.unlink(missing_ok=True)
            raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="existing SQLite database")
    parser.add_argument("destination", help="new snapshot path; never overwritten")
    args = parser.parse_args()
    try:
        backup(args.source, args.destination)
    except (OSError, sqlite3.Error) as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1
    print("Snapshot created; protect and test it separately.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
