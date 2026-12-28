<!-- From the freeorbit-workflow kit's docs/workflow/ai-tools.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Claude Code and OpenCode

Claude Code and OpenCode use the same project instructions, skills, and agent prompts. Both stay configured all the time; there is no mode switch and no need to rewrite files when changing tools.

## Source and adapters

| What | Canonical source | Compatibility layer |
| --- | --- | --- |
| Project instructions | `AGENTS.md` | `CLAUDE.md` imports it with `@AGENTS.md`. OpenCode discovers it directly. |
| Skills and supporting scripts | The kit's `wf` plugin, and `.claude/skills/` for the project's own | Claude Code loads the kit as one plugin, `wf`, and `.claude/skills/` directly. OpenCode reads both through the `skills` paths in `opencode.json`. Do not copy skills to `.opencode/skills/`. |
| Subagents | The kit's `wf` plugin, and `.claude/agents/` for the project's own | `npx wf ai:sync` generates native OpenCode agents in `.opencode/agents/` from both. |
| Slash commands | A skill with `disable-model-invocation: true` | `npx wf ai:sync` generates a wrapper in `.opencode/commands/` that loads it. |
| Codex skills | The kit's `wf` plugin | With `codex` in `ai.tools`, `npx wf ai:sync` writes a stub per kit skill in `.agents/skills/`, naming the kit's own file. The project's own skills there stay. |
| Settings, permissions, hooks, and model providers | Tool-specific configuration | Keep these native; their schemas and behavior are not interchangeable. |
| Current task handoff | Written from the current conversation | `.cache/agent-handoff.md` is local and gitignored. |

The generated files under `.opencode/agents/` are committed so a fresh checkout or worktree works without a setup step. Never edit them directly. After changing a canonical agent, run:

```sh
npx wf ai:sync
npx wf ai:check
```

Codex's stubs are committed the same way, and only for a team with `codex` in `ai.tools`. Codex reads `AGENTS.md` directly.

`ai:sync` is the kit's `wf ai:sync`. It also removes a generated file whose source is gone, and stops on a hand-written file it would replace. It refuses an agent defined both in `.claude/agents/` and in the kit, because Claude Code would quietly prefer the project copy. `ai:check` fails on any of these without writing.

OpenCode runs no hooks, so the kit's guard does not run there. In Claude Code it holds each blind agent to the files, folders, and commands it may use; in OpenCode an agent's prompt and its tool list are its limits, with the secret deny rules. SECURITY.md says so.

Generated agents deny every action they do not list, and OpenCode applies the last matching rule. So the adapter repeats OpenCode's `.env` read rules after the read allow, and an agent cannot read outside the repo. A workflow that hands an agent files writes them inside the repo, such as `.cache/review-scan/` for the review scanners.

Canonical agents use `name`, `description`, `model: inherit`, and a comma-separated `tools` list. The generator requires the filename and `name` to match. It rejects unknown frontmatter fields, fixed models, and unmapped tools rather than silently dropping behavior. A new field or tool needs an explicit mapping in the kit's `features/setup/lib/ai.mjs`.

## The workflow kit

The workflow comes from the `freeorbit-workflow` kit, a public MIT repo installed as a dev dependency pinned to a tag.

| Who | Gets the kit from |
| --- | --- |
| `pnpm` scripts, git hooks, CI | `node_modules/freeorbit-workflow`, through the `wf` command |
| Claude Code | The kit's `wf` plugin, from the marketplace in the committed `.claude/settings.json`, at the same tag |
| OpenCode | The `skills` path in the committed `opencode.json` |

- **Settings.** `.workflow/config.json` holds the project's paths, areas, scopes, loose docs, scans, and extensions. `npx wf config` prints every setting over the kit's defaults, and [config.md](config.md) says what each does and why.
- **Changing one.** Use `npx wf config set <key> <value>`, not a hand edit: say what its dry run shows, and add `--write` once the person agrees. It works on a config the kit refuses to load too.
- **Workflow docs.** Each doc in `docs/workflow/` that starts with a "From the freeorbit-workflow kit" line is written by `npx wf docs sync`. The project's own parts sit between a `wf:local` pair and are edited in place; the rest changes in the kit. `doc:check` fails an edit outside the parts.
- **Who decides.** The block in `AGENTS.md` is written from `people` and `decisions` in `.workflow/config.json`. After changing either, run `npx wf roles --write`; `doc:check` fails a stale block.
<!-- wf:local ci -->
<!-- /wf:local ci -->
- **A new version** is a new tag in the kit. Change the tag in `package.json` and `.claude/settings.json` together, then run `pnpm install`.
  - Claude Code keeps the old version until the marketplace is added again at the new tag: `claude plugin marketplace add "freeorbit/freeorbit-workflow#<tag>" --scope project`, then `claude plugin update wf@freeorbit-workflow --scope project`.
  - Then run `npx wf doctor`. It reads the plugin Claude Code installed for this project, and names it when it is missing or at another version, with the command that fixes it.

## Skills and commands

Keep skill instructions portable. Both tools load `name`, `description`, and `disable-model-invocation`; Claude-specific frontmatter or behavior needs an explicit compatibility check before it is relied on.

Claude Code exposes a project skill as `/<skill-name>`. OpenCode can load it with `@<skill-id>`, the ID OpenCode derives from the path (the folder name for `.claude/skills/<name>/SKILL.md`). `wf ai:sync` writes an OpenCode slash command for each skill that has `disable-model-invocation`, or whose description says it is run as `/<its name>`:

- `/handoff` writes a handoff, and `/handoff-resume` resumes one. The longer name avoids replacing either tool's built-in session-resume command.
- `/release`, `/workflow-init`, `/board-feedback`, and `/e2e-test` run only by hand: each skill has `disable-model-invocation`, so the command is the way in.
- `/workflow-doctor` checks a project's set-up; the model may also run it after a kit upgrade.

Other skills do not need command wrappers.

## Harnesses

Claude Code runs the same plugins, skills, and hooks wherever it runs: in a terminal, in Claude's desktop app, or in an agent IDE such as Orca, which runs the `claude` CLI in its own terminals and worktrees.

- **Ask pages** open with `npx wf ask open <id>`, where the person looks: the desktop app's browser pane, a tab of Orca's browser for the worktree, or the system's browser. `ask.open` forces one, or `print` opens none, not even the pane: the agent gives the person the address.
  - A person sets `ask.open`, `ask.notify`, and `ask.remind` for themself, where the project leaves them out, in `~/.config/freeorbit-workflow/config.json`.
- **Waiting.** In Orca, an agent waiting on an ask page also puts the unread dot on its workspace.
- **Branches.** A branch the harness named, such as `claude/…` or an Orca workspace's, is renamed to `<scope>/<slug>` before its first push; the push hook says so.

## Model routing

Canonical agents inherit the active model, so switching tools does not leave a Claude model ID in OpenCode or an OpenCode provider ID in Claude Code. When a workflow requires a particular or different model, keep that choice at the native invocation point.

For a review, the models for each tool are in `review.models`, as step 2 of the `code-review-ledger` skill says.

## Switch mid-task

In the tool that has the current conversation, run:

```text
/handoff
```

This replaces `.cache/agent-handoff.md` with a concise snapshot of the objective, decisions, changed files, checks, repository state, and exact next action. It contains no full transcript and must not contain secrets or real personal data.

In the other tool, run:

```text
/handoff-resume
```

The new agent verifies the summary against the current branch, HEAD, status, and relevant files, reports any drift, and continues the next action. The handoff stays in place until the next `/handoff`; it is not committed or automatically updated.
