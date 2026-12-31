# Dictation: data model

What dictation keeps, how it is shaped, and what removes it. There is no database: it stores small files, and only our own code reads them.

## At a glance

- **Store.** Plain files, in the places Linux keeps settings, state, and running programs' files.
- **Largest.** The history, at about 2 KB a dictation.
- **Who reads it.** The service, the tray, and the commands. The user reads the history and the glossaries.
- **Sensitive.** The API key, the history, and the audio while it is worked on. Only the user can read them.
- **Deleting.** Dictations leave the history after 90 days. The uninstaller keeps the settings, key, and history, and deletes them with `--purge`.

## Files

| File | What it holds | Kept |
| --- | --- | --- |
| `~/.config/dictate/env` | `DICTATE_*` settings, one a line | Until `--purge` |
| `~/.config/dictate/anthropic_key` | The API key, on one line. The installer or `dictate key` writes it. | Until `--purge`, or a new key replaces it |
| `~/.config/dictate/glossary.md`, `lexicon.md` | Personal names and terms | Until `--purge` |
| `~/.config/dictate/system-prompt.md` | A replacement for the tidying prompt, if the user made one | Until `--purge` |
| `~/.local/state/dictate/history.jsonl` | One dictation a line | Each line for 90 days, or `DICTATE_HISTORY_DAYS`. The service deletes older ones when it starts, and four times a day |
| `~/.local/state/dictate/current-project.json` | The folder and session last used in Claude Code, and when | Replaced with each prompt |
| `~/.local/state/dictate/mode`, `preview`, `autostop`, `tech` | One switch each | Until `--purge` |
| `$XDG_RUNTIME_DIR/dictate.sock` | The service's socket | While the service runs |
| `$XDG_RUNTIME_DIR/dictate-*.wav` | One recording | Until its dictation is done, or the service starts again. With `DICTATE_KEEP_AUDIO=1`, until the computer restarts |
| `$XDG_RUNTIME_DIR/dictate-icons/` | The tray's icons | Until the computer restarts |
| `~/.claude/settings.json.bak-dictate`, `.bak-dictate-uninstall` | Claude Code's settings as they were before the installer or uninstaller changed them. They may hold a token. | Until you delete them, or the next change replaces them |
| `<project>/.claude/dictation.md`, or `.dictation-glossary.md` | A project's names | The project's own |
| `<project>/.claude/dictation-lexicon.md` | A project's terms. A scan puts `.draft` or `.bak` files beside it. | The project's own |

## A history line

| Field | What it is |
| --- | --- |
| `ts` | When, in local time with its offset from UTC. Lines from before 2026-12-28 have no offset. |
| `project`, `mode`, `tech` | Where and how it was dictated |
| `raw` | The words as heard |
| `cleaned` | The tidied text. The words as heard when Claude could not be asked, and then `claude` is null. Null when tidying broke off. |
| `final` | What the user accepted, or null when they cancelled or discarded it, or it failed first |
| `warning`, `error` | What was said to the user, or null |
| `delivery` | `pasted`, `copied`, or null |
| `audio_s`, `stt_s`, `cleanup_s`, `whisper`, `claude` | Lengths, times, and models |

"Paste again" reads only `final`. A line that cannot be read is passed over.

## Sensitive data

| What | Why | How it is kept |
| --- | --- | --- |
| The API key | It spends money | Mode 600. Never in a log, a notification, or `dictate doctor` |
| The history | Everything dictated | Mode 600, in a folder of mode 700, for 90 days |
| The audio | The user's voice | In memory-backed storage only the user can open, deleted when done unless `DICTATE_KEEP_AUDIO=1` |

## Changing it

A new field in the history is added, never renamed, and a reader takes a missing one as null. So there are no migrations.
