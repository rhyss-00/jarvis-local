"""Local, deliberately non-autonomous CLI for the storage foundation."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from store import Store

def parser():
    p = argparse.ArgumentParser(description="Local JARVIS storage foundation")
    default = Path.home() / "Library" / "Application Support" / "Jarvis Local" / "store.sqlite3"
    p.add_argument("--db", type=Path, default=default, help="SQLite path (default: local Application Support)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("remember", help="Read a memory from stdin")
    find = sub.add_parser("find", help="List memories")
    find.add_argument("--query", default="")
    find.add_argument("--limit", type=int, default=50)
    forget = sub.add_parser("forget", help="Delete a memory by ID")
    forget.add_argument("id", type=int)
    sub.add_parser("task-add", help="Read a task title from stdin")
    sub.add_parser("tasks", help="List tasks")
    move = sub.add_parser("transition", help="Change task state")
    move.add_argument("id", type=int)
    move.add_argument("state", choices=("queued", "active", "done"))
    return p

def read_input(max_chars):
    if sys.stdin.isatty():
        print("Enter text, then end input with Ctrl-D:", file=sys.stderr)
    value = sys.stdin.read(max_chars + 1)
    if len(value) > max_chars:
        raise ValueError("input too long")
    return value

def main(argv=None):
    args = parser().parse_args(argv)
    store = None
    try:
        store = Store(args.db.expanduser())
        if args.command == "remember":
            result = {"id": store.add_memory(read_input(100000))}
        elif args.command == "find":
            result = store.list_memories(args.query, args.limit)
        elif args.command == "forget":
            result = {"deleted": store.delete_memory(args.id)}
        elif args.command == "task-add":
            result = {"id": store.add_task(read_input(1000))}
        elif args.command == "tasks":
            result = store.list_tasks()
        else:
            store.transition(args.id, args.state)
            result = {"id": args.id, "state": args.state}
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, KeyError, RuntimeError, OSError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        if store is not None:
            store.close()

if __name__ == "__main__":
    sys.exit(main())
