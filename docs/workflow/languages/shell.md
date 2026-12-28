<!-- From the freeorbit-workflow kit's docs/languages/shell.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Shell standards

The rules for this project's shell code, in sh, bash, or zsh, beside the generic ones: scripts, the files they source, and the files a shell reads when it starts. Each rule sharpens a rule in [code-standards.md](../code-standards.md) or [performance-standards.md](../performance-standards.md), which it names, and a finding cites the shell rule. It never loosens the rule it sharpens.

A rule about bash or zsh holds only where that shell runs the file.

Each review pass reads only its own section here, and only for the files `review.languages.shell` matches.

## Structure

- **SH-LINT.** Sharpens CS-FMT. The check runs `shellcheck -x` on every sh and bash file, those with no extension too, with no finding left. ShellCheck does not read zsh, so those files get `zsh -n`.
  - A `# shellcheck disable=` names its code, sits on the narrowest command, and says why.
- **SH-DIALECT.** Sharpens CS-NAME. A script's first line names the shell it is written for. One with arrays, `[[ ]]`, or `<( )` says bash or zsh, never `#!/bin/sh`.
  - A sh or bash file that is only sourced has a `# shellcheck shell=` line in place of `#!`, and is not executable.
- **SH-FAIL.** Sharpens CS-ERR. A command whose failure matters stops the script or is handled. The script sets `set -euo pipefail`, or `set -uo pipefail` with `|| fail "..."` after each such command, every `cd` included. In sh, where `pipefail` may be missing, it sets `set -eu`. A `|| true` says why.
  - `set -e` is no check in an `if`, a `while`, or beside `&&` and `||`: a function called there runs on past its failures.
  - A sourced file sets no such option, which would change its caller's shell.
- **SH-MASK.** Sharpens CS-ERR. No failure is hidden by what surrounds it. `local x=$(cmd)` and `export x=$(cmd)` succeed whatever `cmd` does, so the variable is declared first and set after.
  - A pipe into `tee` or `while` needs `pipefail`, or a look at bash's `PIPESTATUS` or zsh's `pipestatus`. A failure inside `< <(cmd)` is lost, unless bash reads it with `wait "$!"`.
  - In bash and most sh, an `exit` in a piped loop leaves only the loop. In zsh it ends the script.
- **SH-STATE.** Sharpens CS-STATE. A bash or zsh function's variables are `local`, and a script's own are set in one place at its top. Standard sh has no `local`: there a function's body is in `( )`, or its variables' names start with the function's.
  - In bash, a variable set in a piped loop is lost after it, so the loop reads from `< <(cmd)` or a file.
- **SH-SOURCE.** Sharpens CS-MOD. A sourced file defines functions and values, and does no work when it is read; a shell's start files are exempt. It is found from the script's own folder, never the current one, and a failed `source` stops the script.
- **SH-USAGE.** Sharpens CS-ERR. An unknown option, or one with its value missing, prints the usage to stderr and exits non-zero before any work. Errors go to stderr, so a caller can read stdout.
- **SH-NEEDS.** Sharpens CS-ERR. A program that not every target machine has is looked for with `command -v` before the work starts, and the message says how to install it.
  - A script that also runs on macOS uses no GNU-only form, such as `sed -i` with no suffix, `stat -c`, or `date -d`.
- **SH-CLEAN.** Sharpens CS-ERR. What a script makes or changes for its own run, such as a temp folder, a lock, a mount, or a terminal mode, it undoes in an `EXIT` trap set as soon as it is made.
  - Bash runs that trap on Ctrl-C and `TERM` too. Zsh and some sh do not, so there it also sets `trap 'exit 130' INT` and `trap 'exit 143' TERM`. A signal's trap that does not exit lets the script go on.
  - In zsh, an `EXIT` trap set in a function runs when that function ends.
- **SH-AGAIN.** Sharpens CS-ERR. A script that sets something up can run again, or after stopping halfway, with the same result: `mkdir -p`, and a look before a line is added to a file. `ln -sfn` puts its link inside a real folder that is in its place, so the script looks for one first.
  - A file that matters is written beside its place, then moved over it.
- **SH-TEST.** Sharpens CS-TEST. The project uses one way to test shell, such as Bats or its own runner. Cases of one shape are one loop over rows that each name what they show.
  - A test runs with a `HOME` and a folder of its own, and stand-ins first on `PATH` for `sudo`, a package manager, or anything that reaches outside. It never touches the real home folder.
  - A `.bats` file starts with `#!/usr/bin/env bats`, and needs none of SH-FAIL's options: Bats fails a test at its first failed command.

## Security

- **SH-QUOTE.** Sharpens SEC-INJECT. Every expansion is quoted: `"$x"`, `"$@"`, `"${list[@]}"`, `"$(cmd)"`. One that must split says so in a comment. A command's arguments are built in an array, never in one string. In zsh, an unquoted empty value still drops out of the arguments.
- **SH-EVAL.** Sharpens SEC-INJECT. Outside text never becomes code: not in `eval`, `sh -c`, `bash -c`, a `trap`, or a command sent over `ssh`. It goes in as an argument, `sh -c 'cmd "$1"' _ "$x"`, or through `printf %q` for `ssh` to a bash or zsh login.
  - Arithmetic runs code too. `$(( x ))`, `[[ $x -eq 1 ]]`, and an array's index, `${list[$i]}`, run a command hidden in the text, so it is checked to be only digits first.
  - Outside text is never a variable's name, as in `read "$x"`, `printf -v "$x"`, or `${!x}`, unless it is one of a fixed list.
  - A prompt that shows a branch or a folder names its variable in single quotes, `PS1='[$branch] '`. In double quotes, a branch's name can run a command. Zsh's `PROMPT` does the same under `promptsubst`.
  - An installed tool's own setup, such as `eval "$(zoxide init zsh)"`, is fine.
