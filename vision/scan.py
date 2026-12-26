"""Read local VEX recordings. Outputs review evidence only."""
import argparse
import json
import math
import re
import statistics
from pathlib import Path

import cv2
from tesserocr import PyTessBaseAPI, PSM


def crop(frame, layout, box):
    h, w = frame.shape[:2]
    width, height = layout["size"]
    x, y, right, bottom = box
    if not (0 <= x < right <= width and 0 <= y < bottom <= height):
        raise ValueError("Invalid crop")
    return frame[round(h*y/height):round(h*bottom/height),
                 round(w*x/width):round(w*right/width)]


def read(ocr, frame, layout, box, alphabet):
    gray = cv2.cvtColor(crop(frame, layout, box), cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    if gray.mean() < 128:
        gray = 255-gray
    img = cv2.copyMakeBorder(gray, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
    ocr.ClearAdaptiveClassifier()
    ocr.SetVariable("tessedit_char_whitelist", alphabet)
    ocr.SetImageBytes(img.tobytes(), img.shape[1], img.shape[0], 1, img.shape[1])
    return ocr.GetUTF8Text().strip().upper()


def observe(ocr, frame, layout, second):
    digits = "0123456789"
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    def field(name, alphabet):
        return read(ocr, frame, layout, layout[name], alphabet)
    sample = {"second": round(second, 3), "match": field("match", letters+digits+" #-"),
              "timer": field("timer", digits+":"), "phase": field("phase", letters)}
    for side in ("red", "blue"):
        sample[side] = [read(ocr, frame, layout, b, letters+digits) for b in layout[side]]
    return sample


def canonical(name):
    text = re.sub(r"[\s#]", "", name.upper())
    return re.sub(r"^(QUALIFIER|QUALIFICATION|QM)(?=\d)", "Q", text)


def decide(row, samples, predicted, duration):
    """Require independent clocks and exact teams. Never infer text from the expected roster."""
    result = {"match": row["id"], "name": row["name"], "status": "review",
              "reason": "insufficient matching frames", "samples": samples}
    teams = row["red"] + row["blue"]
    if len(row["red"]) != 2 or len(row["blue"]) != 2 or len(set(teams)) != 4:
        result["reason"] = "invalid roster"
        return result
    votes = []
    for s in samples:
        timer = re.fullmatch(r"0:([01]\d)", s["timer"])
        if not timer or not 1 <= int(timer[1]) <= 15 or s["phase"] != "AUTONOMOUS":
            continue
        if not s["match"] or not all(s["red"] + s["blue"]):
            continue
        if canonical(s["match"]) != canonical(row["name"]) or any(
                sorted(row[side]) != sorted(s[side]) for side in ("red", "blue")):
            result["reason"] = "label or alliance conflict"
            return result
        votes.append((s["second"], int(timer[1])))
    if len(votes) < 3 or votes[-1][0]-votes[0][0] < 4:
        return result
    starts = [t + remaining - 15 for t, remaining in votes]
    if max(starts)-min(starts) > 1 or any(a[1] <= b[1] for a,b in zip(votes, votes[1:])):
        result["reason"] = "inconsistent countdown"
        return result
    start = round(statistics.median(starts))
    result.update(kickoff=start, drift=start-predicted, supporting_frames=len(votes))
    if start < 0 or start+135 > duration or abs(start-predicted) > 10:
        result["reason"] = "truncated or outside timing tolerance"
        return result
    result.update(status="ocr_supported", reason="exact label, both alliances and coherent countdown",
                  suggested={"at": max(0, start-5), "end": start+135})
    return result


def scan(video, ocr, layout, row, predicted, duration, origin=0):
    samples = []
    for offset in range(-4, 21, 2):
        when = predicted + offset
        if not 0 <= when < duration:
            continue
        if not video.set(cv2.CAP_PROP_POS_MSEC, (when-origin)*1000):
            continue
        ok, frame = video.read()
        if not ok:
            continue
        actual = video.get(cv2.CAP_PROP_POS_MSEC)/1000 + origin
        if abs(actual-when) <= 0.5:
            samples.append(observe(ocr, frame, layout, actual))
    return decide(row, samples, predicted, duration)


def read_json(file):
    return json.loads(Path(file).read_text(encoding="utf-8-sig"))


def candidates(event, video_id, config):
    for key, row in event["rows"].items():
        proposal = row.get("proposal") or {}
        if row.get("confidence") != "review" or proposal.get("id") != video_id:
            continue
        if str(row["id"]) != key or key in config["decisions"] or row.get("clip"):
            continue
        if row.get("previous") or re.search("hold|conflict|correction", row.get("reason",""), re.I):
            continue
        if not row.get("actual") or not isinstance(proposal.get("at"), int) or proposal["at"] < 0:
            continue
        yield row, proposal["at"]+5


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("event", type=Path, help="RoboCoach event JSON or a direct clip fixture")
    parser.add_argument("--id", required=True, help="Recording ID corresponding to this file")
    parser.add_argument("--layout", type=Path, default=root/"wave.json")
    parser.add_argument("--tessdata", type=Path, default=root/"tessdata")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--limit", type=int, default=60)
    parser.add_argument("--offset", type=int, default=0, help="Seconds added to predicted starts")
    parser.add_argument("--match", type=int, help="Scan just one match ID")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]{11}", args.id, re.ASCII) or args.limit < 1:
        parser.error("Expected a YouTube video ID and positive limit")
    event, layout = read_json(args.event), read_json(args.layout)
    config = read_json(root.parent/"replay-daily/config.json")
    if "direct" in event:
        direct = event["direct"]
        if direct["video"] != args.id:
            parser.error("Direct recording ID mismatch")
        jobs = [(direct["row"], direct["kickoff"])]
    else:
        jobs = list(candidates(event, args.id, config))
    if args.match is not None:
        jobs = [(r,t) for r,t in jobs if r["id"] == args.match]
    if not jobs:
        parser.error("No eligible timestamps for this recording. Check holds, match and video ID.")
    if not args.video.is_file() or args.out.exists():
        parser.error("Provide a local recording and a new output path")
    video = cv2.VideoCapture(str(args.video))
    fps = video.get(cv2.CAP_PROP_FPS)
    duration = video.get(cv2.CAP_PROP_FRAME_COUNT)/fps if fps else 0
    if not video.isOpened() or not math.isfinite(duration) or duration <= 0:
        parser.error("Unreadable video or missing duration")
    try:
        with PyTessBaseAPI(path=str(args.tessdata), lang="eng", psm=PSM.SINGLE_LINE) as ocr, args.out.open("x",encoding="utf8") as out:
            for row, predicted in jobs[:args.limit]:
                result = scan(video, ocr, layout, row, predicted+args.offset, duration)
                result.update(sku=event["sku"], video=args.id, actual=row["actual"], layout=args.layout.name)
                print(json.dumps(result), file=out, flush=True)
                print(row["id"], result["status"], result["reason"], result.get("suggested",""), flush=True)
    finally:
        video.release()


if __name__ == "__main__":
    main()
