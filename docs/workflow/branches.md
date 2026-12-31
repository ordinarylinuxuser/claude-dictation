<!-- From the freeorbit-workflow kit's docs/workflow/branches.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Branches

How work reaches `main`: on a named branch, through a pull request, squashed into one commit.

<!-- wf:local releases -->
<!-- /wf:local releases -->


## Rules

- **No direct commits.** Nothing is committed or pushed to `main` or a `release/X.Y` line. A typo fix goes through a branch too.
- **One branch per chunk or task.** A build chunk gets its branch at chunk start, and its pull request at chunk end. Other work, such as a docs change, gets its own.
- **Squash merge.** A pull request lands as one commit on `main`. Its title and body become that commit's subject and body, so they follow the `pull-request` skill.
  - The skill merges with the title and body named, since GitHub's own default keeps the list of commits instead. `npx wf doctor` warns while a merge made on GitHub's page would.
- **Delete on merge.** The branch goes from GitHub and from this computer when its pull request merges.
<!-- wf:local checks -->
<!-- /wf:local checks -->

## Names

A branch is `<scope>/<slug>`, such as `app/chunk-21-scan` or `workflow/branch-rules`.

- **Scope.** The part the work changes most, one of `scopes` in `.workflow/config.json`.
<!-- wf:local scope-notes -->
<!-- /wf:local scope-notes -->

- **Slug.** Lowercase words joined by hyphens, 40 characters or fewer. It starts with the ID when there is one: `chunk-21`, `app-37`, `sec-043`.
- **Release lines.** `release/X.Y`, such as `release/0.2`, is a release line, not work. Release tooling work goes under one of the project's scopes, such as `workflow/release-feed-notes`.
- **Worktrees.** A branch an app or tool named for itself, such as Claude's `claude/…` or an Orca workspace's, is renamed before its first push: `git branch -m <scope>/<slug>`. The push hook refuses it until then and says so. Orca keeps the workspace, which it finds by its folder.
- **A project's own names.** A repository whose tools read its own branch names sets `branches.pattern`, and the hooks hold that instead. `npx wf init --survey` reads the names it already uses.
  - It is a pattern matched whole, with named groups `scope`, `user`, `ref`, and `slug`, such as `^(?<user>[a-z0-9-]+)/(?<ref>\d{9,12})-(?<slug>[a-z0-9-]+)$` for `sam/2929080561-home-page`.
  - A `scope` group must still be one of the scopes, and a `slug` group keeps the slug's rules.

## The flow

1. **Start.** From an up-to-date `main`: `git switch main && git pull --ff-only && git switch -c <scope>/<slug>`.
2. **Commit** on the branch, following the `commit` skill.
3. **Propose the pull request** with the `pull-request` skill, once the project's full check passes. One yes covers the push and opening it.
4. **Merge** on the own yes in chat of whoever holds `decisions.merge`, the owner by default, a second one after the yes to open. The steps are in the `pull-request` skill. They run from the main checkout, because `gh` cannot delete a branch checked out in a worktree.

## On GitHub

What GitHub itself holds depends on the plan, set by `github` in `.workflow/config.json`.

- **Free and private.** No rulesets, so the git hooks and the `pull-request` skill hold the rules above.
- **Hooks.** `npx wf hooks install` writes `.workflow/hooks/pre-commit` and `pre-push`, and points this clone's `core.hooksPath` at them.
  - The project's `prepare` script runs it after each install, and `npx wf tools` says when the hooks are off.
  - They refuse a commit or push to a branch in `branches.protected`, and a push of a branch not named `<scope>/<slug>`, where the scope is one of `scopes` or an area's id, or not named as `branches.pattern` says when it is set.
  - A new area or scope goes in the config before its first branch. Tags push as usual.
  - **A runner the project already uses**, such as `pre-commit`, would stop running once `core.hooksPath` points at the kit. `hooks.chain` names it, `"pre-commit"`, `"lefthook"`, or a folder of hook scripts such as `".husky"`, and the kit's hooks run it after their own check passes, with git's arguments and input. Only the two hooks the kit writes chain.
