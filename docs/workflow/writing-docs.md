<!-- From the freeorbit-workflow kit's docs/workflow/writing-docs.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Doc conventions

How to write the project's docs so later steps can rely on them.

## One topic per file

Put new material in the file that already owns that topic. The index is [docs/README.md](../README.md). Do not append notes to raw research exports under `docs/research/`. Add a new research file, or summarize into an existing one and say what you added.

## What stays in AGENTS.md

A rule stays in full in `AGENTS.md`, not behind a link, when all three hold:

- it applies in any chat;
- nothing loads its detail before the moment it applies, such as a skill or a step that reads the doc;
- missing it costs someone's time or a wrong choice.

The asking rules pass. A rule that a skill or a check brings in at the right moment lives in that skill, inside its numbered steps.

## At a glance

A person reads a doc by skimming. An agent reads it by searching. Both need short, separate pieces.

- **Lead.** The first line under a heading says what the section is for, in one sentence.
- **Short blocks.** A paragraph is three sentences or fewer. A bullet is one idea, about 40 words.
- **Limit.** `npx wf doc:check` fails a paragraph or bullet over 60 words. Code and headings do not count, nor do the logs and research notes `docs.notHeld` lists.
- **Table cells.** A cell over 30 words is split into a short lead and `<br>• ` bullets, each at most 15 words, since a cell holds no real list. `doc:check` fails a longer cell or bullet.
- **Split a long bullet.** Keep the bold name and the rule on the first line. Put each detail in a sub-bullet under it.
- **Tables** hold anything compared across the same columns, such as options, tools, or states.
- **Steps** are a numbered list, one action per step.
- **No repeats.** Link to the file that owns a fact rather than retelling it.

A rule doc or an architecture doc follows this shape:

```markdown
# Title

One sentence: what this file is for, and who reads it.

## Part

One sentence: what this part decides.

- **Name.** The rule or fact, in one sentence.
  - A detail, an exception, or the reason.
```

Some docs predate the limit. `docs.loose` in `.workflow/config.json` lists them, and `npx wf doc:facts growth` counts their long blocks. Take a doc off the list when it is tightened. A new doc is never added to it.

## IDs

Stories use stable IDs that are never reused. Every kind of ID, and how to find one, is in [ids.md](ids.md).

Each area's prefix is in `areas` in `.workflow/config.json`.

<!-- wf:local ids -->
<!-- /wf:local ids -->


If a story is dropped, leave the ID in place with a one-line "Removed" note and the date. Do not renumber.

## Story shape

```markdown
### APP-01. Short name

As a first-time user, I want a short privacy promise, so that I know my mail never leaves this machine unless I send it.

Acceptance:

- Given I launch the app for the first time, the promise is shown before the plugin catalog. Risk: high (privacy)
- The step finishes with AI off.
```

- Role, want, and reason, in that order.
- Acceptance is testable. "Given / when / then" or a plain checklist both work.
- Each acceptance line is a check with an ID by its place: the story's ID, a dot, and the line's number in the list. A test cites the line it proves.
  - Add a new line last, and leave one taken out as `- Removed (<date>).`, so no other line's ID moves.
- `Risk: high (<why>)` at the end of a line marks one about money, privacy, irreversible steps, outside input, evidence, or workspaces, so its test data gets edge cases.
  - A story whose every line is high takes the tag once, on a line of its own before Acceptance. No tag is low.
<!-- wf:local story-rules -->
<!-- /wf:local story-rules -->


## Flows

Flows live in `user-flows.md` for that area, as mermaid flowcharts. Name nodes in camelCase with no spaces. A flow step maps to one or more story IDs. Mention those IDs in the paragraph under the diagram.

## Plan docs

An area may have a plan doc for the work that is not a story: research, rounds of questions with a domain expert, a trial, the architecture. It may have several, one for each piece of such work, such as a move to another host. A chunk may have its own too, or several. Start one from the kit's `features/docs/templates/plan.md`.

