# JARVIS Local — storage foundation

**Status: early local prototype, not an autonomous assistant.** This first slice provides a SQLite-backed memory and task ledger with a small command-line interface. An optional loopback adapter targets an existing Ollama-compatible server and has only been tested against a local stub. Browser and computer control, voice interaction, and autonomous execution are not implemented.

## What works

- Add, search and delete text memories; create and list tasks.
- Advance tasks through validated states: queued → active → done, with active → queued for deferral. Done is terminal.
- Persist data across CLI processes. The CLI emits JSON on success and nonzero exit codes on errors.
- Storage makes no network calls. The optional inference adapter connects only to 127.0.0.1 when explicitly invoked. Python code uses only the standard library.

## Architecture and decisions

```text
stdin / arguments
      ↓
argparse CLI (jarvis.py) → validation / state transitions (store.py)
                                     ↓
                          local SQLite database
```

SQLite gives transactional writes and a simple local deployment. Parameterized SQL avoids treating user input as SQL. Task updates use a state predicate to detect a competing change between read and write; this is not a distributed scheduler. Memory retrieval is substring matching, not semantic search. SQLite's built-in lower() is not full Unicode case folding.

## Run

Requires Python 3.9 or newer with the standard sqlite3 module. From this directory:

```sh
python3 jarvis.py --help
python3 jarvis.py remember
# Type a note, press Return, then Ctrl-D to finish stdin.
python3 jarvis.py find --query note
python3 jarvis.py task-add
# Type a task title, press Return, then Ctrl-D.
python3 jarvis.py tasks
python3 jarvis.py transition 1 active
python3 jarvis.py transition 1 done
python3 jarvis.py forget 1
```

IDs are returned by add commands; use the actual ID instead of assuming 1. By default the database is under ~/Library/Application Support/Jarvis Local/store.sqlite3. Use --db PATH before the subcommand to select a different database. The default location is intended for macOS; it is not a portable OS-specific data-directory implementation. Input through stdin avoids putting note content in CLI arguments, but terminal output, shell history, pipes and backups can still reveal data.

## Verification

```sh
python3 -m unittest -v
```

On the development Mac, nineteen unit and subprocess integration tests passed on 23 December 2026. They use temporary databases and cover validation, search, deletion, persistence, state transitions, CLI errors and new POSIX file permissions. This is not a performance benchmark or a security audit.

## Privacy and limitations

The database is plaintext, not encrypted by this application. New POSIX files are requested with mode 0600 and new directories with 0700, subject to the environment; existing paths are not re-permissioned. Other processes running as the same user can read them. Do not store credentials or highly sensitive data. Deletion removes a row from the current database but does not guarantee erasure from journals, snapshots or backups. Protect and back up the database appropriately.

The code is an early foundation: no general migration framework, authentication, concurrent-load benchmark, semantic retrieval, tool sandbox or action approval mechanism. There is no claim of M4-specific optimization. It is not ready for unattended real-world actions.

## Next milestones

1. Add schema migrations, bounded storage, recovery tests and measurable performance experiments.
2. Validate the adapter with a real local model; measure latency and memory on the target M4.
3. Add a permission-scoped tool interface with explicit approval for consequential actions and an auditable event log.
4. Add voice and browser/computer adapters only after threat modeling and tests; keep external access opt-in.

CI, licensing, release assets and a public repository are pending review. No projects or claims should be published without the owner's approval.

## Optional memory-grounded questions

`assistant.py` connects only to 127.0.0.1. It requires a separately installed, already-running Ollama-compatible server and an already installed model. Neither is bundled or downloaded here. Real-model inference and M4-specific performance remain unvalidated.

Run `python3 assistant.py --model MODEL`, enter a question, then finish with Ctrl-D. To opt in to memory context, run `python3 assistant.py --model MODEL --memory-query topic`. Use `--db PATH` to select an existing database.

The query selects up to five newest literal substring matches, truncated to 500 characters each. Questions and answers are not automatically stored. The query argument can appear in process listings and shell history.

The local server receives the question and selected excerpts and may log them. Loopback is not authentication: another local process could impersonate the server. Only use a trusted server and model. Prompt instructions to treat memory as data are not a security boundary; model output may be wrong or influenced by untrusted context. This client has no tools and takes no actions.

Tests exercise the memory-to-HTTP path using a fake local server, not a real model. No inference benchmark has been run.

## Schema lifecycle

The store creates schema version 1 for an empty database. It adopts the original unversioned layout only when its table definitions match, preserving rows and recording SQLite `user_version = 1` in the same transaction. Unknown layouts and newer versions are rejected. Initialization failure rolls back.

Back up an existing database before opening it with a new release. This strict check is compatibility detection, not authentication or an integrity check; it does not provide automated recovery or a general migration framework. Tests exercise legacy adoption, rejection and an injected rollback failure with temporary or in-memory databases.

## Manual SQLite snapshot

Run `python3 backup.py /path/to/source.sqlite3 /secure/path/snapshot.sqlite3` to create a new snapshot. Choose an existing source and a new destination in a trusted local directory; the command refuses to overwrite a file. It uses SQLite's backup API with a read-only source and requests owner-only permissions (0600) for the new file.

The snapshot contains plaintext data. Protect it separately and keep it out of the repository. `quick_check` is not a security, schema or recovery guarantee. Test a restore to a separate path without overwriting the original. This is manual, not automated recovery; interruption or power loss can leave a partial file. The code assumes a trusted destination directory and does not defend against hostile path replacement. Contention, network filesystems and crash recovery are not validated.

Local tests cover committed WAL data, reopening, collisions, missing and corrupt sources, and the CLI. On 23 Dec 2026, `python3 -m unittest discover -v` passed 23 tests locally in 1.496 seconds; this is not a benchmark.