<!-- From the freeorbit-workflow kit's docs/languages/python.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Python standards

The rules for this project's Python, beside the generic ones. Each rule sharpens a rule in [code-standards.md](../code-standards.md), [performance-standards.md](../performance-standards.md), or [data-standards.md](../data-standards.md), which it names, and a finding cites the Python rule. It never loosens the rule it sharpens.

Each review pass reads only its own section here, and only for the files `review.languages.python` matches.

## Structure

- **PY-LINT.** Sharpens CS-FMT. The check runs one formatter and linter, such as `ruff format --check` and `ruff check`, with no warnings left, and a type checker, such as mypy or pyright, on the public functions' type hints. A `# noqa`, a `# type: ignore`, or an `Any` at a boundary says why.
- **PY-TYPES.** Sharpens CS-TYPES. A feature's shared types go in `types.py` in its folder. A record that crosses a module is a dataclass, a `TypedDict`, or a schema model, never a loose `dict`.
- **PY-ERR.** Sharpens CS-ERR. No bare `except:`, and no `except Exception` that hides the error: catch what the code can handle, and re-raise with `raise ... from` to keep the cause. No `assert` for a check that must hold when Python runs with `-O`.
- **PY-TEST.** Sharpens CS-TEST. The project uses one test runner, such as pytest. Cases of one shape are one table, such as `pytest.mark.parametrize` with an `id` for each row; a rule for every input is one Hypothesis property.
  - Where the project prunes with mutation, it runs mutmut on the changed files.
- **PY-IMPORT.** Sharpens CS-NAME. No `import *`, so where each name comes from is plain. A package's dependencies are declared in `pyproject.toml`.
- **PY-DEFAULT.** Sharpens CS-STATE. No mutable default argument, such as `[]` or `{}`: the default is `None`, and the function makes a new one.

## Security

- **PY-CMD.** Sharpens SEC-INJECT. `subprocess` gets an argument list, never `shell=True` with text from outside. A value from outside goes after `--` where the tool takes it, so it is never read as an option.
  - No `eval` or `exec` on outside text, and no call that always runs a shell: `os.system`, `os.popen`, `subprocess.getoutput` or `getstatusoutput`, and `asyncio.create_subprocess_shell`.
- **PY-LOAD.** Sharpens SEC-PARSE. Outside data is never loaded with `pickle`, `marshal`, `shelve`, or a YAML loader other than `yaml.safe_load`. XML goes through `defusedxml`, and anything else through a schema, such as Pydantic, at the boundary.
  - Nor with what is built on pickle: `joblib.load`, `dill`, `jsonpickle`, `pandas.read_pickle`, `numpy.load` with `allow_pickle=True`, or `torch.load` without `weights_only=True`.
- **PY-PATH.** Sharpens SEC-PATH. A path built from input and its base folder are both resolved, then checked with `Path.is_relative_to`. An archive has a limit on its total unpacked size and its count of entries.
  - A tar archive is unpacked with `filter="data"`, on a Python with the June 2025 fixes to the filters, such as 3.12.11, 3.13.4, or later; on an older one, each entry is checked first.
  - A zip archive is unpacked with `zipfile`'s own `extractall`, which drops `..` and absolute names, or with each entry checked.
- **PY-SQL.** Sharpens SEC-INJECT. A query's values are parameters, through the driver or a query builder, never a string built from values by an f-string, `.format`, `%` formatting, or `+`. A driver's `%s` placeholder is a parameter.
- **PY-LOCK.** Sharpens SEC-SUPPLY. Dependencies are locked with hashes, such as `uv.lock` or `pip-compile --generate-hashes`, and CI installs from the lock.
- **PY-DEP.** Sharpens SEC-DEP. The deps scans run `pip-audit` or `osv-scanner` on the lock.
- **PY-SECRET.** Sharpens SEC-SECRET. A secret is read from the secret store, never kept in code or settings, and its type, such as Pydantic's `SecretStr`, keeps it out of logs and `repr`.

## Performance

- **PY-ASYNC.** Sharpens PERF-BLOCK. Async code never blocks: no `time.sleep`, `requests`, file work, or CPU-heavy work in a coroutine.
  - A network call uses an async client, such as httpx's. Blocking I/O, or a library with no async form, goes through `asyncio.to_thread`.
  - CPU-heavy Python goes to a process pool, through `run_in_executor` with a `ProcessPoolExecutor`: a thread still holds the interpreter's lock, so the loop still stalls.
- **PY-STREAM.** Sharpens PERF-BOUND. On a path where its size grows, nothing is read whole.
  - A file or a reply is read in pieces: by iterating, a generator, or a chunked read, such as `iter_content` with `stream=True`.
  - A query result is paged by key with a limit, or read through a server-side cursor, such as a named cursor in psycopg. Iterating a default cursor does not count: most drivers fetch every row first.
- **PY-START.** Sharpens PERF-START. A module does no I/O, network call, or process start when it is imported: that waits until a function is called.
- **PY-LOOP.** A guideline, not a hard rule. Sharpens PERF-ALLOC. On a path the hot-paths doc lists, no string built by `+=` in a loop, where `"".join` does.
  - No membership test on a list, repeated in a loop, that a `set` built once would answer. Work over a table of numbers runs vectorized in NumPy or pandas, not row by row with `iterrows` or `apply`.

## This project's

Rules this project adds for its Python. One here never repeats a kit rule's ID.

<!-- wf:local python -->
<!-- /wf:local python -->

## Sources

- [PEP 8](https://peps.python.org/pep-0008/), [Ruff's rules](https://docs.astral.sh/ruff/rules/), [mypy](https://mypy.readthedocs.io/), and pytest on [parametrizing](https://docs.pytest.org/en/stable/how-to/parametrize.html).
- Python's docs on [subprocess security](https://docs.python.org/3/library/subprocess.html#security-considerations), [pickle](https://docs.python.org/3/library/pickle.html), [tarfile's extraction filters](https://docs.python.org/3/library/tarfile.html#tarfile-extraction-filter), and [asyncio.to_thread](https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread).
- [Bandit](https://bandit.readthedocs.io/), [pip-audit](https://pypi.org/project/pip-audit/), [Hypothesis](https://hypothesis.readthedocs.io/), [mutmut](https://mutmut.readthedocs.io/), and [Pydantic's secret types](https://docs.pydantic.dev/latest/api/types/#pydantic.types.SecretStr).