- **Only work that is not a story.** A step leaves behind knowledge, a decision, or a tool. What a person can check by using the product is a story, built in the order the build order gives, and never repeated as a step.
- **It ends where the build order takes over.** A phase that would be "build these stories" is left out; a step that unblocks a story names it under Unblocks.
- **The riskiest thing first.** The first phase tries what is most likely to go wrong, for real and small, before the rest is built on it.
- **Its steps have IDs, with or without a board.** `npx wf plan <chunk or path>` prints them, where each stands, and what is wrong in the plan's shape. With `--paste` it prints rows to paste into monday or a sheet.

```markdown
## Phase 1. Understand the documents

Learn what the documents hold before deciding what to build.

| ID | Step | Who | Status | Leaves behind | Unblocks |
| --- | --- | --- | --- | --- | --- |
| W-APP-01 | 1.1 Profile each sample document | Developer | Done | A profile of each | |
| W-APP-02 | 1.2 Get the missing records from the expert | Expert, developer | Waiting on Glen: asked 2026-11-20 | A contract for records | APP-03 |
```

- **A phase.** A `## Phase N. Title` heading, numbered 1, 2, 3 in order, a new one last. Under it a one-sentence lead, then the table. Other `##` sections are the team's and are not read.
- **A step.** `ID`, then `Step`, `Who`, and `Status`. `Leaves behind` and `Unblocks` are optional.
  - `ID` is `W-<prefix>-<nn>`, from `npx wf id next work <area>`, never reused. A step keeps it when renumbered, so its board item keeps the client's replies.
  - `Step` is the step's number under its phase, then what is done.
  - `Unblocks` lists the story IDs the step unblocks, comma-separated.
- **Status.** One of these words, then a comma or colon and anything the client should read, such as `Later: after 1.7`.
  - **Done.** Finished.
  - **Now.** In hand.
  - **Next.** Can start as soon as someone picks it up.
  - **Later.** Waits on an earlier step.
  - **Waiting.** `Waiting on <name>`: waits on a person outside the work, such as the client.
- **What the client reads.** A phase's title and lead, and a step's text, Who, and Status, so none holds an ID, a link, a backtick, or a file path. `Leaves behind` is the team's and may.

### A chunk's plans and runbooks

A chunk has a plan when it does more than build its stories: it changes a live system, moves data, needs someone else's hands, or takes several pull requests. `tracks.plan` says whether `npx wf ready chunk` leaves it out, suggests it, or needs it.

- **Where it is said.** In the chunk's note, `### <chunk>` in its area's file, or in its row's Detail: a `Plan:` line and a `Runbook:` line, each with one doc or several, or one a bullet. `Runbook: none` is fine. They stay there when the chunk is done.
- **Found by name too.** A doc named `ch-12-<words>.md`, or `ch-12-13-<words>.md` for two chunks, is their plan when its first line is `# <Title>: plan`, and their runbook when its name or first line says so.
- **None needed.** `Plan: none, <why>` answers it. A chunk that only builds stories needs no more than that.
- **The stories stay in the build order.** The plan holds the work around them.

```markdown
### CH-12

- Plan: [the move](../../plans/ch-12-move.md)
- Runbook: [cut-over](../../runbooks/ch-12-cut-over.md), [restore](../../runbooks/restore.md)
```

## Runbooks and their runs

A runbook says how to do something to a real system, step by step. Start one from the kit's `features/docs/templates/runbook.md`. Each time someone follows it, a practice too, they add a row under its `## Runs`, in the same pull request. A try of a step no runbook has goes in the plan's own table. Write each run once.

| Column | Says |
| --- | --- |
| Date | The day it was done, as 2026-12-31 |
| Where | `live` for the system customers use, `test` for a dev or staging one, `drill` for a practice |
| Tried | What was done, and the chunk's ID in a runbook several chunks follow |
| What happened | What was seen, with its numbers, such as how long it took |
| Differed | What did not go as written, or `nothing` |

When nobody followed a finished chunk's runbook, write "Not followed" and why under its `## Runs`.

`npx wf doc:check` warns of a row with a cell left blank. It reads only a table with these five columns, so older records in a shape of their own stay as they are.

## Logs

The append-only records live in `docs/log/`. They grow every chunk, so nobody reads one whole, and each keeps a shape that grep can find:

