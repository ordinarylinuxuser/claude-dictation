# Dictation architecture

How dictation is built, for whoever changes it. It records what was there before the workflow, by D-ST-001, and what the chunks change.

## Parts

One Python package, `claude_dictation/`, holds one module per job. Three programs run it.

| Program | Python | Lives | What it does |
| --- | --- | --- | --- |
| `dictate serve`, the service | The environment the installer makes | While the desktop runs | Records, transcribes, tidies, pastes |
| `dictate tray` | The system's, which has GTK | While the desktop runs | Shows the state, and holds the settings |
| `dictate <command>` | The system's, or the environment's for Claude and Whisper | One command | What shortcuts and Claude Code's hooks run |

- **Between them.** Commands and the tray talk to the service over a socket only the user can open: one JSON request, one reply.
- **Imports.** A module loads only the standard library when it is imported. Whisper, `anthropic`, `numpy`, and GTK load where they are used, so a hook stays fast.

## One dictation

```mermaid
sequenceDiagram
  participant key as Shortcut
  participant service as Service
  participant worker as Worker
  participant claude as Anthropic
  participant window as Window
  key->>service: toggle
  service->>service: starts pw-record
  key->>service: toggle, or a pause
  service->>worker: queues the recording
  service->>claude: opens the connection
  worker->>worker: Whisper turns it into text
  worker->>claude: text and project context
  claude-->>worker: the tidied text
  worker->>window: pastes, after the preview if it is on
  worker->>worker: writes the history
```

- **One recording, one worker.** Recordings are queued, and one thread works them off in order. So a slow or failed one never mixes with the next.
- **Nothing slow holds up the rest.** Each request has its own thread, and the service's lock is never held while another program runs. Every program it runs has a time limit, but for the preview.
- **Cancel** is a mark on a dictation, set and read under the lock. The worker looks at it before each step. Once the text is handed over to be pasted, it can no longer be set. Whisper is left to finish, so the words are kept.
- **What was chosen holds.** The mode, the project, and the switches are fixed when a dictation starts.
- **The window** is noted when the recording stops, not when the text is ready.
- **From text on, nothing is lost.** Once there are words, the history gets its row whatever fails after that.

## Settings

Two kinds, each with one owner, `config.py`.

- **`DICTATE_*` settings** are in `~/.config/dictate/env`. `config.py` reads that file for the service, the tray, and every command alike. A variable set for one command wins over the file.
- **Switches** changed while it runs, such as the mode, are one small file each in the state folder. All three programs read them each time. The command, the tray, and the status follow one table, `SWITCHES`.
- **Claude's address** is `DICTATE_API_URL`: https, or a program on this computer. The `ANTHROPIC_BASE_URL` that Claude Code may use does not count here.
- **A wrong value** falls back to the default, and is named in the log. It never stops the service.

## The words

- **A project's files** go through one reader and one writer in `project.py`. They follow no link out of the project or to a secret file, and a file that cannot be read is passed over.
- **Hearing.** Whisper runs here, with the glossary's names as a hint.
- **Names.** Claude gets each glossary name with how it sounds or is written, and not what it is. Told what a name means, it put the name in where nobody said it.
- **Tidying.** One request to Claude per dictation. The prompt says to rewrite, and never to answer.
- **Structure mode.** Claude returns JSON of a fixed shape, and our code lays it out. So the layout does not depend on the model.
- **Claude.** What the tidying and the lexicon scan share, such as the key and the client, is in `claude.py`. Only dictation's own key is used, never Claude Code's. The service remembers which key was refused, and asks about the key when it starts, so the tray can say so.
- **Falling back.** Anything that stops the request gives the words as heard, with the reason.

## Pasting

- **The clipboard** holds the text as Markdown and as HTML at once, through a small C program, `clip/wl-copy-multi`. Plasma's own `wl-copy` offers only one kind.
- **The key press** comes from `ydotool`. `kdotool`, when installed, names the window, so the right paste key is used and the right window gets it.
- **Characters nobody sees** are taken out first. So no text can end a terminal's paste early and run as a command, or tell Claude something the user did not read.
- **Is it there yet?** Each offer to the clipboard carries a mark of its own, so the last dictation is never taken for this one.
- **Without a tool** each step does less rather than fail, and the text ends on the clipboard.

## Tests

The tests run the real package with stand-ins for what is outside: small programs on the `PATH`, and stand-ins for Whisper and Claude. They keep to a folder of their own, so they never touch the user's settings.

The tray's menu is tested for real, on a screen of its own, which needs `Xvfb`.

`ruff` and `mypy` check the code too. Their versions are in `uv.lock`.

No test asks the real Claude. After a change to a prompt or a model, try a few dictations with `dictate clean`.
