<!-- From the freeorbit-workflow kit's docs/root/AGENTS.md. Change this project's parts in place, between their wf:local lines; change the rest in the kit, then run wf docs sync. -->
# Ask when the choice is not yours

On this machine, decide what you can from the repo, these rules, and the chat. When you cannot, ask the person whose role owns that choice, as Who decides below says, before you commit to it, in every chat, including planning and implementation.

- **When.** Look first. Ask before the plan or code that depends on it when plans diverge, a needed fact is missing, or design, architecture, approach, scope, an irreversible or expensive step, a new library or service, naming, security or data kept, or a conflict with a rule is unresolved.
- **When not.** Take a sensible default that is cheap to change, and say what you assumed. Do not ask what the repo, the rules, or the chat already answers, or re-ask what was already answered.
- **How.** Ask at the fork. Recommend one option and say why. Stop only the work that depends on the answer. Their answer in a later message, or on an ask page, is the decision. An unstated assumption is not.
  - Up to four quick questions with no picture, whose options each explain themselves in a line, go to the structured question tool when it is available, or in the message.
  - The rest go on an ask page, the whole batch on one page:
    - More than four questions, or any visual one.
    - Any that needs more than a line per option, even one of four or fewer: a recommendation whose reasoning runs past a line, trade-offs between options, a table, or a preview longer than a few lines.
  - Build the page with the kit's `ask-page` skill: `npx wf ask page <spec>`, then `npx wf ask open <id>`, which opens it or prints its address to give the person, then `npx wf ask wait <id>` in the background. Ask nothing more in the chat while it waits.
  - Group them: one page for what blocks the same piece of work, related questions together under what they decide, and questions of the same shape as one. The skill says how.