- **SH-OPTION.** Sharpens SEC-INJECT. A value from outside goes after `--` where the command takes it, and a glob starts with `./`, so a name such as `-rf` is never read as an option.
  - Where `--` does not do this, as in `find` or for a git revision, a path is made to start with `/` or `./`, and any other value that starts with `-` is refused.
- **SH-PRINT.** Sharpens SEC-INJECT. A value is printed with `printf '%s\n' "$x"`, never `echo "$x"`, and is never the format itself. Control characters are taken out of outside text, a file's name included, before it reaches a terminal.
- **SH-NAMES.** Sharpens SEC-PARSE. File names are read with a NUL between them, as from `find -print0` or `git ls-files -z`, or by a glob, never from `ls` or split on spaces or lines. Lines are read with `while IFS= read -r`.
- **SH-DELETE.** Sharpens SEC-PATH. A path that is deleted, moved over, or changed recursively cannot be empty or lead elsewhere. It uses `"${dir:?}"`, and one built from input is resolved, then checked to be inside its folder.
- **SH-TEMP.** Sharpens SEC-STORE. A temp file, folder, or mount point comes from `mktemp` or `mktemp -d`, never a fixed or guessable name in `/tmp`. A file with private data is made under `umask 077`, not opened to others and then closed with `chmod`.
- **SH-SECRET.** Sharpens SEC-SECRET. A secret is read from the system's secret store when it is needed, such as with `secret-tool` or macOS's `security`, or asked for with `read -rs`.
  - It goes to a command on stdin, never in its arguments, which any local user can read. It is not exported for every later command, and never passes under `set -x`.
- **SH-ROOT.** Sharpens SEC-MIN. `sudo` is on the one command that needs it, not on the whole script.
  - A script root runs, such as a hook, a timer, or a unit, sets its own `PATH`. Only root can write it, all it sources or runs, and every folder above them.
- **SH-LOAD.** Sharpens SEC-TRUST. A sourced file is code. It is one the project or an installed package ships, or one its user wrote on this machine, and only that user or root can write it.
  - A downloaded, restored, or imported file is read as text, key by key, never with `source`, whoever owns it.
- **SH-FETCH.** Sharpens SEC-SUPPLY. No download is piped into a shell. It goes to a file, over https with `curl -fsSL --proto '=https'`, is checked against its hash or signature, and only then runs. A plugin or a cloned tool is pinned to a commit. No `curl -k`.

## Performance

- **SH-FORK.** Sharpens PERF-LOOP. No program starts once per item where one start serves the list, with `xargs -0`, `find -exec ... {} +`, or one `awk`. A `$( )` in a loop is a new process too, but for bash's and zsh's `$(<file)`.
  - A short value already in a variable is changed by the shell itself: `${x##*/}` and `${x%/*}`, for a path with a `/` inside it and none at its end, and in bash and zsh `${x/a/b}` and `[[ =~ ]]`.
  - Text that grows is searched or changed by one `grep`, `sed`, or `awk` over all of it, not line by line in a loop.
- **SH-START.** Sharpens PERF-START. A shell's start file runs only what the first prompt needs. A version manager or a tool's completions load on first use or from a saved file, `compinit` runs once, and nothing waits on the network. What only a person needs is skipped in a shell that is not interactive.
- **SH-WAIT.** Sharpens PERF-BOUND. What can hang has a limit, such as `curl --max-time` or `timeout`. For `ssh`, `ConnectTimeout` covers only the connecting, so it goes with `ServerAliveInterval`, and `timeout` where the remote command can hang.
  - A loop that waits for something sleeps between tries, stops after a set number, and says so.
- **SH-STREAM.** Sharpens PERF-BOUND. Data that grows goes through a pipe or a file, never whole into a variable or an array. A log a script writes on a timer is kept to a size or an age.
- **SH-JOBS.** Sharpens PERF-FLOW. Work in the background has a limit on how much runs at once, such as `xargs -P`, or `wait -n` in bash; zsh has no `wait -n`. A bare `wait` succeeds whatever the jobs did, so each is waited for by its process ID and its status read.

## This project's

Rules this project adds for its shell code. One here never repeats a kit rule's ID.

<!-- wf:local shell -->
<!-- /wf:local shell -->

## Sources

- [ShellCheck](https://www.shellcheck.net/) and [its wiki](https://www.shellcheck.net/wiki/), such as [SC2155](https://github.com/koalaman/shellcheck/wiki/SC2155) on `local` hiding a failure, Google's [Shell Style Guide](https://google.github.io/styleguide/shellguide.html), and [Bats](https://bats-core.readthedocs.io/en/stable/).
- Greg's Wiki on [bash pitfalls](https://mywiki.wooledge.org/BashPitfalls), [what `set -e` misses](https://mywiki.wooledge.org/BashFAQ/105), [reading lines and names](https://mywiki.wooledge.org/BashFAQ/001), [temp files](https://mywiki.wooledge.org/BashFAQ/062), and [traps](https://mywiki.wooledge.org/SignalTrap).
- The [bash manual page](https://man7.org/linux/man-pages/man1/bash.1.html), POSIX on [the shell](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html), zsh on [its start files](https://zsh.sourceforge.io/Doc/Release/Files.html), [traps](https://zsh.sourceforge.io/Doc/Release/Functions.html), and [completion](https://zsh.sourceforge.io/Doc/Release/Completion-System.html), and Vidar Holen on [arithmetic that runs code](https://www.vidarholen.net/contents/blog/?p=716).
