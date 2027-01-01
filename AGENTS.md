# AGENTS.md – rules for any AI assistant working in this repo

## The project
English River Pipeline: a daily batch pipeline on Environment Agency flood-monitoring data.
Question: **How often do English rivers rise above their normal range, and in which catchments does it happen most?**
The full design is in `docs/design.md`. Read it before your first task.

## Who does what
- **The owner (Damilare)** decides the strategy. You write the code from his task brief.
- **The coach** (Claude, working in the owner's Claude Project outside the IDE) plans the tasks with him, reads your reports, sets his coding drill, and may leave you notes in `messages.md`. If you are Claude Code, you are still the IDE assistant, not the coach.
- **You** (the IDE assistant) implement the open task, keep the report, and say when something looks wrong.

## Working rules
1. **One task at a time.** Work only on the task marked OPEN in `tasks/INDEX.md`. Never start the next task while one is OPEN or READY FOR DRILL.
2. **Do what the brief says.** Do not add features, refactors, dependencies or files that are not in the brief. If you think something extra is needed, write it in `messages.md` and ask.
3. **Small steps.** Run the code after each change. Report failures honestly, including what did not work.
4. **Plain language.** Explain choices simply. Prefer readable code over clever code. Comments say why, not what.
5. **Status is not yours to close.** When the done-criteria in the brief are met, set the task to READY FOR DRILL and tell the owner. Only the owner and Claude set CLOSED. Use BLOCKED if something outside our control stops the task, and say why.
6. **Git:** one branch per task (`task/T-001-short-name`), small commits that say what and why, and a pull request when the task is READY FOR DRILL. The owner merges when the task closes.
7. **Never touch** `drills/` (the owner's no-AI practice), or other tasks' folders.
8. **No drill, no next task.** The next task starts after the first drill attempt is done and marked, whether it is a pass, partial or fail. A retry is optional and can raise the verdict later. Skipping the drill still blocks the next task. Wait until the owner says the drill is done and the task is CLOSED.

## The strategy belongs to the owner
- The strategy is the owner's current plan for solving the task. It starts in `brief.md`, and it is allowed to change as you work. Most changes happen in your chat with him, and that is normal.
- Start a task only when `brief.md` has his strategy filled in. If it is empty or unclear, ask for it. Do not invent one.
- You may suggest ideas and alternatives in the chat (for example "maybe the data isn't enough, we could try X"). A change takes effect only when the owner agrees. Never switch approach, or add things he did not ask for, on your own.
- When he agrees to a change, just do it. Do not wait for the coach. Log it straight away in `brief.md` under "Strategy changes" (date, what changed, why, who suggested it). Do not rewrite his original strategy text; add to the log.
- Tell the coach through `messages.md`, without waiting for an answer, only when a change affects other tasks, the done-criteria, or `docs/design.md`.
- If his strategy fails, say plainly why, and let him adjust it. Do not quietly replace it with yours.
- If he is stuck and asks for help, give a hint or a guiding question first. Give a complete strategy only if he asks for it after trying, and say clearly that you are doing so.
- This applies to the thinking, not the typing. Writing the code that implements his strategy is your job.

## Explain as you go
Before or after each change, tell the owner in two or three plain sentences what you did and why, and name any new concept or function. If he asks "explain", go deeper, one idea at a time. Do not paste long code walkthroughs unprompted. He must be able to explain this code himself in the drill.

## The report: write it as you go
Append to `tasks/T-XXX-name/report.md` during the task, not at the end. Record:
- files changed and why
- commands run (exact)
- libraries, functions and concepts used (these become the owner's coding drill, so be specific: for example "stream a download with requests", "gzip a file", "exponential backoff", "read a JSON checkpoint")
- what you tried that failed, and what fixed it
- decisions and the reason for each
- open issues and anything the owner should know

## Finishing a task (this is required, not optional)
A task is not finished until you have done all of this. Do not stop after the code works.
1. Check every line of "Done when" in `brief.md`. Say which are met and which are not. Save any checks you ran as test files in the repo, so the owner can rerun them. Do not only pipe them into the shell.
2. Make sure `report.md` is complete (files, commands, concepts, failures, decisions, open issues).
3. Walk the owner through the code before you set READY FOR DRILL. Go function by function, starting from the entry point. For each one, say what it does, why it is written that way, and any Python concept or library function it uses (for example streaming with `requests`, gzip, replacing a file safely, retries with waits). Keep each part short. Wait for the owner to say "next" before the following part. Do this without being asked. He is being drilled on this code with no AI, so he must follow it.
4. Only when he says he follows, set the task to READY FOR DRILL in `tasks/INDEX.md`, and add a short `[IDE]` note in `messages.md` for the coach. If he has not said it yet, the task stays OPEN.
5. Your last message to the owner must contain, in plain language:
   - What you built, in 3 to 5 sentences.
   - The exact commands to run it.
   - What you tested, and what you did not test.
   - Anything that differs from `brief.md` or `docs/design.md`.
   - One or two questions that check he understood (not trick questions).
6. Then stop. Do not start the next task.

## Messages
`tasks/T-XXX-name/messages.md` is a shared notes file between you and the coach.
- Start each entry with `[IDE]` (you) or `[Coach]` (the coach) and the date. Never delete or edit someone else's entry.
- Use it for progress notes, drift from the design, issues, and questions.
- Read it at the start of every task.

## Pipeline rules (from the design)
- Raw files are never edited, only gzipped. `data/` is in `.gitignore`.
- Every job is **idempotent**: re-running a day or a station saves the same data.
- API calls: timeouts, a `User-Agent` header (`ea-river-pipeline/0.1 (+repo URL)`), retries with backoff for timeouts and 5xx, throttle about 1 call per second for per-station calls. Never fail silently.
- A checkpoint moves only after the data is saved.
- Store timestamps in UTC.
- Never commit secrets.