- One entry is one table row, one bullet, or one `### ` section, never spread over loose paragraphs.
- The row or bullet starts with what a search is for: a date, an ID, a chunk number, or a bold short name.
- A section heading is the ID or the symptom, as someone would search for it.
- A script that cuts a log matches a heading as a whole line (`^## Open$`), because `## Open` is also inside `### Open`.
- What is settled moves to its own file, as closed findings and resolved questions do, so the live file stays the size of what is left to do.
- A date in a log or a workflow doc says when something was written, so `npx wf doc:check` fails one after today. Only a question's `Revisit when:` trigger may name a date to come.

`npx wf doc:find` prints an entry by what it starts with, and `npx wf doc:facts` reports a log that has outgrown its line.

## What doc:check holds

Besides the shapes above, `npx wf doc:check` fails what would leave a reader lost.

- **Links.** A link to a file or heading that is not there.
- **The index.** A doc with no row in the docs index; a folder's README with a row covers the files it links.
- **IDs.** A story ID that no story defines, outside code.

## Decisions and open questions

Where each note goes is the table in [AGENTS.md](../../AGENTS.md).

- A decision is a dated row with the reason, under its topic, and `npx wf decision add` writes it.
  - Each file's IDs are `D-<its prefix>-<nnn>`, each once, newest on top by date, then ID.
  - A row in the live file says `active`; `npx wf decision supersede` moves the rest to the closed file, where each says `superseded by <ID>`, `moved to <ID>`, or `reversed`.
  - Decision and Why are each at most `docs.cellWords` words. A doc cites a decision by its ID, never by `decided <date>`, and doc:check fails an ID no file defines.
- An open question is a row in the table under the chunk it blocks, or under "Not tied to a chunk yet". `npx wf question add` gives it the next ID.

```markdown
## CH-03: Risk register

| ID | Question | Needs | From | Story | Raised |
| --- | --- | --- | --- | --- | --- |
| Q-012 | Should risk names match the client's register exactly? | owner | client (monday) | REV-03 | 2026-11-02 |

- **Q-012.** The register spells some names two ways.
```

- **ID.** `Q-NNN`, one counter across the open and resolved logs, never reused.
- **Needs.** The role that answers it, from `roles`, or `client`, which the client's board asks on its story's item. A row under a chunk's heading is an open sign-off for that chunk's branch, and for the branch that raised it, in `npx wf signoffs` until it moves out, except a `client` one, which never holds a merge.
- **From.** Who raised it: a role, `client (<channel>)`, or `team (<channel>)` for a teammate's comment on a board.
- **Story.** The story IDs it touches, work items' IDs such as `W-APP-07`, or `none`. **Raised** is the date.
- **Detail.** The Question cell is one short sentence. More goes in one bullet per ID under the table, `- **Q-012.** ...`, with sub-bullets if needed. A question left for later on an ask page says where: `Asked on the ask page <page>, question <id>.`, which `npx wf ask record` writes and reads, so it records none twice.
- **Revisit.** An untied question blocks nothing, so its detail says when to ask it again: a `Revisit when: ...` line on its bullet or a sub-bullet, or `--revisit "<when>"` on `npx wf question add`. `npx wf doc:facts status` lists each trigger for chunk start and the code review, and names the untied questions with none.
  - A trigger that is a day, `Revisit when: on <YYYY-MM-DD>`, as an ask page's "Ask again" writes it for a question no chunk holds, is noted by `npx wf doc:check` once the day has come.
  - `npx wf question ask <Q-ID> ...` asks open questions again on an ask page, each as it was asked.
- **Answered.** In the same pass, the answer goes in the decisions log, and `npx wf question resolve <ID> "<D-IDs or none: why>"` moves the row to the resolved log with the date, and any answers brought in from a team server with it, under the row. Nothing ticked stays in the open log, and `npx wf doc:check` fails one.
- Do not record a tech stack, a library, or an architecture boundary as a decision before Step 3 of that area.

## Architecture

A library named in these docs is a candidate. It is agreed before it is added in Step 4.

<!-- wf:local area-rules -->
<!-- /wf:local area-rules -->

<!-- wf:local design -->
<!-- /wf:local design -->

## New area folder

A new area gets its stories and flows, its screen list, and a row in the docs index and in the build order's Areas table, with its own file in the build order folder.

<!-- wf:local area-folder -->
<!-- /wf:local area-folder -->
