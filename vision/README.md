# Scoreboard OCR

This optional scanner checks VEX match videos with OpenCV and pretrained English Tesseract. No GPU, model training, YouTube API key or paid inference service is needed. The daily indexer continues to discover recordings separately. A YouTube link alone does not provide frames for this scanner.

## Run locally

Use Python 3.12 from the root of RoboCoach-Videos in an activated virtual environment. Keep recordings and reports outside the public checkout.

```sh
python -m pip install --only-binary=:all: -r vision/requirements.txt
python vision/setup_ocr.py
python vision/test_scan.py
git clone --depth 1 --branch replay-data https://github.com/Therealbnaru/RoboCoach-Videos.git ../replay-data
python vision/batch.py ../recordings ../replay-data ../ocr-report
```

Put authorized, untrimmed recordings in the recordings directory. Name each file with its YouTube ID and .mp4, .webm or .mkv extension. Group recordings by scoreboard layout. Use a fresh output directory per run. An empty recordings directory produces an inventory of missing inputs. Refresh the database checkout with git pull --ff-only before another pass.

For one recording or a single match, use the following command. Supernova illustrates the input format. Supply a layout calibrated for that feed.

```sh
python vision/scan.py ../recordings/gogNT8nHRmM.mp4 ../replay-data/RE-V5RC-26-4961.json --id gogNT8nHRmM --match 153357578 --layout ../supernova.json --out ../q1.jsonl
```

Omit --match to process up to 60 eligible proposals or set --limit. Use --offset for a known constant shift in seconds. A positive value searches later. The scanner skips existing corrections, prior clips, holds and records without a proposed timestamp. It never edits the catalog, corrections or website.

## Layout and validation

The supplied [WAVE profile](wave.json) targets the full 16:9 WAVE at WPI broadcast. Copy it for other overlays and adjust the rectangles for match, phase, timer and both pairs of team IDs. Coordinates are [left, top, right, bottom] relative to the reference size. The scanner scales each crop to the actual video dimensions. A different crop or scoreboard position requires a new profile. No retraining is involved.

The scanner samples every two seconds from four seconds before to twenty seconds after expected kickoff. It requires at least three readable frames spanning four seconds, the correct label and all four team numbers on their respective alliances. It uses the 15-second autonomous countdown to estimate kickoff. The inferred starts must agree within one second, with a falling clock. Conflicting text, weak timing, missing footage and truncated ranges stay in review.

Each JSONL line includes the recording ID, match ID, raw OCR observations, status and reason. **ocr_supported** suggests a clip from five seconds before kickoff to 135 seconds after. Inspect both ends and confirm the recording identity in the [review queue](https://therealbnaru.github.io/RoboCoach/replay-daily/review.html) before accepting. The end is calculated, not visually checked. The tool cannot detect every edited recording, replay or false positive.

## Reproduce the WAVE check

```sh
python vision/scan.py ../WAVE_at_WPI_2026_R16-2.mp4 vision/wave-example.json --id 4K5bARB8FCo --out ../wave.jsonl
```

The example uses the event roster for RE-V5RC-26-5280, match 156406632, R16 #2-1. On the original 153-second clip, seven matching frames indicated kickoff near 00:06. The recording is not included. This single test gives no accuracy guarantee for other feeds.

## Automatic processing

[Replay OCR](https://github.com/Therealbnaru/RoboCoach-Videos/actions/workflows/replay-ocr.yml) runs after a successful **Daily replay index** or **Replay backlog** run on main. Scanner changes also trigger a test and pass. Choose **Run workflow** with a video ID to prioritize one candidate and retry a blocked source early. A blank ID selects the next eligible recording.

Each pass reads the latest replay-data branch, selects one event recording and checks up to 12 proposed timestamps. An authorized public MP4 on the repository's `ocr-inputs` release takes priority. Name it with the YouTube ID plus .mp4. Only upload files you have permission to redistribute. Keep private recordings local.

Otherwise the job tries a public video-only stream and samples short silent windows. It uses no login, cookies or API key. If public access is unavailable, it records the failure and defers that recording for 24 hours. A successful workflow can scan zero frames. Check **Check candidate footage** for the actual count.

[OCR evidence](https://github.com/Therealbnaru/RoboCoach-Videos/blob/ocr-results/status.json) is keyed by event and video ID. Each entry describes the latest attempt. Rows from earlier passes can remain after a later failure. Compare each row with the current event before using it. The scanner skips unchanged results and rechecks changes to the roster, label, proposal, source asset, OCR profile or scanner. A separate job saves the report. Neither job updates match verification, the live player or manual corrections.

- **ocr_supported** means multiple frames support the proposed identity and kickoff. Check the end manually.
- **review** means frames were available but evidence was insufficient or contradictory. The WAVE profile may not fit that scoreboard.
- **sign_in_required**, **media_unavailable**, **unsupported_media**, **media_request_failed**, **frame_fetch_failed**, **decode_failed** or **no_frames** indicate an input problem. These are not judgments about the match.

The public workflow uses GitHub-hosted Linux runners, a 20-minute scan timeout and no stored video artifacts. It processes time-based proposals only. Full streams without timestamps still need a starting point.
