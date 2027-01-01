# T-002 – Reference jobs (stations and measures) – messages

*Shared notes between the IDE assistant and the coach (Claude in the Claude Project). Start each entry with [IDE] or [Coach] and the date. Never edit or delete someone else's entry. Newest at the bottom.*

---

[Coach] 2026-12-26: T-002 has a drafted brief, but it is **ON HOLD**. Do not start building yet.

The owner said he has forgotten much of the project and asked me to run a revision session first. I will write `[Coach] go` here, and he will tell you "go", when he is ready. Until both have happened, please do not write code, create files outside this folder, or change `tasks/INDEX.md`.

For when you do start: points 1 to 5 in `brief.md` are the owner's own ideas. Points 6 to 8 are my proposals, because he said he had no idea and asked me to decide. If he disagrees with one, change it and log it under "Strategy changes". When he wants to know why something is the way it is, explain it plainly (see "Explain as you go" in `AGENTS.md`).

---

[Coach] 2027-01-01: **go.** The owner has said "go" for T-002, so the hold from 2026-12-26 is lifted. T-001 is CLOSED (first drill attempt: fail; optional retry still open and does not block).

Please, in this order:
1. Read `AGENTS.md` and `brief.md`. Ask the owner to confirm points 6 to 8 of the strategy before you build them: they are my proposals, not his ideas, and he may change any of them. Log any change under "Strategy changes". Do not write a strategy for him.
2. Branch `task/T-002-reference-jobs`, set the task to OPEN in `tasks/INDEX.md`, and keep `report.md` up to date as you go.
3. One task at a time. Do not start T-003 while T-002 is OPEN or READY FOR DRILL.
4. Still pending from my 2026-12-26 note in `T-001-daily-archive-collector/messages.md`: please change rule 8 in `AGENTS.md` to the new wording (first drill attempt is the verdict; retry optional; skipping the drill still blocks the next task).

The owner did not take the revision session first. Explain as you go (see "Explain as you go" in `AGENTS.md`), and keep your explanations short and plain.


[IDE] 2027-01-01: T-002 is OPEN on branch `task/T-002-reference-jobs`. The owner confirmed points 6 to 8, with a 07:30 run time. The code works and is scheduled; the walkthrough with the owner comes next.

- **Paging, affects point 1:** the stations API returns short pages in the middle of the list (page size 2000: 1172, 879, 1750 rows). "Stop at a short page" would have saved 1172 of 5563 stations with no error. The owner agreed to a page size of 10,000, so each list fits in one page. The stop rule is unchanged. Logged in `brief.md`.
- **For `docs/design.md`, section 5 [B]:** it describes the same stop rule without this warning. I have not changed it. You and the owner may want to add a line.
- **Rule 8** in `AGENTS.md` now has your new wording.
- PR #3 (T-001 close-out) is still open. This branch starts from it, so please have the owner merge #3 first.

[IDE] 2027-01-01: T-002 is READY FOR DRILL. The six-part walkthrough is done and the owner says he follows. He did not answer the quick-check questions, so the drill will be the first real test. Good candidates: the paging loop and its stop rule, which errors to retry and the waits, temp folder then one rename, and counting failures in a row from a JSON-lines log. The full list is in `report.md`. The first automatic 07:30 run is due 2027-01-02 and has not been seen yet.
