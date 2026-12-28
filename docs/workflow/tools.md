<!-- From the freeorbit-workflow kit's docs/workflow/tools.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Tools

Every program the workflow and this project need outside their own lockfiles, why each is here, and what happens without it. To add a tool, add its row in the same change as the code that calls it.

`npx wf tools` reads both tables under [The list](#the-list), says what is missing on this computer, and fails only for a required one.

<!-- wf:local intro -->
<!-- /wf:local intro -->

## The list

Need is `required` for building and checking, `review` for the code review, or `optional`. Runs on is `all`; `unix` for Linux and macOS, where a part of the kit that does not run on Windows needs it; or `linux` for a tool that exists only there.

### The kit's

What the workflow kit's own commands call. A feature the project has off needs none of its tools.

| Tool | What it is for | Need | Runs on | Without it |
| --- | --- | --- | --- | --- |
| `node` | Node 24 or later: every `wf` command. | required | all | Nothing in the kit runs. |
| `git` | The repo.<br>• `wf doc:check` reads its file list, and the hooks and reviews read its history.<br>• `wf review check` needs 2.38 or later with `--base` or after a merge.<br>• On Windows, Git for Windows, whose `sh` runs the project's commands and the hooks. | required | all | The docs check stops. |
| `python3` | Python 3.10 or later: the review ledger and its scans, and their tests. On Windows it is the `py` launcher. | required | all | `wf ledger` and `wf scan` stop. |
| `gh` | Pull requests, squash merges, `wf github`, `wf signoffs` reading a pull request, and it and `wf done chunk` confirming an admin's bypass. | optional | all | Open and merge pull requests on the website. |
| `notify-send` | The ask pages' desktop notices on Linux, and `wf view notify`. macOS uses `terminal-notifier` or `osascript`, and Windows PowerShell. | optional | linux | The page falls back to the browser's notices. |
| `opencode` | The second agent tool, in [ai-tools.md](ai-tools.md). | optional | all | Use Claude Code. |

### This project's

<!-- wf:local list -->
| Tool | What it is for | Need | Runs on | Without it |
| --- | --- | --- | --- | --- |
| `uv` | The check's linter, type checker, and lock, at the versions in `uv.lock`. Dictation itself does not need it. | required | all | `wf check --all` fails at lint, types, and lock. |
<!-- /wf:local list -->

## Missing packages

What an agent does when a program is missing. The person at this computer installs system packages themself. Do not install them.

- **Not allowed:** sudo, a system package manager, npm -g, pip outside a project, cargo install, or a download-and-unpack into a system folder or the home directory. A temporary install under `/tmp` is not a substitute for asking.
- **Allowed:** checking whether a tool exists (`which`, `--version`, `npx wf tools`).
- **Where:** what the project uses, and how to install it on each system, is in [The list](#the-list) and [Installing](#installing).

- **Required.** The task cannot be done without a missing program (a CLI, a library, a browser, a font, a language runtime). Stop.
  - Name what is missing and why, and give the exact install command for this computer's system.
  - If it is not in the system's own packages, say so and give the command for where it comes from.
  - Wait until they say it is installed, then continue.
- **Easier, not required.** The job can be done without it, but a missing dependency would make it clearly easier. Ask if it can be installed, even though the job can proceed without it.
  - Name the package, why it helps, and the install command. Recommend it when the gain is real.
  - If no, continue without it. If yes, wait until it is installed. Do not install it either way.
  - A tool the project keeps gets a row in [The list](#the-list).

<!-- wf:local system -->
<!-- /wf:local system -->

## Installing

<!-- wf:local installing -->
<!-- /wf:local installing -->

## Linux only

The kit's commands below work with more on Linux, and what they do elsewhere. CI runs the tests and `dev/smoke.mjs` on Linux, macOS, and Windows.


<!-- wf:local linux -->
<!-- /wf:local linux -->

<!-- wf:local more -->
<!-- /wf:local more -->
