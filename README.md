# Agent Watch

A local, read-only browser view of Codex activity across projects, with local Gemini, Claude, Muse and Qwen tracking. Read [the project handoff](PROJECT_STATUS.md) before developing.

## Local AI workers

The four sections are Claude, Codex, Gemini and Local AI. Choose **Local AI**
to see Muse, Qwen and other local models together. Model labels remain distinct.
Other local runners can report jobs in `CODEX_HOME/AgentWatch/local-jobs`
using the format below with their own public model ID (up to 80 characters,
starting with a letter or digit, using letters, digits, dots, underscores,
colons, plus signs and hyphens). Report a job through only one source.

For the existing Qwen integration, use the original folder and model ID.
Worker programs opt in by atomically replacing one JSON file per real
assignment in `CODEX_HOME/AgentWatch/qwen-jobs` (default home `~/.codex`).
The dashboard never starts a model. An idle server does not count as active.

Use a filename with 32 lowercase hexadecimal digits and the extension
`.json`. Include the same `id`, model `qwen4-35b-a3b`, a fixed role
(`generate`, `check`, `review`, `code` or `batch`), integer Unix timestamps
`started` and `updated`, and a state of `running`, `done` or `failed`.
For running jobs include the local client PID as `pid` and update within
270 seconds. Stale or missing clients become unknown. A matching Codex
thread UUID in `parent` attaches the job to its lead. Otherwise it appears
under Local AI. Finished jobs may report nonnegative integer `input`,
`cached` and `output` token counts and a batch size in `calls`. Cached tokens
are part of input. Count each completion once, either individually or
as a batch. Requests are separate from tool calls and subscription limits.

Keep status files below 2 KiB. Never include prompts, responses, errors,
private project names or credentials. The live reader covers the last
seven days. The existing worker ledger retains aggregate history.

## Run

### Optional Mac and PC view

Run the Mac server with `python3 watch.py --silent --receive-pc`. From the PC project directory, use `python bridge.py send HOST "cd AgentWatch && python3 bridge.py receive"` with your trusted Mac SSH alias and the correct remote directory. This requires an existing SSH login with a verified host key. The PC dashboard must be running. Run only one sender per Mac and never point it back at itself.

The sender streams the same private activity and usage data as the local dashboard over SSH while running. The Mac stores the PC feed in memory and drops it from view after 20 seconds without fresh readings. Keep both clocks synchronized. Each computer contributes its own local records, so duplicated sessions on both disks can appear twice. Account limits use the most recent available reading per provider. The computer filter applies to activity, while quotas stay account-wide. Stop the sender to disconnect.

Use Python 3.11 or newer with its standard library. Codex must have created a local state database and rollout history. No game installation, npm packages or model subscription is required to view local activity.

On Windows double-click **Agent Watch.pyw** or open PowerShell in this folder and run:

```powershell
py -3 watch.py
```

