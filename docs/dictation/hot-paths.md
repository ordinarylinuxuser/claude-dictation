# Hot paths

Where dictation spends its time, how large its data gets, and what each path may cost. A performance review starts here. The rules that follow from it are the `PERF-` rules in [performance-standards.md](../workflow/performance-standards.md).

## Budgets

| What | Budget | How it is measured |
| --- | --- | --- |
| From the shortcut to recording | 0.3 seconds | Not measured yet |
| Speech to text, for 11 seconds of speech | 1.5 seconds | The history's `stt_s`: 0.9 seconds when it was chosen |
| Tidying in clean mode, or with technical wording | 2 seconds | The history's `cleanup_s`: about 1.3 seconds when it was chosen |
| Tidying in structure mode | 4 seconds | The history's `cleanup_s`: about 2.5 seconds when it was chosen |
| Waiting for a Claude that does not answer | 20 seconds in clean mode, with technical wording or without, and 60 in structure mode | The time limits in `cleanup.py`, with the one retry |
| From the text to the window | 0.5 seconds | Not measured yet |
| Claude Code's hook | 0.2 seconds | `time dictate hook`: 0.04 seconds on 2026-12-28 |

## How large the data gets

| Data | Typical | Largest it must handle |
| --- | --- | --- |
| The history | 2 KB a dictation, 50 a day | 100 MB |
| One recording | 10 seconds, 320 KB | 3 minutes, 6 MB |
| A project's files, for the lexicon scan | 500 | 4,000, where it stops |

## Hot paths

| Path | Files | Runs | Data it touches | Budget | Rules |
| --- | --- | --- | --- | --- | --- |
| Starting and stopping | `claude_dictation/daemon.py`, `claude_dictation/audio.py` | At each shortcut, while the user waits | The recording | 0.3 seconds | PERF-START, PERF-BLOCK |
| From speech to pasted text | `claude_dictation/transcribe.py`, `claude_dictation/cleanup.py`, `claude_dictation/deliver.py`, `claude_dictation/clipboard.py` | For each dictation, while the user waits | One recording and its context | 4 seconds in clean mode, 6 in structure mode | PERF-BLOCK |
| The hook | `claude_dictation/project.py`, `claude_dictation/config.py`, `dictate.py` | With each prompt in Claude Code | One small file | 0.2 seconds | PERF-START |
| Paste again | `claude_dictation/history.py` | When asked, while the user waits | The history | 0.3 seconds | PERF-BOUND |
| The tray's look at the service | `claude_dictation/tray.py`, `claude_dictation/ipc.py` | Twice a second | The switches, the key file, and one request | No load anyone could notice | PERF-BOUND |

## Known costs

- **Whisper stays in memory,** about 500 MB, so that a dictation does not wait for it to load.