- **Public, or a paid plan.** GitHub can hold them too: `npx wf github ruleset` prints the ruleset to apply.
- **Files.** `npx wf github sync` writes the pull request template, the issue forms, CODEOWNERS from the people and their roles, the check workflow, the track workflow, and Dependabot, each when its switch is on. `npx wf github check` fails when one drifts.
- **Issue forms.** With `github.issueTemplates` on, a story form and a bug form, each with the areas to pick from, and the chooser's `config.yml`, unless the project wrote its own.
  - The chooser offers no blank issue unless `github.blankIssues` is on.
  - It links Discussions while `github.discussions` is on, and a private security report when `github.public` is. Both need `github.repo`, such as `"owner/name"`.
  - Turn each on in the repository's settings first: Discussions, and Private vulnerability reporting under Security. With reporting off, the security link is a dead page, and a reporter may fall back to a public issue.
- **Labels.** `npx wf github labels` says which labels the repository lacks or holds with another colour or description: the forms' `bug` and `story`, and each of `github.labels`. With `--write` it makes them so, through `gh`, in `github.repo` when it is set. A label the config does not name is left alone.

## The check on a pull request

With `github.checkWorkflow` on, `npx wf github sync` writes `.github/workflows/check.yml`, which runs `github.check.command`, such as `npx wf check`, on each pull request. In CI, `wf check` shows each step's output as it runs, after the step's name, so a step that hangs names itself.

A check that grows splits into groups, which run as parallel jobs:

- **A step's group.** A step in `check.steps` names its group, such as `"group": "web"`. A step with none runs in `rest`, so a new step is never left out, and each step runs in exactly one job.
- **One required check.** A last job named `check` needs every group, and passes only when each did, so the ruleset's one required check stays as it was.
- **Untouched groups skip.** A group whose quick steps all have `paths` waits on a first job that lists the files the pull request changes, and skips before its setup when none match. A docs-only pull request then runs only its groups with no `paths`. `check` counts such a skip as passing, and any other skip as a failure.
  - A change to `.workflow/config.json`, the check workflow, `package.json`, or a lockfile runs every group, and each step with `paths` in it, as `wf check` does on a branch. A moved file counts at both its paths.
- **Node in a job.** The runner has its own Node and npm. A setup line that installs another Node unpacks it into a folder of its own, such as `$RUNNER_TEMP/node`, and adds its `bin` to `$GITHUB_PATH`; one unpacked over `/usr/local` mixes its npm with the runner's, and `npx` then fails.
- **A group's own setup.** `github.check.groups.<name>` holds `setup`, shell steps only that job runs; `apt`, system packages that job installs, with no service restarts after; and `timeout`, in minutes.
  - `aptCache: true` keeps the downloaded packages, keyed on the runner's image and the list. It saves only the download, and a pull request's cache serves only that pull request, so it pays only for large packages pushed to often, or with a build cache, below, when the base branch saves it too.
  - `cache: ["cargo"]` keeps the group's Rust build with `Swatinem/rust-cache`, after its packages and setup, before its steps: the crates' downloads and the dependencies' builds, not the workspace's own, nor what setup put in `~/.cargo/bin`. Each group's job keys its own, so clippy's build and the tests' do not overwrite each other.
  - It is for a Cargo workspace at the project's root, which sync checks.
  - With a cache in any group, the workflow also runs on each push to `design.base`, runs every group and each quick step in it, `paths` or not, and saves the caches; a pull request only reads them. No push to the base cancels another's run.
  - Every merge then runs the check once more on the base branch, which checks the merged code and costs Actions minutes on a private repository.
- **Time limits and pushes.** With groups, each job stops after `github.check.timeout` minutes, 20 by default, and a newer push to a pull request cancels the run still going. A job reads history only when a step in its group has `paths`: the pull request's merge commit and its base, which is what `wf check` compares on a pull request.
- **What the kit refuses.** A group of only slow steps, which `npx wf check` would leave out after installing its setup; a setting a group does not take; and a command or setup line of more than one line.
- **Choosing groups.** `npx wf check --list-groups` names each group with its steps and how long they took last. A group of about the same length as the others, and one for each toolchain, keeps the slowest job short.
- **A database for a step.** A step can start PostgreSQL with `docker compose` on GitHub's runners. Inside a job `container:`, its paths and network differ from the runner's, so the kit runs no job in a container.
- **A stuck test.** Give each test runner its own limit, so one stuck test fails by name inside its step: `node --test --test-timeout=<ms>`, Vitest's or Jest's `testTimeout`, pytest-timeout's `--timeout`, nextest's `slow-timeout` with `terminate-after`, and Playwright's `timeout`. `cargo test` has none.