- **Show what a visual question is about.** A question about a frame, a screen, or an image comes with its picture, with numbered boxes around what to look at. So does a picture sent for review, such as a new or redrawn frame. Never send a bare screenshot or a crop made by hand.
<!-- wf:local asking-pictures -->
<!-- /wf:local asking-pictures -->
- The full list of when to ask and when not is in [asking.md](docs/workflow/asking.md).
- **Missing packages.** Never install a system package, and that includes sudo, a package manager, `npm -g`, `cargo install`, pip outside a project, and an install under `/tmp`. Name what is missing, give the install command, and wait for the person at this computer, or ask when it would only make the job easier. The steps are in [tools.md](docs/workflow/tools.md#missing-packages).

<!-- wf:roles -->
## Who decides

Solo: ordinarylinuxuser holds every role (owner, designer, developer, reviewer), so every question, verdict, and yes goes to ordinarylinuxuser. Their git identity is `ordinarylinuxuser <147805304+ordinarylinuxuser@users.noreply.github.com>`. Rules name the role, and this block says who holds it.
<!-- /wf:roles -->

# claude-dictation

The workflow docs are in [docs/workflow](docs/workflow), and the append-only logs in [docs/log](docs/log). Every doc is indexed in [docs/README.md](docs/README.md).

## Efficiency

Efficiency that leads to our outcome is how we work, in every chat and every task, without being asked. It is a hypothesis under test, in [efficiency.md](docs/workflow/efficiency.md).

- **Outcome first.** The goal is the outcome for the least total waste, not the fewest tokens or steps. It never overrides a rule here, such as test data, security, or review.
- **Weigh the whole.** Consider ways of working, test cases, code, process, design, user stories, and thinking together. A saving in one area that costs more in another is not a saving.
- **Correct each other.** When a request or plan looks wasteful, tell the person you are working with, with the cost and a cheaper way to the same outcome. Then do what they decide. When they correct you, fix the cause, not just the instance.
- **Script what repeats.** On the third time, make a small script.
  - It reads the repo's shape and no one feature, needs no new dependency, and reports facts for a person or model to judge.
  - A script others rely on has a test. One that needs changing with each feature does not belong, and the efficiency check removes one nobody uses.
- **Parallel work.** When parts of the work are independent, propose running them at once, and ask first. A guideline, not a rule. The approaches and their costs are in [efficiency.md](docs/workflow/efficiency.md#parallel-work).
  - Never put two writers in one checkout. Each writing session gets its own worktree.
- **Correct yourself.** Measure before you optimize, test the riskiest assumption small before building on it, and stop when the evidence turns, whatever has already been spent.

## Rules

- **Four steps.** Follow [four-steps.md](docs/workflow/four-steps.md), for each area on its own. A later step can send the work back to design. Do not pick a stack or architecture before Step 3. Log an early idea in [open-questions.md](docs/log/open-questions.md).
- **Chunks.** Run the [chunk-start](docs/workflow/four-steps.md#chunk-start) and [chunk-end](docs/workflow/four-steps.md#chunk-end) steps. Ask once at the start, each question to the role that owns it, and do not build the part that depends on an answer.
  - Chunk end runs the `code-review-ledger` skill before the commit proposal.
<!-- wf:local data -->
<!-- /wf:local data -->
- **Code** follows [code-standards.md](docs/workflow/code-standards.md), code on a hot path [performance-standards.md](docs/workflow/performance-standards.md), and schemas, migrations, and data models [data-standards.md](docs/workflow/data-standards.md).
<!-- wf:local design -->
<!-- /wf:local design -->
- **Branches.** Nothing is committed or pushed to `main`. Work goes on a branch named as [branches.md](docs/workflow/branches.md) says, `<scope>/<slug>` unless `branches.pattern` names another form, and lands by pull request.
- **Commits** follow the `commit` skill, and pull requests the `pull-request` skill. One yes covers a pull request and the push it needs; a merge needs its own yes.
- **Issues.** An issue that took real debugging gets an entry in [troubleshooting.md](docs/log/troubleshooting.md) in the same change, including one fixed by a workaround or left open. Search the log before debugging a symptom that looks familiar.
- **Search before you read.** Find the entry, then read only that.
  - `npx wf id <ID>` says what an ID is, where it is defined, and every line that cites it, in docs and code. The patterns are in [ids.md](docs/workflow/ids.md).
  - A new ID written by hand, such as a story's or a chunk's, comes from `npx wf id next <kind> [area]`, never from counting on: another branch may have that number.
  - `npx wf doc:find <ID, date, or heading> [path]` prints each section, row, or bullet that starts with it. Grep for a word inside an entry.
  - A log in `docs/log/`: never read one whole. The one exception is the efficiency log, read whole at its check.
  - Any other doc: read it whole when you need how it fits together (a review, a design change, a debug that crosses sections), or you would search it three or more times. Over about 15 KB, which `npx wf doc:facts growth` lists, read by section.
  - For where the work stands, run `npx wf doc:facts`.
- **Docs.** One topic per file. [writing-docs.md](docs/workflow/writing-docs.md) has the formats. After adding a doc, add its row to `docs/README.md`.
- **Status.** When a step starts or finishes, replace the area's cell in the Areas table in `build-order.md` with one line: what is in progress and what is next.
- **Agent configuration.** Claude Code and OpenCode share the instructions, skills, and agent prompts in this repo. Follow [ai-tools.md](docs/workflow/ai-tools.md) when changing them or switching tools mid-task.

## Where a note goes

| Kind | File |
| --- | --- |
| Agreed decision | `docs/log/decisions/<area or topic>.md`, added with `npx wf decision add`, cited by its ID |
| Unresolved question | `docs/log/open-questions.md`, under the chunk it blocks |
| Story or flow | the area's `user-stories.md` and `user-flows.md`, in its folder from `areas` in the config |
| Area work | the area's folder |
| Architecture | the area's `architecture.md` |
| Data model: tables, keys, indexes, what is kept and deleted | the area's `data-model.md` |
| Raw research | a new file under `docs/research/` |
| An issue we hit, with its cause and fix | `docs/log/troubleshooting.md` |
| Real wasted effort, and the change it led to | `docs/log/efficiency-log.md` |

<!-- wf:local notes -->
<!-- /wf:local notes -->
