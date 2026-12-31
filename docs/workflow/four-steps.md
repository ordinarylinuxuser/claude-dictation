<!-- From the freeorbit-workflow kit's docs/workflow/four-steps.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Four steps

The project is built in four steps, and each area goes through them on its own. The areas are listed in `areas` in `.workflow/config.json`. Finish a step before starting the next one for that area.

<!-- wf:local areas -->
<!-- /wf:local areas -->

## The four steps

### Step 1. User stories and flows

Who the user is, what they are trying to finish, and the path they take. Written as stories with acceptance criteria and as mermaid flows. No screens yet, and no tech stack.


### Step 2. Design frames

Screens and interaction for the stories from Step 1, drawn as frames that the designer reviews. Design follows the stories. It does not invent a new journey.

<!-- wf:local step-2 -->
<!-- /wf:local step-2 -->

### Step 3. Architecture

Where code lives, how the parts talk, and the tech stack. Open questions from Step 1 get answered here, or get an explicit "still open" with a reason.

- When Step 3 picks the stack, set `app.kind` to `tauri` or `web`, and `features.app` to on if it is off, as `npx wf features` shows, so the app driver and its skills come on.
- Step 3 ends by adding the area's chunks to [build-order.md](../log/build-order.md), following [Making or updating an area's order](build-order.md#making-or-updating-an-areas-order).
- It lists each outside thing the stories need, such as a server, a model, a sign-in, a file picker, or another computer, and the chunk whose stand-in lets a scenario reach those screens.

Each area also designs its data in Step 3, before any chunk builds it, in its own `data-model.md` from the kit's `features/docs/templates/data-model.md`, beside `architecture.md`.

- **What it holds.** Where the data lives, the entities and how they relate, each table's fields, keys, and constraints, the index each hot path's query needs, which fields are sensitive, how long rows are kept and what a delete takes with it, and how migrations run.
- **A design, not the SQL.** The area's first build chunk writes the schema and its migrations from it, and the code review checks them against it, by CS-DATA in [code-standards.md](code-standards.md).
- **If it stores nothing,** the file says so in one line, with why.
- **Its conventions.** The model follows [data-standards.md](data-standards.md). When the area picks a store the project has not used yet, its engine, such as `postgres` or `sqlite`, is added to `review.dataEngines` and `npx wf docs sync` writes its conventions there. The project's part of that doc sets table names to singular or plural.
- **Its languages.** When the area picks its stack, each language its code is in, with the globs of its files, is set in `review.languages`, as `npx wf docs languages` suggests, and `npx wf docs sync` writes each one's rubric.
- **At a glance.** The model starts with At a glance, splits its tables into parts with a small diagram each, and keeps one-row tables under one `### Single rows` per part. `doc:check` warns when the first section is another, a diagram is too large, or one file holds too many tables.
- **Reviewed with the architecture.** The agent drafts it from the stories, the architecture, the threat model, and the hot-paths doc, and the owner reviews it with the rest of the step. A choice of store, or of what is kept and for how long, is asked with the rest of the step's questions.
- `npx wf doc:check` fails while an area is past Step 3 and its `data-model.md` is missing or still the template. An area whose Architecture step is dated before 2026-11-21, when the kit added this, or not dated, is warned instead.

The first area to finish Step 3 also drafts the threat model, from the kit's `features/review/templates/threat-model.md`, into the file `review.threatModel` names.

- It says what is protected, who could attack it, and each boundary where trust changes.
- The agent drafts it from the architecture and the stories, and the owner reviews it with the rest of the step.
- A later area adds its own assets and boundaries.
- `npx wf doc:check` fails while an area is past Step 3 and the threat model is missing or still the template.

It drafts the hot-paths doc beside it, from the kit's `features/review/templates/hot-paths.md`, into the file `review.hotPaths` names.

- It says what the person waits for and each budget, how large the data gets, and each hot path with its files.
- The agent drafts it from the architecture and the stories, and the owner reviews it with the threat model.
- A later area adds its own paths.
- With `review.hotPaths` set, `npx wf doc:check` fails while an area is past Step 3 and that doc is missing or still the template. `wf init` sets it; a project without it has no hot-paths check.

<!-- wf:local step-3 -->
<!-- /wf:local step-3 -->

### Step 4. Implementation

Build what Step 2 and Step 3 describe, in the order from [build-order.md](../log/build-order.md). Stories are the acceptance check. Each chunk opens with the [chunk-start check](#chunk-start), and checks the stories against the frames again while it builds.

## Per area

Each area repeats the four steps on its own. An area is not started at Step 3 because another area reached Step 3; it has its own Step 1.

<!-- wf:local per-area -->
<!-- /wf:local per-area -->

## Steps can be revisited

The frames are a first pass. They are simpler than the product will be, and they change as the requirements and the understanding grow.

Step 2 can be reopened after Step 3 or Step 4. A return to Step 2 is followed by updating Step 3 and Step 4 for what changed. The old frames and the old architecture are not final.

The same loop applies to each area on its own. Revising one area does not reopen another area's steps.

A story added to an area past its Step 3 gets a chunk row in the same pass, as in [the build order](build-order.md#making-or-updating-an-areas-order). It does not wait for the next chunk start.

When a frame, story, or architecture note changes, update the matching doc in the same pass: the area's screen list, the frames doc if the file layout changes, and the decisions log (`wf decision add`) only when something is actually agreed.

<!-- wf:local revisit -->
<!-- /wf:local revisit -->

## Tracks

Each change takes one of three tracks, so the ceremony fits its size.

- `npx wf ready <track> [chunk]` runs the scripted checks before work starts, and `npx wf done <track> [chunk]` before the pull request. Each check prints OK, FAIL, or SKIP, and a bypassed full check BYPASS.
- Each ASK line is a judgement the agent answers itself, and raises with the owner when the answer is no.

| Track | For | Steps |
| --- | --- | --- |
| Quick | A fix to docs, tools, or the workflow's own files | A branch, the change, the project's quick check (`tracks.check`), and a pull request.<br>• No chunk start or end, code review, or screen check |
| Chunk | A few whole stories in one area past Step 3 | Chunk start, the build, and chunk end, below |
| Area | A new area, or one going back to Step 1 | The four steps, above, then each of its chunks on the chunk track |

- A quick change stays within `tracks.quickPaths`, and outside `tracks.notQuick`, such as a test-data spec. One that reaches app code, a story, or a screen is a chunk, and `wf done quick` fails on it. A frame under `docs/` is a quick path, so redraw one on the chunk it belongs to.
- The chunk track's done list runs the project's full check (`tracks.fullCheck`). It checks that no sign-off is open and, with the review and the screen check on, that the ledger covers HEAD and the screen gate passes.
- When a track is in doubt, take the larger one. A chunk that turns out small costs a review, and a quick change that was really a chunk skips one.

<!-- wf:local tracks -->
<!-- /wf:local tracks -->

## Chunk start

Before anything in a chunk is built, run `npx wf doc:facts status` for where things stand, and start the chunk's branch, as in [branches.md](branches.md).

When the person has not named the chunk, ask which on the choice page, `npx wf choose chunk | npx wf ask page -`. It lists each chunk that can start, any in progress, and a quick fix, each with its `wf ready` command.

A chunk split into lanes runs chunk start and end once per lane, as in [build-order.md](build-order.md#lanes). Then, in order:

- Check the stories against the frames, below.
- Put any story added or changed since the last chunk start into the [build order](build-order.md#making-or-updating-an-areas-order): an existing chunk or a new row. Move this chunk's row to In progress.
- If the chunk builds on an outside service, make one real call first and read that service's rules for clients. A stand-in proves only what it was told. The chunk that first uses an outside thing also builds its stand-in, so a scenario can reach the screens behind it. A test-only stub is not enough.
- Read the status's `Revisit` lines. Each untied question whose trigger may now hold goes to its role in the questions below, and one that holds moves under this chunk's heading. Give a trigger to each question under `No revisit trigger`, or ask its role for one.

- Decide whether the chunk needs a plan, by `tracks.plan`, as in [A chunk's plans and runbooks](writing-docs.md#a-chunks-plans-and-runbooks). When its work goes beyond its stories, offer the owner a short one with the questions below; they may skip it. If they do, or the chunk only builds its stories, write `Plan: none, <why>` in its note.

<!-- wf:local chunk-start -->
<!-- /wf:local chunk-start -->

- Before building a guard, a check, a tool, or test data to make a check easier, say what it protects, what it costs, and what would show it is not worth keeping. Put it to the owner with the questions below.
- Ask once, in one set of questions, each to the role that owns it: each drift with its suggested fix, each change to the build order, and each question the steps above raised. Work that depends on none of the answers can go on.
  - On an ask page, that is a `batch` page by role, with the order as a `rank` question. The open questions whose trigger holds go on a `triage` page, and a plan to approve on a `plan` page.
- Last, run `npx wf ready chunk <this>`. Fix each FAIL and answer each ASK before anything is built.

## Chunk end

Before the commit proposal, in this order. The parts below say how.

1. Run the project's full check, `tracks.fullCheck`.
2. Run the `code-review-ledger` skill in diff mode, and fix the findings the reviewer accepts. With `review.gates.commit` on, commit the chunk's code with the `commit` skill instead: its review is this one.
3. Move the chunk's row, and give the owner each `walk` line to sign off, as below.
4. Run `npx wf done chunk <chunk>`. Fix each FAIL and answer each ASK. It runs the full check again as the gate, but not a step with `paths` that passed above with the same inputs. It also checks that the migrations build each data model the chunk's datamodel pages approved (`npx wf ask model-check --chunk <chunk>`).
   - When the full check fails only for tests that can run nowhere but CI, and they passed there, a repository admin may bypass it: `npx wf done chunk <chunk> --bypass-full-check "<reason>"`. In a solo project, the one person may.
   - The reason names the tests and the CI run they passed in. Every other check still holds, and the chunk's proof file keeps who, when, and why.
   - Never bypass on your own: only when the owner asks, or says yes to it and gives the reason in chat.
5. Run `npx wf evidence --chunk <chunk>`, as in [The evidence](#the-evidence), and put right what it says is missing.
6. Commit with the `commit` skill, then propose the pull request with the `pull-request` skill.

### The code review

The `code-review-ledger` skill runs in diff mode.

- The reviewer picks a deep or light run, or defers it to a later run, which then reviews every deferred chunk at once. A light run is logged in the ledger, and the next deep run covers it.
- It runs the scans and the read-only `code-reviewer` agent, writes its findings to the pull request's own file of the review ledger, which `npx wf ledger summary` puts in one page with the rest, and asks the reviewer once to accept, defer, or reject each new one.
- The rubrics are [code-standards.md](code-standards.md), [data-standards.md](data-standards.md), and [performance-standards.md](performance-standards.md). The reviewer can also ask for a full review at any time.
- `review.gates.chunk` `"light"` or `"deep"` asks the chunk end for that run or a deeper one, with no deferral. With `review.gates.commit` on, the `commit` skill reviews each code commit too.
- With `review.gates.pr` on, every pull request's head needs a run, a deep one for `"deep"`, on any track; CI's review job checks it with `npx wf review check`.
  - Commit the code before the run, so the run names it. After it, only the ledger and what the review leaves out, such as the done list, may change before the push; a lockfile or other file `review.depFiles` names needs a new run.



### The evidence

`npx wf evidence --chunk <chunk>` puts everything that shows the chunk works on one page, `.cache/evidence/<chunk>.md`, with what is still missing at the top. It has the chunk's checks, runs of the real thing, code review, screens, plans, pull requests, and questions, with links to the records.

- **Show its top to the owner** with the pull request: what each part says, and what is missing, in the words it prints.
- **It is built new each time** and never committed, so run it again after a change, or for a chunk done long ago. A chunk in lanes gets a page for each lane, and one over them all.
- **It is no gate.** It names what the repository does not show. A run on a live system often comes after the merge, so write it up then, and run this again.

<!-- wf:local chunk-end -->
<!-- /wf:local chunk-end -->

### The row, the sign-off, and the pull request

Move the chunk's row in [build-order.md](../log/build-order.md#chunks): to Waiting if something about the chunk is left to check, or to [chunks-done.md](../log/chunks-done.md) if not.

- A row moved to the done list gets a Detail of only the date it was built and its pull request, such as `Built 2026-11-26, #297`, and any `Plan:` and `Runbook:` pieces, each a `<br>•` bullet. Its note in the area's file shrinks to one line, and keeps its `Plan:` and `Runbook:` lines.
- It also gets its "For the client" sentence: what the client can now do, in plain words, with no ids, such as "You can sign in with your work email and password." The client's board posts it when the chunk's stories are built.
- When the owner checks what is left by hand, ask on a `signoff` page, one check for each `walk` line the trace lists, by its ID, so each is done or objected to with a note.
  - A low-risk line with a `walk` row is on it too. The low-risk lines with no test and no row get one line of text with their count, and no check each.
  - Give the page the chunk, as `chunk`, and each check the line's ID, as `id`. `npx wf ask record` then keeps each walk in the chunk's proof file, under `npx wf config logs.proof`: the verdict, who walked it, when, and the note. The line's By still becomes `walked <chunk>` by hand.
- Once every check of `npx wf done chunk` passes, it writes the chunk's part of that proof file: how each acceptance line and rule was proven, a test by its name, a walk as it was signed off. Commit it with the chunk; a rerun writes the same file.

After the commit, propose the chunk's pull request with the `pull-request` skill. Its body lists the questions asked in the chunk, from `npx wf question table`, so each question asked in chat along the way is logged with `npx wf question add` when it is asked. It is squash-merged on the owner's yes, as in [branches.md](branches.md).

If the chunk wasted real effort, add a row to [efficiency-log.md](../log/efficiency-log.md). No waste, no row.

## Check stories against frames

Stories and frames drift apart as both grow. Each chunk checks them in both directions, at its start and again while the screen is built and compared to its frame:

- A story or acceptance line with no frame showing it. For example, a story lets the user reorder, but no frame shows how.
- A frame element with no story behind it. For example, a button, filter, count, or state that no acceptance line asks for.
- A frame and a story that disagree, in wording, order, or behavior.
- A flow step with no screen, or a screen no flow reaches.

<!-- wf:local drift -->
<!-- /wf:local drift -->

When the check finds a drift, stop the part of the chunk that depends on it.

- Tell the designer what drifted, with the story ID and the frame name, and ask how to close it.
- Suggest one fix and say why: draw a frame, change the story, or drop the element. Do not settle it by building a guess.
- Work that does not depend on it can go on.

Log the open drift in [open-questions.md](../log/open-questions.md) until it is answered. Once it is, the fix goes back through Step 1 or Step 2, then the chunk continues.

## What to do with an idea that arrives early

If a tech choice, a library, or a behavior shows up during Step 1 or Step 2, write it in [open-questions.md](../log/open-questions.md). Do not treat it as decided. Agreed decisions go in the decisions log (`wf decision add`).
