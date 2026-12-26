"""One bounded Windows pass. The scheduled task starts it every 15 minutes."""
import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/"local"
DB = DATA/"database"
REPO = "https://github.com/Therealbnaru/RoboCoach-Videos.git"
os.environ.update(OMP_THREAD_LIMIT="1", OPENBLAS_NUM_THREADS="1", GIT_TERMINAL_PROMPT="0",
                  GCM_INTERACTIVE="never", GIT_ASKPASS="")
sys.path[:0] = [str(ROOT/"vision"), str(DATA/"deps")]


def load(path, fallback=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else fallback


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2), encoding="utf8")
    tmp.replace(path)


def status(message, **details):
    save(DATA/"status.json", dict(updated=time.strftime("%Y-%m-%d %H:%M:%S"), state=message, **details))


def blocked():
    if (DATA/"PAUSE").exists():
        return "paused by user"
    power = (ctypes.c_ubyte * 12)()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(power) or power[0] != 1:
        return "battery or unknown AC status"
    mode = ctypes.c_int()
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(mode))
    if mode.value in (2,3,4,7):
        return "fullscreen, game or presentation"
    # Include windowed games. This is a local process-name check only.
    games = {"wow.exe","wowclassic.exe","wowclassict.exe","wowclassicb.exe",
             "valorant-win64-shipping.exe","cs2.exe","rocketleague.exe",
             "fortniteclient-win64-shipping.exe","league of legends.exe","javaw.exe"}
    games.update(str(x).lower() for x in load(DATA/"games.json", []))
    result = subprocess.run(["tasklist.exe","/FO","CSV","/NH"],capture_output=True,timeout=10)
    if result.returncode:
        return "could not check active games"
    names = {line.split('","',1)[0].strip('"').lower() for line in result.stdout.decode(errors="ignore").splitlines()}
    return "game active" if names & games else None


def git(folder,*args):
    p = subprocess.run(["git","-C",str(folder),*args],capture_output=True,timeout=100)
    if p.returncode:
        raise RuntimeError("git "+args[0]+" failed")
    return p.stdout.decode("utf8").strip()


def refresh():
    if not (DB/".git").exists():
        git(DATA,"clone","--depth=1","-b","replay-data",REPO,str(DB))
    # Shallow fetches cannot reliably check ancestry of an updated main.
    # Read both snapshots without moving a persistent tracking branch.
    git(DB,"fetch","--no-tags","--depth=1",REPO,"refs/heads/replay-data","refs/heads/main")
    heads = (DB/".git"/"FETCH_HEAD").read_text(encoding="utf8").splitlines()
    data, main = [line.split("\t")[0] for line in heads]
    git(DB,"switch","--detach",data)
    # Never run fetched code. Read only the current review configuration.
    config = json.loads(git(DB,"show",main+":replay-daily/config.json"))
    return config


def publish(state):
    # Send only numeric OCR evidence and match IDs. No local paths, images, or credentials.
    if (DATA/"NO_SYNC").exists():
        return "local only"
    evidence = {k:v["rows"] for k,v in state.items() if v.get("rows")}
    if not evidence:
        return "nothing to send"
    dest = DATA/"outbox"
    dest.mkdir(exist_ok=True)
    if not (dest/".git").exists():
        git(dest,"init","-b","ocr-local")
    save(dest/"evidence.json",evidence)
    git(dest,"add","--","evidence.json")
    if git(dest,"status","--porcelain","--","evidence.json"):
        git(dest,"-c","user.name=RoboCoach","-c","user.email=github-actions[bot]@users.noreply.github.com",
            "commit","-m","Record laptop OCR evidence","--","evidence.json")
    git(dest,"push",REPO,"HEAD:refs/heads/ocr-local")
    return "published to ocr-local"


def run():
    reason = blocked()
    if reason:
        status(reason)
        return
    import auto
    auto.cv2.setNumThreads(1)
    state = load(DATA/"progress.json",{})
    timing = load(DATA/"retry.json",{})
    now = int(time.time())
    status("checking replay-data")
    config = refresh()
    groups = auto.inventory(DB,config)
    for name in list(state):
        if name not in groups:
            del state[name]
            continue
        rows = state[name]["rows"]
        active = {str(row["id"]):auto.fingerprint(row,state[name]["source"]) for row,_ in groups[name]}
        state[name]["rows"] = {k:r for k,r in rows.items() if active.get(k)==r["key"]}
    files = {}
    assets = {}
    for name in groups:
        vid = name.split("_",1)[1]
        for ext in (".mp4",".mkv",".webm"):
            path = DATA/"recordings"/(vid+ext)
            if path.is_file() and time.time()-path.stat().st_mtime > 60:
                files[vid] = path
                st = path.stat()
                assets[vid] = sha256(f"{st.st_size}-{st.st_mtime_ns}".encode()).hexdigest()
                break
    stats = dict(eligible=sum(map(len,groups.values())), recordings=len(groups), local_files=len(files),
                 database=git(DB,"rev-parse","HEAD"), scanned=0, supported=0)
    if timing.get("public",0)>now or (DATA/"LOCAL_ONLY").exists():
        groups = {k:v for k,v in groups.items() if k.split("_",1)[1] in files}
    selection = auto.select(groups,state,assets,now)
    outcome = "no pending accessible footage"
    if selection:
        _,_,name,source,jobs = selection
        vid = name.split("_",1)[1]
        stats["video"] = vid
        current = state.get(name,{})
        if current.get("source") != source:
            current = {"source":source,"rows":{}}
        state[name]=current
        current.update(checked=now,retry=0)
        link = duration = problem = None
        if not blocked() and vid not in files:
            status("checking public stream",**stats)
            link,duration,problem = auto.public_url(vid)
        for row,predicted in jobs:
            reason = blocked()
            if reason or problem:
                break
            if not link and vid not in files:
                problem = "media_unavailable"
                break
            status("scanning",**stats)
            results,problem = auto.analyse([(row,predicted)],files.get(vid),link,duration)
            if results:
                item = results[str(row["id"])]
                item["key"] = auto.fingerprint(row,source)
                current["rows"][str(row["id"])] = item
                save(DATA/"progress.json",state)
                stats["scanned"] += 1
                stats["supported"] += int(item["status"]=="ocr_supported")
        if problem:
            current["retry"] = now+86400
            if problem=="sign_in_required":
                timing["public"]=now+86400
                save(DATA/"retry.json",timing)
        outcome = reason or problem or "pass completed"
    save(DATA/"progress.json",state)
    if not blocked():
        try:
            stats["sync"] = publish(state)
        except (RuntimeError,subprocess.TimeoutExpired):
            stats["sync"] = "pending locally, check Git push access"
    stats["saved_matches"] = sum(len(v["rows"]) for v in state.values())
    stats["public_retry_epoch"] = timing.get("public",0)
    status(outcome,**stats)


if __name__=="__main__":
    import msvcrt
    DATA.mkdir(exist_ok=True)
    with (DATA/"agent.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            sys.exit(0)
        try:
            run()
        except Exception as error:
            status("pass failed", error=type(error).__name__,line=__import__("traceback").extract_tb(error.__traceback__)[-1].lineno)
            sys.exit(1)
