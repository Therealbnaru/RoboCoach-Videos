# RoboCoach Videos

Find a VEX V5 Robotics Competition match by team or event, watch the recording, and help correct its timestamp. This repository runs the indexer and stores the replay catalog. [RoboCoach](https://github.com/Therealbnaru/RoboCoach) hosts the website and player. The recordings stay on YouTube.

[Browse videos](https://therealbnaru.github.io/RoboCoach/?view=videos) · [Unverified previews](https://therealbnaru.github.io/RoboCoach/?view=videos&timing=Unverified) · [Review queue](https://therealbnaru.github.io/RoboCoach/replay-daily/review.html) · [Workflow runs](https://github.com/Therealbnaru/RoboCoach-Videos/actions) · [Replay database](https://github.com/Therealbnaru/RoboCoach-Videos/tree/replay-data)

## Scoreboard OCR

[Windows background worker and controls](agent/README.md) — process accessible recordings on AC power and resume from local checkpoints.

[Scan recordings with pretrained Tesseract and OpenCV](vision/README.md). After each successful discovery workflow, the scanner attempts one recording and checks labels, both alliances and the autonomous clock. [See evidence and blocked inputs](https://github.com/Therealbnaru/RoboCoach-Videos/blob/ocr-results/status.json). Its reports are review evidence only. [Run OCR checks](https://github.com/Therealbnaru/RoboCoach-Videos/actions/workflows/replay-ocr.yml).

## Find a replay

1. Open **Videos** and expand **Filters** on mobile. Search for a competition title, event code or team number.
2. Enter multiple teams separated by commas. Choose **Any** to see matches involving at least one team or **All** to find matches they played together, including opposing alliances.
3. Narrow the results by season, date, round or timing. Choose **Full streams** for entire recordings or **Match clips** to jump to matches.
4. For example, open [Supernova previews](https://therealbnaru.github.io/RoboCoach/?view=videos&event=Supernova&timing=Unverified). Check the scoreboard before using a preview for scouting.

| Label | What it means |
| --- | --- |
| Verified | A reviewer confirmed the clip and recorded evidence. |
| Estimated | An approved feed and the recorded match start produced a timestamp. Individual starts can drift. |
| Match video | The index has a direct recording for this match. This is a separate category from reviewer verification. |
| Unverified preview | A proposed time is available. The event, teams or timing could be wrong. |
| Unverified stream | A possible recording opens from the beginning because there is no reliable clip range. |
| Needs review | A reviewer still needs to resolve missing or conflicting evidence. Some rows have previews and others have no video. |

**Unverified** is a website filter for playable candidates. These records keep their `review` status in the database. **Verified only** excludes them. A team appearing on the schedule does not prove it appears on camera.

## How a match reaches the website

1. **Read the calendar.** [run.mjs](replay-daily/run.mjs) requests the V5RC calendar and match results through the RoboCoach events Worker. It waits at least 24 hours after an event ends, checks every division and excludes practice rounds and teams sitting out. Both alliances share one match ID.
2. **Find recordings.** The indexer combines known broadcasts and corrections with YouTube searches for completed, embeddable livestreams. It searches the event SKU first, then the event name and year if the first search is empty and budget remains. It checks public visibility, embedding and actual broadcast times.
3. **Record evidence.** A suggestion can have an organizer channel and SKU, an SKU alone, or only a time overlap. Even a strong discovery signal needs review before a new source is approved. The indexer does not read scoreboards or visually recognize teams.
4. **Calculate a proposed clip.** [core.mjs](replay-daily/core.mjs) compares the actual match start with the broadcast start and adds a calibrated offset. It proposes five seconds before kickoff through 135 seconds afterward, bounded by the recording. A kickoff 30 minutes into a stream with zero offset gives a proposed clip from **29:55 to 32:15**.
5. **Check for conflicts.** Missing actual starts, overlapping feeds, uncertain fields, changed timings or invalid rosters can send a match to review. A manual hold blocks approval. The pipeline protects previous records against incomplete schedule replacements.
6. **Publish data.** Successful runs commit changed JSON to [replay-data](https://github.com/Therealbnaru/RoboCoach-Videos/tree/replay-data). The [Videos tab](https://github.com/Therealbnaru/RoboCoach/blob/main/videos.js) and [Teams player](https://github.com/Therealbnaru/RoboCoach/blob/main/replays.js) read the public data. A data refresh needs no website rebuild. Reload the page if it still shows older results.

## What runs automatically

GitHub Actions runs short batches. Your computer and ChatGPT can be closed between runs. Scheduled times are in UTC and GitHub may start jobs late.

| Workflow | Scheduled times | Work per pass |
| --- | --- | --- |
| [Daily replay index](https://github.com/Therealbnaru/RoboCoach-Videos/actions/workflows/replay-daily.yml) | 10:23 | Up to eight events, prioritizing configuration changes, priority events, recent competitions and older records due for refresh. |
| [Replay backlog](https://github.com/Therealbnaru/RoboCoach-Videos/actions/workflows/replay-backlog.yml) | 00:47, 04:47, 12:47, 16:47, 20:47 | Up to six events. Retries missed searches first, then prioritizes known recordings and older unseen events. |

Both workflows share the `replay-data` concurrency group. The backlog can select up to 30 events per day. Empty schedules, ongoing events, retries and missing streams can reduce the number of usable results. [Backlog rules](BACKLOG.md) describe the retry policy.

### Check whether it actually ran

1. Open [Actions](https://github.com/Therealbnaru/RoboCoach-Videos/actions). Choose a run and check its trigger. **schedule** means GitHub started it automatically. **workflow_dispatch** is manual. **push** follows a code or configuration change.
2. Open **index → Test and refresh**. Read the event lines and request totals after the test output. A successful run can skip work or find zero videos.
3. Check the [database history](https://github.com/Therealbnaru/RoboCoach-Videos/commits/replay-data/). A quota reservation alone does not mean matches were added. Look for **Refresh replay records** and inspect the changed event files.
4. Check [catalog.json](https://github.com/Therealbnaru/RoboCoach-Videos/blob/replay-data/catalog.json). For each event, `total` counts matches, `review` counts unresolved matches and `suggestions` counts candidate feeds. One stream can cover many matches. The calendar candidate count includes events that may be ineligible.

### Start a manual run

Check for queued or running jobs first. In **Actions → Daily replay index → Run workflow**, select **main** and enter one event SKU such as `RE-V5RC-26-4961`. A blank run may skip an already completed day. To advance the queue, choose **Replay backlog → Run workflow** instead. Manual runs share the same allowances.

### API access and limits

The production jobs require a public repository and run on the main branch. Keep the YouTube Data API v3 key in [Actions secrets](https://github.com/Therealbnaru/RoboCoach-Videos/settings/secrets/actions) as `YOUTUBE_API_KEY`. Restrict it to that API. Never put the key in a file, log, issue or browser script. Without it, the daily job can use known sources, while the backlog requires the key.

[backlog.mjs](replay-daily/backlog.mjs) reserves up to 12 searches per batch before discovery. Five backlog reservations and two daily or targeted reservations allow **84 searches per Pacific day** across these workflows. Failed attempts retain their reservations. Each pass also limits video metadata requests to 12 and VEX requests to 80. These are internal limits. Check [Google Cloud quotas](https://console.cloud.google.com/apis/api/youtube.googleapis.com/quotas) for actual usage across the whole project.

## Review and correct a timestamp

1. Open the [review queue](https://therealbnaru.github.io/RoboCoach/replay-daily/review.html), choose an event and search by team, field or match.
2. Watch the preview. Compare the match number, alliances, field, autonomous start and end of play. If the feed cuts away or evidence conflicts, choose **Hold**.
3. Under **Record a decision**, enter the YouTube video ID, start and end in seconds, and a short public evidence note. Record the decision and **Export decisions** before closing or refreshing.
4. Give the exported JSON to a maintainer. The export stays on your device until applied. Personal clips and session syncs in Teams also stay in that browser.

### Apply a review export

Use Node.js 24 from a current checkout of this repository. Keep exports outside the repository.

```sh
git clone https://github.com/Therealbnaru/RoboCoach-Videos.git
cd RoboCoach-Videos
node replay-daily/apply.mjs /path/to/replay-decisions.json
git diff -- replay-daily/config.json
node --test replay-daily/test.mjs replay-daily/backlog.test.mjs
```

Inspect the diff and submit only the intended configuration changes. [apply.mjs](replay-daily/apply.mjs) skips identical decisions and protects existing corrections. Use `--replace` only after inspecting the conflict. The importer saves replaced entries in configuration history. A change to the configuration on main triggers the daily workflow. Confirm the affected SKU in the database after it runs.

## Repository map

| Location | Purpose |
| --- | --- |
| [replay-daily/config.json](replay-daily/config.json) | Approved sources, channel IDs, candidates, priority events and manual decisions. |
| [replay-index.js](replay-index.js) and [replay-timing.js](replay-timing.js) | Existing broadcast and direct recording mappings, timing checks and holds. |
| [replay-daily](replay-daily/) | Discovery, matching, import tools, tests and the [maintainer guide](replay-daily/README.md). |
| [.github/workflows](.github/workflows/) | Scheduled jobs, secret injection, testing and publication. |
| [replay-data branch](https://github.com/Therealbnaru/RoboCoach-Videos/tree/replay-data) | Catalog, one JSON file per event SKU, quota ledger and failure file. Event files contain rows, team lookups, sources, suggestions and the review queue. |

## Troubleshooting

- **No video for a match** — Check the event file's `discovery` and the row's `reason`. An event may have no public recording, a different title or a missing actual start.
- **Wrong video or drifting time** — Record a hold or correction. Check early, middle and late matches before approving an entire feed. A single offset cannot fix a stream that was paused or edited.
- **No new data after a run** — Inspect the final job logs for a same-day skip, an empty selection, a quota limit or a failed request. Failed jobs can leave a reservation without publishing match changes.
- **Bad correction** — Revert the relevant configuration change and refresh that event. Preserve the database history. Avoid editing generated event JSON as a lasting fix.
