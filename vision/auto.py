"""Join discovery proposals to footage. Never change the match catalog."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

from scan import candidates, read_json, scan, cv2, PyTessBaseAPI, PSM

ROOT = Path(__file__).resolve().parent
ID = re.compile(r"[A-Za-z0-9_-]{11}")
SKU = re.compile(r"(RE-V5RC|VE-V5)-26-[0-9]{4,6}")
BATCH = 12
PROFILE = sha256((ROOT/"wave.json").read_bytes() + (ROOT/"scan.py").read_bytes()).hexdigest()


def inventory(database, config):
    groups = {}
    for sku, entry in read_json(database/"catalog.json")["events"].items():
        if not SKU.fullmatch(sku) or not entry.get("review"):
            continue
        event = read_json(database/(sku+".json"))
        if event["sku"] != sku or event.get("schema") != 1:
            raise ValueError("Unexpected event file")
        ids = {r["proposal"]["id"] for r in event["rows"].values() if r.get("proposal")}
        for vid in sorted(ids):
            if not ID.fullmatch(vid):
                continue
            jobs = sorted(candidates(event, vid, config), key=lambda j: j[1])
            if jobs:
                groups[sku+"_"+vid] = jobs
    return groups


def fingerprint(row, source):
    fields = [row.get(k) for k in ("id","name","red","blue","actual","division","proposal")]
    return sha256(json.dumps([fields,source,PROFILE],sort_keys=True).encode()).hexdigest()[:24]


def select(groups, state, assets, now, requested=""):
    options = []
    for name, jobs in groups.items():
        vid = name.split("_",1)[1]
        if requested and requested != vid:
            continue
        asset = assets.get(vid)
        source = str(asset or "public")
        previous = state.get(name,{})
        if previous.get("source") != source:
            previous = {}
        done = previous.get("rows",{})
        todo = [(r,t) for r,t in jobs if done.get(str(r["id"]),{}).get("key") != fingerprint(r,source)]
        if not todo:
            continue
        if not requested and previous.get("retry",0) > now:
            continue
        options.append((not bool(asset),previous.get("checked",0),name,source,todo[:BATCH]))
    return min(options,default=None)


def public_url(vid):
    # No cookies, sign-in, JS challenge solvers or alternative clients.
    p = subprocess.run(["yt-dlp","--ignore-config","--no-cache-dir","--no-playlist",
                        "--no-js-runtimes","--no-warnings","--retries","0","--socket-timeout","10",
                        "-f","bestvideo[height<=1080][protocol=https]","--print","%(duration)s","-g",
                        "https://www.youtube.com/watch?v="+vid],
                       capture_output=True,text=True,timeout=65)
    if p.returncode:
        return None, None, "sign_in_required" if "sign in" in p.stderr.lower() else "media_unavailable"
    lines = p.stdout.splitlines()
    url = next((s for s in lines if s.startswith("https://")), "")
    duration = next((float(s) for s in lines if re.fullmatch(r"\d+(\.\d+)?",s)),0)
    if not (urlsplit(url).hostname or "").endswith(".googlevideo.com") or not 0 < duration <= 86400:
        return None, None, "unsupported_media"
    return url,duration,None


def excerpt(url, start, dest):
    # Only a short silent window. The temporary signed URL must never reach logs.
    process = subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y",
        "-protocol_whitelist","https,tls,tcp","-ss",str(start),"-i",url,"-t","28",
        "-an","-sn","-dn","-vf","fps=2","-c:v","mpeg4","-q:v","2",str(dest)],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=50)
    return process.returncode == 0


def analyse(jobs, path, link, length):
    results = {}
    layout = read_json(ROOT/"wave.json")
    with tempfile.TemporaryDirectory() as temp, PyTessBaseAPI(
            path=str(ROOT/"tessdata"),lang="eng",psm=PSM.SINGLE_LINE) as api:
        for row, predicted in jobs:
            origin = 0
            if link:
                origin = max(0,predicted-5)
                path = Path(temp)/"window.mp4"
                if not excerpt(link,origin,path):
                    return results,"frame_fetch_failed"
            v = cv2.VideoCapture(str(path))
            try:
                fps = v.get(cv2.CAP_PROP_FPS)
                if not v.isOpened() or not fps:
                    return results,"decode_failed"
                duration = length if link else v.get(cv2.CAP_PROP_FRAME_COUNT)/fps
                result = scan(v,api,layout,row,predicted,duration,origin)
            finally:
                v.release()
            if not result["samples"]:
                return results,"no_frames"
            # Retain only the observations needed to audit the comparison.
            item = {k:result[k] for k in ("status","reason","kickoff","drift","suggested","supporting_frames") if k in result}
            item["frames"] = len(result["samples"])
            item["clock"] = [[s["second"],s["timer"]] for s in result["samples"]
                             if s["phase"]=="AUTONOMOUS" and re.fullmatch(r"0:[01]\d",s["timer"])]
            results[str(row["id"])] = item
    return results,None


def main():
    now = int(time.time())
    groups = inventory(Path("database"),read_json(ROOT.parent/"replay-daily/config.json"))
    state = read_json("state/status.json") if Path("state/status.json").exists() else {}
    assets = {x["name"][:-4]:x["id"] for x in read_json("assets.json")
              if x["name"].endswith(".mp4") and ID.fullmatch(x["name"][:-4])}
    request = os.getenv("VIDEO","")
    if request and not ID.fullmatch(request):
        raise ValueError("Invalid video ID")
    pick = select(groups,state,assets,now,request)
    def summary(msg):
        print(msg,flush=True)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
                print(msg,file=f)
    summary(f'{sum(map(len,groups.values()))} eligible proposals across {len(groups)} event recordings.')
    if not pick:
        summary("No pending matches for this selection. Completed and deferred work skipped.")
        return
    _,_,name,source,jobs = pick
    vid = name.split("_",1)[1]
    results,problem,link,length = {},None,None,None
    try:
        if vid in assets:
            # Only a public asset attached by repository maintainers.
            import urllib.request
            with urllib.request.urlopen("https://github.com/Therealbnaru/RoboCoach-Videos/releases/download/ocr-inputs/"+vid+".mp4",timeout=45) as src, open("recording.mp4","xb") as out:
                import shutil
                shutil.copyfileobj(src,out)
        else:
            link,length,problem = public_url(vid)
        if not problem:
            results,problem = analyse(jobs,Path("recording.mp4"),link,length)
    except (OSError,subprocess.TimeoutExpired):
        problem = "media_request_failed"
    for row,_ in jobs:
        item = results.get(str(row["id"]))
        if item:
            item["key"] = fingerprint(row,source)
    supported = sum(r["status"]=="ocr_supported" for r in results.values())
    summary(f'{name} — scanned {len(results)}, supported {supported}, review {len(results)-supported}. Outcome {problem or "processed"}. No approvals.')
    patch = dict(name=name,source=source,checked=now,retry=now+86400 if problem else 0,
                 issue=problem,rows=results)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:
            print("patch="+json.dumps(patch,separators=(",",":")),file=f)
    else:
        print(json.dumps(patch))


if __name__=="__main__":
    main()
