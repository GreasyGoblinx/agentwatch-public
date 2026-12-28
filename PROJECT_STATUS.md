# Agent Watch handoff

**2.3.0 — Local AI.** The provider cards and filters now show Claude, Codex, Gemini and Local AI in that order. Muse and Qwen keep their model identities. Other local runners can opt into the same bounded status format through the local-jobs folder described in README. No inference is started. The desktop and mobile grids use four equal columns and a two-by-two arrangement respectively. All 45 Python tests, dashboard tests and both standalone checks passed. Live PC data included both Muse and Qwen. Visual review of the layout remains pending.

**2.2.0 — Local Qwen workers.** Added a Qwen provider card and filters,
parent-linked tasks, fixed activity labels, reported input, cache and
output counts, and completion totals. The opt-in status reader rejects
malformed metadata and stops marking stale jobs active. It never processes
writing or starts inference. The 44 Python tests and dashboard tests passed.
Both standalone checks passed on an isolated loopback server with the Qwen
feed. Reload the server to activate the reader, then refresh existing tabs.

**2.1.1 — Silent Windows reconnects.** The sender starts SSH without a console on every Windows connection attempt. Retry timing and authentication checks are unchanged. Restarted only the sender and observed no visible terminal windows in 45 seconds. Confirmed two background SSH attempts. End-to-end Mac delivery remains unverified. All 42 Python tests, dashboard tests and both standalone server checks passed.

**2.1.0 — Combined Mac and PC view.** Optional SSH sender and Mac receiver, in-memory incremental updates, separate machine identities and parent links, shared model index and one quota reading per provider. See README for startup. The sender reconnects during its lifetime. Restart both components after a reboot. No startup jobs installed. Verified combined live counts, unique IDs and incremental updates on Mac, server checks on both hosts, 41 Python tests and dashboard tests. Browser layout still needs visual confirmation. Next check computer filtering across busy mixed projects.

**2.0.2 — Remote reconnects.** The dashboard detects sign-in redirects and retries authentication once per interruption over HTTPS. Network failures preserve the last good update cursor. Initial loads get two minutes and incremental requests get 30 seconds. Checked the local feed and forwarding path, 40 Python tests, dashboard tests and both live server checks. Authenticated recovery on a remote Mac still needs confirmation. If it fails, check the displayed error and whether the login session persists in a standalone browser.

