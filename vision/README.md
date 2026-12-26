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

## GitHub Actions

[Replay OCR](https://github.com/Therealbnaru/RoboCoach-Videos/actions/workflows/replay-ocr.yml) runs tests and an inventory when the scanner changes. For a manual scan, a maintainer can attach a permitted public video named VIDEO_ID.mp4 to a release tagged ocr-inputs and enter the ID under Actions → Replay OCR → Run workflow. Only use a recording matching the WAVE profile with eligible catalog proposals. A blank ID runs tests and inventory only. Reports and OCR text are visible in public job logs. Keep private recordings local. The runner has a 20-minute timeout. The workflow has read-only repository permissions and cannot approve or publish clips.
