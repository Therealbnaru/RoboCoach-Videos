"""Scan a directory of authorized recordings named by their YouTube IDs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from scan import candidates, read_json

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("recordings", type=Path)
    p.add_argument("database", type=Path, help="Local replay-data checkout")
    p.add_argument("output", type=Path, help="New report directory")
    p.add_argument("--layout", type=Path, default=ROOT/"wave.json")
    args = p.parse_args()
    catalog = read_json(args.database/"catalog.json")
    config = read_json(ROOT.parent/"replay-daily/config.json")
    if not args.recordings.is_dir():
        p.error("Missing recordings directory")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {"scanned":0,"supported":0,"review":0,"missing":[],"failed":[]}
    for sku, entry in catalog["events"].items():
        if not entry.get("review") or not re.fullmatch(r"(RE-V5RC|VE-V5)-26-[0-9]{4,6}",sku):
            continue
        path = args.database/(sku+".json")
        event = read_json(path)
        if event["sku"] != sku:
            raise ValueError("Wrong event file")
        ids = {r["proposal"]["id"] for r in event["rows"].values() if r.get("proposal")}
        for video_id in sorted(ids):
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}",video_id):
                continue
            count = len(list(candidates(event,video_id,config)))
            if not count:
                continue
            name = sku+"_"+video_id
            video = next((args.recordings/(video_id+ext) for ext in (".mp4",".webm",".mkv")
                          if (args.recordings/(video_id+ext)).is_file()), None)
            if video is None:
                report["missing"].append({"sku":sku,"video":video_id,"matches":count})
                continue
            out = args.output/(name+".jsonl")
            job = subprocess.run([sys.executable,str(ROOT/"scan.py"),str(video),str(path),
                                  "--id="+video_id,"--limit",str(count),"--layout",str(args.layout),"--out",str(out)])
            if job.returncode:
                report["failed"].append(name)
                continue
            for line in out.read_text(encoding="utf8").splitlines():
                report["scanned"] += 1
                report["supported" if json.loads(line)["status"]=="ocr_supported" else "review"] += 1
    (args.output/"summary.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print("Scanned",report["scanned"],"supported",report["supported"],"review",report["review"],
          "missing recordings",len(report["missing"]))
    if report["failed"]:
        sys.exit("Some recordings failed. See summary.json")


if __name__ == "__main__":
    main()
