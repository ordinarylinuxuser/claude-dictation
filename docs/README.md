# claude-dictation docs

Push-to-talk dictation for Claude Code on KDE Plasma. Local Whisper turns speech into text, Claude cleans it up into the prompt that was meant, using the project's glossary and `CLAUDE.md`, and it is pasted into Claude. How to install and use it is in the [README](../README.md).

## Status

Where each area stands is in [log/build-order.md](log/build-order.md). `npx wf doc:facts` prints it.

## Words we use

<!-- wf:index words -->
| Word | Meaning |
| --- | --- |
| Area | One part of the product with its own stories, such as the app or a plugin. Each area goes through the four steps on its own. |
| Step | One of the four steps: stories and flows, frames, architecture, implementation. |
| Story | One thing a user wants, with an ID of its area's prefix and a number, and acceptance lines that are the test. |
| Chunk | One small piece of the build in Step 4: a few whole stories, built, tested, reviewed, and committed together, with an id such as CH-01, a title, and a role. |
| Track | How much ceremony a change gets: quick, chunk, or area, from `wf ready` and `wf done`. |
<!-- /wf:index words -->

## Workflow

The workflow kit's docs, synced by `npx wf docs sync`:

<!-- wf:index workflow -->
| Doc | What it holds |
| --- | --- |
| [workflow/ai-tools.md](workflow/ai-tools.md) | Shared Claude Code and OpenCode instructions, skills, generated agents, command adapters, and local handoffs. |
| [workflow/asking.md](workflow/asking.md) | When an agent asks the role that owns a choice before making it, when it does not, and how it asks. |
| [workflow/branches.md](workflow/branches.md) | Branch names, pull requests, squash merges, and the hooks that keep work off the base branch. |
| [workflow/build-order.md](workflow/build-order.md) | How an area's build order is made and kept: chunks, the rules for their order, and each status word. |
| [workflow/code-standards.md](workflow/code-standards.md) | The rules code is written and reviewed against, and the severity scale. It grows only by findings the reviewer accepts. |
| [workflow/data-standards.md](workflow/data-standards.md) | The data rules for schemas, migrations, and data models: names, keys, types, integrity, lifecycle, and the project's own database's conventions. |
| [workflow/efficiency.md](workflow/efficiency.md) | The efficiency hypothesis and how it is tested. |
| [workflow/four-steps.md](workflow/four-steps.md) | The four steps for each area, the tracks, chunk start and end, and the check of stories against frames. |
| [workflow/ids.md](workflow/ids.md) | Every ID the workflow makes, its pattern, and where it is defined; npx wf id finds one. |
| [workflow/overview.md](workflow/overview.md) | How the plugin and its features, the wf command, the docs, GitHub, the app, and the client board fit together, with diagrams. Start here. |
| [workflow/performance-standards.md](workflow/performance-standards.md) | The performance rules for hot paths: work and data, databases, calls to other services, screens, and shipping, with their sources. |
| [workflow/tools.md](workflow/tools.md) | Every outside program the workflow and the project need, why, what breaks without it, and what an agent does when one is missing. |
| [workflow/writing-docs.md](workflow/writing-docs.md) | Story and flow formats, IDs, table cells, and the files a new area gets. |
| [workflow/config.md](workflow/config.md) | Every setting in .workflow/config.json: what it does, its default, and why. Generated from the kit. |
| [workflow/languages/python.md](workflow/languages/python.md) | Python standards: the rules that sharpen the generic ones, for the files review.languages names. |
| [workflow/languages/shell.md](workflow/languages/shell.md) | Shell standards: the rules that sharpen the generic ones, for the files review.languages names. |
<!-- /wf:index workflow -->

## Logs

Append-only records that grow every chunk. Never read one whole: `npx wf doc:find <ID, date, or heading>` prints just that entry.

<!-- wf:index logs -->
| Doc | What it holds |
| --- | --- |
| [log/build-order.md](log/build-order.md) | Each area's step status, and the chunks not finished yet, by where they stand. |
| [log/build-order/dictation.md](log/build-order/dictation.md) | The dictation area's chunk notes: what a chunk row holds that its row has no room for. |
| [log/open-questions.md](log/open-questions.md) | Every question not settled yet, under the chunk it blocks. |
| [log/questions-resolved.md](log/questions-resolved.md) | Open questions that are settled, with the date, so the reason behind a chunk is not lost. |
| [log/chunks-done.md](log/chunks-done.md) | Every finished chunk, with what it delivered. |
| [log/troubleshooting.md](log/troubleshooting.md) | Every issue that took real debugging, with the symptom, cause, and fix. Search it before debugging a symptom. |
| [log/efficiency-log.md](log/efficiency-log.md) | Real wasted effort, who corrected it, the change made, and whether it held. |
| [log/decisions/dictation.md](log/decisions/dictation.md) | Decisions for the dictation area, `D-DIC-`, newest on top. |
| [log/decisions/stack.md](log/decisions/stack.md) | Decisions about stack, `D-ST-`, newest on top. Superseded ones are in `log/decisions-closed/`. |
| [log/decisions/design.md](log/decisions/design.md) | Decisions about design, `D-DS-`, newest on top. Superseded ones are in `log/decisions-closed/`. |
| [log/decisions/workflow.md](log/decisions/workflow.md) | Decisions about workflow, `D-WF-`, newest on top. Superseded ones are in `log/decisions-closed/`. |
<!-- /wf:index logs -->

The code review's ledger, `log/review/`, is on the owner's computer only: it lists open weaknesses, and this repo is public.

## Areas

| Doc | What it holds |
| --- | --- |
| [dictation/user-stories.md](dictation/user-stories.md) | The dictation area's stories. |
| [dictation/user-flows.md](dictation/user-flows.md) | The dictation area's flows. |
| [dictation/architecture.md](dictation/architecture.md) | How dictation is built: its three programs, one dictation from key to paste, and its settings. |
| [dictation/data-model.md](dictation/data-model.md) | The files dictation keeps, who can read them, and what removes them. |
| [dictation/threat-model.md](dictation/threat-model.md) | What is protected, who could attack it, and where trust changes. |
| [dictation/hot-paths.md](dictation/hot-paths.md) | Where the product spends its time, how large its data gets, and each hot path's budget. |

## Adding something

A new doc gets a row here. A new area gets an entry in `areas` in `.workflow/config.json`, its folder, a row in the build order's Areas table, and its own file beside the build order.
