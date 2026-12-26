# Windows replay worker

This companion runs on a signed-in Windows laptop. The GitHub discovery jobs still operate independently. The worker uses the latest replay-data catalog and the latest review decisions from main. It executes the installed Python code only.

## Start on the prepared Robotics laptop

1. Open the **agent** folder and double-click **Install.cmd** once. This registers **RoboCoach Replay OCR** for your current Windows account at sign-in and every 15 minutes. No password, API key or administrator account is required by the worker. Windows policy can prevent task registration.
2. Double-click **Status.cmd**. Confirm Task Scheduler lists the task and check the updated time in local/status.json after a minute. If the task is missing, it is not installed.
3. Put complete authorized recordings named with their exact YouTube ID in **local/recordings**. Supported extensions are .mp4, .mkv and .webm. A valid filename example is gogNT8nHRmM.mp4. Do not rename a trimmed clip to stand in for a full stream. Files must have been unchanged for at least a minute.

Use **Pause.cmd** and **Resume.cmd** to control processing. **Uninstall.cmd** requests removal of the single task and preserves the local data. If reinstalling, use Resume after installing. Avoid moving the folder while registered.

## Behavior and privacy

Each pass selects up to 12 matches from one recording and checkpoints each result in local/progress.json. The task uses low priority, runs on AC power and checks Windows busy, fullscreen, presentation and known game signals between matches. A game in a window may need its executable added to local/games.json as a JSON array, for example `["MyGame.exe"]`. A match already running may finish. Overlapping passes are locked out.

Local recordings take priority. If YouTube asks for sign-in, the worker defers all public video attempts for 24 hours. It never imports cookies or signs in to YouTube. Create an empty local/LOCAL_ONLY file to disable public media attempts. The worker still reads the public schedule.

By default the worker tries to push compact match evidence to a separate public **ocr-local** branch using existing noninteractive Git access. This includes match/video IDs, clock readings, timing estimates and status. No footage or local paths are included. Create an empty local/NO_SYNC file to keep results on this computer. If Git access fails, evidence remains in local/progress.json and local/outbox for a later pass. Never force-push after a branch conflict. **OCR evidence does not automatically verify a match or change website playback.**

Check the local status fields for the most recent pass. Scanned counts and supported counts apply to that pass. Saved matches counts the current local checkpoint. A paused or blocked task may have scanned zero frames. The WAVE layout is the only calibrated overlay. Other layouts may remain in review.

## Fresh installation elsewhere

Install Python 3.12, Git, FFmpeg and yt-dlp on PATH. In the RoboCoach-Videos root run these commands before opening Install.cmd.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r vision/requirements.txt
.\.venv\Scripts\python.exe vision/setup_ocr.py
.\.venv\Scripts\python.exe agent/test_worker.py
```

Set WAVE_TEST_FILE to an authorized WAVE at WPI R16 #2-1 clip for the real-video resume test. Tests isolate the queue and mock network publishing. To run one manual pass, use the same interpreter with agent/worker.py.
