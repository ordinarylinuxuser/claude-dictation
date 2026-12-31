# Threat model

What dictation protects, who could attack it, and where. A security review starts here. The rules that follow from it are the `SEC-` rules in [code-standards.md](../workflow/code-standards.md).

## What we protect

| Asset | Where it is | The worst outcome |
| --- | --- | --- |
| The user's voice | A recording, while it is worked on | Heard by someone else |
| What was dictated | The history, the clipboard, and the request to Anthropic | Read by someone else, or pasted into the wrong window |
| The API key | `~/.config/dictate/anthropic_key` | Someone spends the user's money |
| The user's session | The window that is pasted into | Text runs as a command the user never gave |
| Claude Code's settings | `~/.claude/settings.json` | Hooks lost or changed |

## Who could attack it

| Who | What they control | What they want |
| --- | --- | --- |
| Another user on the computer | Their own files, and `/tmp` | To read the history, or drive the service |
| Whoever wrote a project the user opens | Its `CLAUDE.md`, glossary, lexicon, and file names | To change what is pasted, or have files sent that are not the project's |
| Someone in the room, or a video that is playing | Sound | To put words into a prompt |

A program already running as the user can do all that dictation can, so it is not held off.

## Where trust changes

| Boundary | What crosses | What must hold | Rules |
| --- | --- | --- | --- |
| This computer to Anthropic | Words, and the project's context | No audio. Only what `dictate context` shows, over TLS. Nothing in raw mode. | SEC-NET, SEC-MIN, SEC-CLAIM |
| The project's files to each dictation, and to the lexicon scan | Names, comments, and documents | No secret files, no password's value from a manifest, and nothing outside the project | SEC-PATH, SEC-MIN |
| Claude's answer to the window | Text | It is never sent for the user, and holds no control characters | SEC-INJECT |
| A command to the service | One JSON request | Only the user can open the socket | SEC-PARSE |
| The lexicon scan to the project's folder | The lexicon, its draft, and its backup | Nothing outside the project is written | SEC-PATH |
| The service to the programs it starts | The dictated text | Read by nobody else, on a computer with one account. Accepted, see Known gaps. | none yet |
| PyPI and Hugging Face to this computer | The Python packages, and the speech model | Only what was meant to run: the packages by their hashes, and the models our settings name by their exact revision. For the rest, see Known gaps. | SEC-SUPPLY |
| The password dialog, or the terminal, to `dictate key` | A new API key | It is never an argument, printed, or logged, and errors are told in our own words | SEC-SECRET |
| Our files on disk | Key, history, audio | Only the user can read them | SEC-SECRET, SEC-STORE |
| The installer to Claude Code's settings | Two hooks | A backup first, and nothing else changed | SEC-FAIL |

## Known gaps

- **A hostile project can steer the tidying.** Its `CLAUDE.md` goes along as context. The text is never sent for the user, so they read it before Claude does.
- **The key is a file,** not in the desktop's secret store. The service has to read it with nobody there to unlock a store.
- **Another user can see text in the process list.** The preview and the notifications get it as arguments of `kdialog` and `notify-send`, which any user on the computer can read while they run. Accepted for a computer with one account, D-DIC-002. On a shared computer this is a real leak.
- **A speech model of your own choice is not pinned.** Only `small.en`, `large-v3-turbo`, and `distil-large-v3.5` are. Another one is used as Hugging Face has it on the day it is downloaded.
- **The clipboard** can be read by other programs, and Plasma keeps a history of it. The text stays there after a paste unless `DICTATE_RESTORE_CLIPBOARD=1`. An API key that was copied to be pasted into the dialog is in that history too, and the dialog says so.