## The pull request's track

A pull request's body starts with its track, so `main`'s history tells which chunk each pull request built:

- `Track: chunk CH-12`, or `Track: chunk CH-12, CH-15` for a change to both;
- `Track: chunk CH-12 (follow-up)` for a fix to a chunk already done, started with `npx wf ready chunk CH-12 --follow-up` and checked with `npx wf done chunk CH-12 --follow-up`, which leave its row in the done list; in a list, each chunk already done carries its own, such as `Track: chunk CH-12 (follow-up), CH-15`;
- `Track: quick`, or `Track: area GM` by an area's id or prefix.

`npx wf github track` checks the line: one of the forms, an area in the config, or chunks the build order or done list has, a follow-up's all done. `npx wf signoffs` checks it before a merge too.

- **On GitHub.** With `github.prTemplate` and `github.checkWorkflow` on, `npx wf github sync` writes `.github/workflows/track.yml`, which runs it when a pull request opens, its body is edited, it is pushed to, or it reopens. `npx wf github ruleset` requires its `track` job beside `check`.
- **The kit alone.** It installs the kit at the commit the lockfile holds, never a tag, which can be moved, and not the project's packages, so it takes seconds.
- **After each kit upgrade**, run `npx wf github sync`, so it installs the new commit; `npx wf doctor` fails while it is behind.
- **A bot's pull request**, such as Dependabot's, has no template to follow, and skips the job.

`npx wf doctor` warns when a project wrote its own `check.yml` while `github.checkWorkflow` is off, and fails when the kit's has drifted from the config. Why it works this way, and what was weighed, is in the kit's `docs/features/check-groups.md`.

The append-only logs carry `merge=union` in `.gitattributes`, from `docs.union`, so rows added on two branches both land. GitHub's own merge ignores it, so a pull request behind `main` shows a conflict there; the `pull-request` skill brings the base in locally, which resolves the rows.

With `review.gates.pr` on it does so by a merge, since a rebase leaves the review's commit behind; with it off, by a rebase.

A question that waits on someone who holds a role is one of these:

- a row under its chunk's heading in the open questions log, with the role in Needs, until it is resolved and moved out; a row under another chunk waits on that chunk's merge, not this one's;
- a `- [ ] needs <role>: <question>` line under Needs an answer in the pull request body, ticked once answered, as for an answer given in their place while they were away.

A chunk's pull request body also lists the questions its branch logged, under Questions asked in this chunk: `npx wf question table` prints them, each with its answer and decision IDs: those it logged, answered, or brought back under its chunk, read from the questions logs.

`npx wf signoffs` lists the open ones, and no merge is proposed while any are.

- **What holds the merge:** a question the branch raised, as a row the base branch did not have where they parted, and a question under the branch's chunk, the one named with `--chunk <id>`, which `wf done chunk` passes.
- **Another chunk's questions**, raised before the branch, are listed, and hold no merge here: they hold their own chunk's.
- **With no base branch to compare and no chunk named**, every chunk's questions count, and it says why.

A repository admin may merge past open chunk questions, with the owner's yes and a reason: `npx wf signoffs --bypass "<reason>"` adds `- [x] bypassed by @handle on <date>: <reason> (Q-012)` to the pull request's body, which the squash keeps on `main`.

- The line covers only the Q-IDs it names, so a question raised after it blocks again.
- It counts only while its handle is one of `people` and `gh` confirms that person is an admin now. A line naming anyone else, or a run with no `gh` or sign-in, does not count.

A branch that needs work from another unmerged branch starts from that branch. After the first one merges, move it onto `main` with `git rebase --onto main <first branch>`, because the squash left the first branch's commits behind.

<!-- wf:local enforcement -->
<!-- /wf:local enforcement -->