**Current state** — A working local dashboard for every Codex project on this computer. The new standalone repository is the development home. Start with this file and [README.md](README.md). The dashboard is running at [Agent Watch](http://127.0.0.1:48753/) on the original Windows machine. It can be relaunched independently.

## Product direction

The owner wants to see who is doing what at a glance, especially during large parallel jobs. Preserve the playful anime portraits, visible sleeping agents, readable tasks, project switcher and two-second refresh. The user wants meaningful progress and an explicit signal when work finishes. Never manufacture activity. Keep the distinction between an assignment, a recent action and a completed result.

This is a monitor. It does not start, schedule or increase the number of Codex agents. The number of rows includes historical sessions. A prior Codex desktop diagnostic reported 129 total slots for a fresh session, while the originating chat had four. A separate session reported six workers active together. The full ceiling is untested. Never use either as a hardcoded count.

## Current behavior

- The roster covers local Codex leads, nested agents, Antigravity CLI and Claude Code sessions. Filters cover project, provider, role, status and search. Click a card to inspect parent and child links, model, last public assignment, results, files and event history. Activity contains a pausable event feed. Status tiles focus the board on one group. Completed counts top-level task groups in retained history. Sleeping counts agents, including interrupted ones.
- Working means recent activity on an open turn. A quiet turn has gone over 120 seconds without a recorded event. Quiet does not prove the worker stopped. Completed or stopped turns sleep. Unknown records need attention. The UI groups quiet and unknown together for filtering. The detail panel retains the distinction.
- The dashboard reads local Codex thread metadata and public rollout events. The parser skips private reasoning. Some assignments are encrypted or unavailable. Fallbacks include public progress, filenames and roles. They may be incomplete. Activity summaries are best effort and can contain private project information.
- Native Antigravity CLI response records supply Gemini workers, model IDs and token counts. Claude Code reads local project transcripts including subagents. No cloud chat integration. Model identity can remain pending until a response appears.
- The dashboard uses seven locally served Unsplash photographs of the Nordic winter (credits in README) with optional rotation and 1,414 unique anime slots. The original 134 slots are stable. The new cast.jpg sheet adds 1,280 MyAnimeList thumbnails in 40 columns. Keep guestCast order aligned with the artwork. Above capacity, active records take priority and excess history displays original names. Character assignments persist by ID in browser storage. The snow control toggles falling snow.
- Group workers by recorded parent and turn start/end. If the parent start is missing, leave the result separate. Count each worker once per group, using its latest turn and retaining previous deliveries. Specialty colors use role, public summary, image activity and filename hints. These can misclassify ambiguous roles. Filters keep whole matching groups visible. Use full agent IDs for relationships. Latest activity sorts first within each state. The board shows up to 12 active, 5 completed, 3 attention and 9 sleeping cards by default. Expand each group for more. The client keeps up to 1,000 confirmed finishes in memory while open. Reload starts from available event history. Sounds are opt-in per load.

## Separation and safety

The previous combined dashboard and gallery stay at port 48752 under the user's Codex home. The original 48751 process may still forward dashboard visits there. This repository has no game or gallery dependency. Edit only this repository for future Agent Watch changes. The standalone dashboard reads the same external Gemini job directory by default. Never stop, replace or relocate the other services as part of a routine change here.

Keep the server loopback-only. Do not copy Codex databases, session logs, credentials, Gemini job records, private chats or arbitrary command text into Git, public fixtures or remote services. Local data is sensitive even when previews have been shortened. The Gemini helper is optional. The monitor itself makes no model calls.

- Goal panels show Done, In progress and Left to confirm. The bar counts milestones, independent of crew totals. milestones.py prefers update_plan steps within the goal window and otherwise splits the objective. Keyword matches from public updates are tentative. Lead status statements, recorded delegation and review returns can confirm matching requirements. An officially complete goal closes inferred steps. The 100-report history is bounded. Partial plans and ambiguous wording can undercount or misclassify progress. No model calls. Stable published plans can show an estimated finish.

## Current verification

Run py -3 test_goals.py for synthetic goal database cases and node test_dashboard.js for synthetic tree, follow-up, completion alert and identity tests, plus both live Python checks. Browser checks covered desktop and mobile layouts. Missing historical turn boundaries can leave older results separate. Gemini only exposes a review label and status.

## Verification at extraction

Python compilation, JavaScript syntax, both live HTTP smoke tests and a mocked Gemini running-to-done transition passed. Both dashboard ports returned 54 Codex and four Gemini records at the comparison snapshot. Counts change constantly. Browser verification showed 58 records, four after selecting Gemini, and 58 again after restoring All agents. No real model requests were needed for extraction.

## Recommended next work

1. Switch projects during a refresh, inspect a nested agent, pause the feed, and check narrow layouts. Confirm long-running jobs never silently look finished.
2. Add synthetic fixtures for missing Codex databases, schema changes, truncated rollouts, offline providers and interrupted jobs. The current live smoke tests assume an existing Codex history. Make failures visible without revealing private paths.
3. Improve large team hierarchy and test rapid completion bursts in a browser. Measure refresh cost with a synthetic 100-agent roster before claiming support at scale.

**Publishing, 2026-12-26.** [Agent Watch on GitHub](https://github.com/GreasyGoblinx/agentwatch-public) is the release destination for every completed update. Version 2.0.1 starts a clean public history with the 2.0.0 application unchanged. Use GitHub noreply for authors, committers and tags. Keep earlier history separate and never merge or mirror it into this repository. All 40 Python tests, dashboard tests, check.py and verify.py passed. Keep runtime and phone access configuration outside Git.

**Claude sessions.** Fixed on 2026-12-23. Tool results and injected context no longer count as prompts, so a session keeps its last reported model while it works. Only a session with no reply yet shows "model pending". Projects come from the transcript's folder, matched to Codex project roots, with worktrees counted under their repository. Home, temporary and scratch folders show as Unassigned chats. The folder path never leaves the server. Sessions already archived under "Claude CLI" keep that label. All 38 Python tests, the UI tests, check.py and verify.py pass.

**Lighter refreshes.** Added on 2026-12-23. The page used to download every agent every two seconds, about 11.7 MB. It now sends `/data?since=<version>` and receives only what changed, typically around 0.5 MB. changes.py keeps the versions. Plain `/data` still returns everything. A server restart or unknown version reloads the full set. With no page open, the server still saves new history once a minute.

**Polar twilight redesign.** Added on 2026-12-23 at the owner's request, for looks only. Every feature stayed. Each view is a real Nordic place, the page color comes from that photograph, and a tiny blurred copy lies below it like still water. Lamp amber means working now and nothing else. Keep one typeface, real photography, open rows instead of boxes, and no neon. Chart colors passed colorblind and contrast checks on the dark background. The eight busiest projects get distinct colors and the rest share one neutral. forest, valley, peaks and summit photographs and Space Grotesk are no longer used by the page. They remain served until the owner agrees to remove them. All 40 Python tests, the UI tests, check.py and verify.py pass. Every view was checked at desktop, tablet and phone sizes. The owner saw the look and approved the push on 2026-12-25. The redesign and the lighter refreshes ship together as v2.0.0, the first tagged version. Next steps: the owner decides whether to delete the unused photographs and font. The first full load is still about 11.6 MB and a cold start takes about 55 to 80 seconds, or 138 seconds measured soon after a PC restart. The dashboard does not start by itself after a PC restart.

If a goal vanishes, the running server keeps its last observed checklist in memory for 24 hours with unknown final status. Restart clears it.

## Live project metrics

- Without an official goal, Agent Watch uses the lead's opening report and published plan or recent public updates. Inferred checkpoints can miss work or retain an older objective when scope changes. Worker completion is separate from goal progress.
- Plan estimates need three increasing observations of the same plan over at least 30 seconds. Crew estimates use the upper quartile of at least four finished assignment durations in the current group. Neither is a deadline.
- Project bars show share of visible token traffic. Codex rates average recorded events over the selected window. Input includes cached tokens. Output is separate. These batched reports are incomplete when sessions or counters are missing and do not measure cost. Gemini usage is excluded.
- Run py -3 -m unittest test_activity test_goals and node test_dashboard.js alongside the server checks. Keep the Windows listener exclusive to avoid competing dashboard processes. Next check inferred titles against long turns with changes of direction.

## Overview and limits

Overview shows account capacity, project goals and recent deliveries. Crew holds assignments and sleeping agents. Usage shows filtered Codex throughput. Activity holds the full event stream.

The latest local Codex limit report supplies 300-minute and 10,080-minute windows when available. Project filters never change quota. The estimate extrapolates percentage points consumed over up to one hour with at least 20 minutes and two points of change. Reports older than ten minutes lose the forecast. Expired windows are removed. Missing reports, account switches and different workloads can affect accuracy. Check the official usage page for billing and account details.

Run py -3 -m unittest test_limits test_activity test_goals, node test_dashboard.js, py -3 check.py and py -3 verify.py. The live machine supplied a weekly window only. Both windows are covered by fixtures.

## Working with a busy dashboard

- Bookmark [Overview](http://127.0.0.1:48753/#home), [Models](http://127.0.0.1:48753/#models), [Crew](http://127.0.0.1:48753/#crew), [Usage](http://127.0.0.1:48753/#usage) or [Activity](http://127.0.0.1:48753/#stream). Only the selected view renders on refresh. Completion notifications stay active across views.
- Press / to search. Clear filters restores the full board. The overview strip and agent details cover five minutes. Usage remembers its own window. The account meter always covers the account.
- Crew can hide finished workers without changing totals. Activity can isolate progress, completions, files and images, or errors and stops. A nonzero command exit alone does not establish that a task failed.
- Inferred headings may prefer a later action sentence after a promise to preserve something. They can still miss changes in scope. Check the latest report and individual assignments before relying on an inferred title.

## Winter overview and local workers

The overview prioritizes live workers and completed work. Select any provider to filter and select again to reset. The four provider counters always cover all projects over 24 hours. Open Models for full charts or Usage for Codex limit estimates.

- local_workers.py reads explicit nonpersistent Claude CLI launches with model evidence and Muse helper announcements in Codex command events. A successful command is a completion, not a verdict on output quality. Failed commands stay separate. On Windows, a background process check samples nonpersistent Claude print requests every eight seconds while polling. Short jobs can finish between samples. Live model labels reflect the request until a result arrives.
- Claude Desktop Commander tool history contributes calls by day, without assuming a model or session completion. Cloud chats and tool payloads are excluded.
- Local Muse studios are discovered from Codex project roots with the matching Muse model marker. Only named draft, critique, revision and judging steps are counted. Live requires a current assignment, a running process and a heartbeat within 45 seconds. A queued task or loaded model does not qualify. The monitor never starts inference.
- CLI status records and studio steps carry no token estimates. Available counters vary by provider. Verify new client formats against real local metadata before expanding coverage.

## Model analytics

Open [Models](http://127.0.0.1:48753/#models) for model and role shares, the stacked timeline, model comparisons, command mix, project, role, command and tool tables, and ranked agents. Select a legend entry or model row to filter charts. The default window is 24 hours. Usage has its own window. Project and provider filters apply across views.

- The local parser tags Codex events from turn context. Each per-second usage row contains a timestamp, counters in usageFields order and a trailing index into usageModels. The index is local to one snapshot. Missing turn labels stay unreported. Each call and each completed command has one primary category. Combined commands and tool wrappers can obscure specific actions.
- Provider cards show global activity. Models includes searchable Worker history and All recorded totals backed by the local workers.sqlite3 outside the repo. External summaries use fixed labels. See README for scope and retention. Approximate timestamp joins cannot prove project ownership. Confirm Claude Code against live sessions when available. Real Claude CLI helper results and Desktop tools were verified. Transcript-backed sessions are covered by fixtures.
- Run py -3 -m unittest test_activity test_limits test_goals test_providers test_local_workers, node test_dashboard.js, py -3 check.py and py -3 verify.py. Synthetic checks cover model changes within a second, helper markers, chart totals and bucket boundaries. Live checks cover the server schema and category sums. Next improve attribution for generic tool wrappers without retaining command text.