On macOS or Linux use `python3 watch.py`. Open [127.0.0.1:48753](http://127.0.0.1:48753/). Add `--silent` to skip automatic browser opening. HTML is served from disk on reload. Changes to Python require restarting this standalone server. If it is already running, launching again reuses it.

## Files

| File | Purpose |
| --- | --- |
| watch.py | Local HTTP routes, read-only SQLite access, incremental rollout parsing and parent links |
| changes.py | Sends the browser only the agents that changed since its last refresh |
| milestones.py | Goal requirements, plan status and evidence matching |
| index.html | Browser UI, styles, filters and polling |
| crew.png and cast.jpg | 134 original portraits and 1,280 additional character thumbnails |
| providers.py | Local Antigravity and Claude Code response metadata |
| ledger.py | Persistent worker and model totals |
| gemini_watch.py | Optional local job status reader |
| gemini_review.py | Optional external review helper for the signed-in Antigravity CLI |
| check.py and verify.py | Live schema, parent graph, HTTP restrictions, freshness and asset checks |

## Reading the board

Select a status count to focus the board. Each task groups workers by role, including nested workers with a known parent turn. Click Crew progress to toggle the results. The percentage is the fraction of known workers whose latest assignment finished. More workers or follow-ups can lower it. The lead can still be working at 100%. A sweeping bar means no worker count is available. Filters keep the matching task’s crew together.

The browser remembers character assignments by agent ID locally. The 1,414 portrait slots are assigned uniquely across projects. Existing browser slots carry over. If history exceeds capacity, active agents take priority and the oldest excess records show their original names without portraits. The snowflake toggles falling snow. System reduced-motion preferences disable animation.

When Codex has a stored goal, its bar counts confirmed milestones. A published plan from the goal window takes priority. Otherwise the dashboard splits the objective into requirements. Matching public updates suggest work in progress. Explicit lead status declarations such as `Done: Design menus` or `Pending: Design menus` update matching requirements. Recorded delegation and returned Gemini reviews can satisfy those specific requests. Closing the goal closes its inferred checklist. Unconfirmed items may already be finished. Each step counts once regardless of size, so the fraction cannot predict time remaining. Crew counts stay separate.

Specialty tags use public role names, assignment or result keywords, and file hints. Check the original role in the detail view if a tag seems off.

Each view sits in its own real winter place. Select the place name to choose another photograph for that view, which the browser remembers, or the adjacent button to change places every 75 seconds. The page color comes from the photograph. Lamp amber marks agents that are working now.

| View | Place | Photographer |
| --- | --- | --- |
| Overview | Reine, Lofoten, Norway | [Keith Häsler](https://unsplash.com/photos/esZ4Ua4XwI4) |
| Models | Lapporten, Abisko, Sweden | [Hendrik Morkel](https://unsplash.com/photos/mnc2ThcfXCg) |
| Crew | Kiilopää, Lapland, Finland | [Harri P](https://unsplash.com/photos/BARjx4dEaCE) |
| Usage | Vähäjoki, Kokkola, Finland | [Juho Luomala](https://unsplash.com/photos/LZs0TpGPoXg) |
| Activity | A fjord in Lofoten, Norway | [Pascal Debrunner](https://unsplash.com/photos/_JedZkjoUFw) |
| Any | Still water at Reine | [Himmel S](https://unsplash.com/photos/_0j6zOt6AEU) |
| Any | Night on Lofoten | [Johny Goerend](https://unsplash.com/photos/snow-covered-mountain-under-blue-sky-2XpixHtHmVc) |

All photographs are served locally under the Unsplash License. The typeface is Schibsted Grotesk (OFL-Schibsted.txt).

Enable **Sound** once per page load for a preview and completion chimes. The first snapshot is silent. Pausing the activity feed leaves the board and alerts running.

## Verify

Run synthetic goal tests with `py -3 test_goals.py` and UI tests with `node test_dashboard.js`. Node is optional for viewing the board. With the server running, from this folder run `py -3 check.py` and `py -3 verify.py`. On macOS or Linux replace `py -3` with `python3`. No data is sent to a model by these tests.

## Data sources

Codex data comes from CODEX_HOME or the current user's .codex directory. Optional goal summaries come from the local `goals_*.sqlite` database, opened read-only. This relies on Codex's local database and event format and may need updates after releases. Gemini status files default to the AgentWatch/gemini-jobs directory under that home. Set AGENT_WATCH_JOBS to the same absolute directory for both reader and writer to override it.

For optional Gemini reviews, run the helper by absolute path **from the project being reviewed**. It labels the job with the working directory name. Example for Windows from another project's root:

```powershell
py -3 -X utf8 "$HOME/Documents/GitHub/AgentWatch/gemini_review.py" "Suggest two tests for a search box"
```

This command sends the brief to Google using the locally signed-in agy CLI. It runs in a separate temporary directory and needs available Gemini quota. Never include secrets. Set AGENT_WATCH_LABEL to customize the visible task name. Gemini is optional and dashboard startup does not invoke it.
A missing goal leaves a Last seen checklist for up to 24 hours in standalone server memory. Restarting clears that history.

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

## Character sources

The extra portraits in cast.jpg come from [MyAnimeList](https://myanimelist.net/) anime character pages, including [Hunter x Hunter](https://myanimelist.net/anime/11061/Hunter_x_Hunter_2011/characters) and [One Piece](https://myanimelist.net/anime/21/One_Piece/characters). The guestCast entries in index.html record the character, series and source ID for each tile. The agent detail dialog links to the corresponding profile. All thumbnails load from loopback. Character art belongs to its respective owners.

## Winter overview and local workers

The overview prioritizes live workers and completed work. Select any provider to filter and select again to reset. The four provider counters always cover all projects over 24 hours. Open Models for full charts or Usage for Codex limit estimates.

- local_workers.py reads explicit nonpersistent Claude CLI launches with model evidence and Muse helper announcements in Codex command events. A successful command is a completion, not a verdict on output quality. Failed commands stay separate. On Windows, a background process check samples nonpersistent Claude print requests every eight seconds while polling. Short jobs can finish between samples. Live model labels reflect the request until a result arrives.
- Claude Desktop Commander tool history contributes calls by day, without assuming a model or session completion. Cloud chats and tool payloads are excluded.
- Local Muse studios are discovered from Codex project roots with the matching Muse model marker. Only named draft, critique, revision and judging steps are counted. Live requires a current assignment, a running process and a heartbeat within 45 seconds. A queued task or loaded model does not qualify. The monitor never starts inference.
- CLI status records and studio steps carry no token estimates. Available counters vary by provider. Verify new client formats against real local metadata before expanding coverage.

## Automatic game titles

On the first dashboard refresh for a registered local project, then hourly while polling, Agent Watch checks Unreal, Godot and Unity settings at the project root and one directory below. It also recognizes some browser games from the page title and README heading. It reads small text samples locally and never runs project code. Missing or ambiguous titles fall back to the Codex name. Display labels include the Codex name when different. The project key and usage history stay the same.

## Project usage

Overview shows weekly balances. Usage adds reset times, five-hour windows and the last sample time. While the dashboard is polling, Agent Watch checks Gemini and Claude every ten minutes in the background. Gemini comes from the installed Antigravity CLI's usage command. Claude comes from the signed-in Claude Code account's usage cache, refreshed by its built-in /usage command. No model prompt or dashboard content is sent. These checks require the respective signed-in CLIs. Antigravity's Claude/GPT allocation is separate from a Claude subscription and is ignored. Missing or expired readings appear as unavailable.

In Usage, compare two project shares with matching colors. Defaults are Codex fresh input plus output during the last five minutes and five hours. Click an hourly bar to compare that local hour, or pick a date. Seven days includes today and six prior calendar days. The hourly timeline uses clock hours, including the partial current hour. The rolling windows use second-level reports. The pie charts keep all projects in the denominator while the project selector focuses the other panels.

These are measured events, not a breakdown of account quota. Missing provider token reports do not contribute. Hourly counts persist in the same local ledger as worker totals. Backfill depends on available source history. Older saved totals without timestamps can only appear in All recorded.

## Model analytics

Open [Models](http://127.0.0.1:48753/#models) for model and role shares, the stacked timeline, model comparisons, command mix, project, role, command and tool tables, and ranked agents. Select a legend entry or model row to filter charts. The default window is 24 hours. Usage has its own window. Project and provider filters apply across views.

- The local parser tags Codex events from turn context. Each per-second usage row contains a timestamp, counters in usageFields order and a trailing index into usageModels. The index is local to one snapshot. Missing turn labels stay unreported. Each call and each completed command has one primary category. Combined commands and tool wrappers can obscure specific actions.
- Overview shows all-project provider availability and a filtered live roster. In Models, select All recorded for per-model totals and search Worker history for a model, topic or project. Last 24 hours uses timestamped records. A provider without reports stays visible even when a chart has no slices.
- Gemini reads local Antigravity CLI session metadata and response counters. Claude reads Claude Code project and subagent JSONL under CLAUDE_CONFIG_DIR or ~/.claude. Cloud-only chats, missing local transcripts and other client formats are outside coverage. Pending sessions may lack a model until a response appears. Claude sessions take their project from the working folder, and scratch, temporary or home folders show as Unassigned chats. Active status is inferred from recent events and can go quiet during long calls.
- Native sessions take precedence over legacy Gemini jobs and explicit helper success markers. Timestamp matches can miss or misattribute concurrent jobs. Unlinked sessions stay under the CLI provider. External work descriptions use fixed topic labels inferred from final replies and tool categories. No external prompt, response body, tool arguments or private reasoning are copied into the feed.
- Completions combine Codex turns, delivered responses and status-only jobs. Provider token conventions differ. For Gemini and Claude, input includes separately reported cache reads and Claude cache creation. Tool requests do not prove execution. Codex quota remains separate.
- While the dashboard polls, per-worker totals, provider, model, timestamps, project, status and fixed external topic labels persist locally in CODEX_HOME/AgentWatch/workers.sqlite3. All recorded means available session records plus saved summaries for missing workers. History cannot recover activity that was never logged. To clear stored summaries, close the server and remove that database. Available sources will be indexed again on startup.
- Run py -3 -m unittest test_activity test_limits test_goals test_providers test_local_workers, node test_dashboard.js, py -3 check.py and py -3 verify.py. Synthetic checks cover model changes within a second, helper markers, chart totals and bucket boundaries. Live checks cover the server schema and category sums. Next improve attribution for generic tool wrappers without retaining command text.

### Weekly usage trends

Usage plots the percentage of each weekly allowance used over 1 hour, 24 hours or 7 days. The range changes only the chart. Pace uses the first and last contiguous readings from the latest hour, with at least 10 minutes of coverage. A reset or a gap over 25 minutes restarts measurement. Flat or stale readings give no run-out time. The forecast assumes a constant pace and stops at the next reset.

Agent Watch stores one reading per minute per provider when available in AgentWatch/weekly.sqlite3 under the local data directory. Only provider, time, percentage and reset time are retained for seven days. Codex can backfill from available events. Gemini and Claude accumulate observations while the dashboard is open. Run py -3 -m unittest test_weekly for the forecast and storage checks.
