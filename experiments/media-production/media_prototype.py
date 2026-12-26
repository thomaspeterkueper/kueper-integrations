"""Offline SME production pilot: fixed synthetic fixtures, no provider or social API."""
import argparse
import hashlib
import json
import math
import os
import random
import re
import shutil
import sqlite3
import subprocess
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

VERSION = "0.1.0"
ROOT = Path(__file__).resolve().parent
LIMIT = 3000
SCENES = ("arrival", "habitat", "outlook")
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def filehash(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_bytes(canonical(value) + b"\n")


def validate(plan):
    if plan.get("version") != VERSION or plan.get("id") != "noxia-synthetic-pilot":
        raise ValueError("unsupported fixed fixture")
    if plan.get("kind") != "fictional-concept" or plan.get("audio") != "silent":
        raise ValueError("only a silent fictional fixture is supported")
    if plan.get("format") != {"width": 1080, "height": 1920, "fps": 30} or plan.get("duration_seconds") != 20:
        raise ValueError("unsupported format or duration")
    if plan.get("source") != {"kind": "synthetic-fixture", "generator": "media_prototype.py",
            "rights": "original-procedural-graphics", "visibility": "restricted", "review": "pending"}:
        raise ValueError("unapproved source")
    shots = plan.get("shots", [])
    if not isinstance(shots, list) or len(shots) != 3:
        raise ValueError("three shots required")
    cursor = 0
    for shot, expected in zip(shots, SCENES):
        if (shot.get("id") != expected or type(shot.get("start")) is not int
            or type(shot.get("end")) is not int or shot["start"] != cursor
            or not 1 <= shot["end"] - cursor <= 10 or shot.get("evidence") != "fiction"):
            raise ValueError("invalid timeline/evidence")
        for field in ("title", "subtitle"):
            s = shot.get(field)
            if not isinstance(s, str) or not re.fullmatch(r"[\w äöüÄÖÜß.,!?|–-]{1,48}", s):
                raise ValueError("invalid fixture text")
        cursor = shot["end"]
    if cursor != 20:
        raise ValueError("timeline mismatch")
    return plan


def month():
    return datetime.now(ZoneInfo("Europe/Berlin")).strftime("%Y-%m")


class SimulationLedger:
    """Simulation namespace only. No real spending or dispatch is possible."""
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS simulation_reservations
            (id TEXT PRIMARY KEY, month TEXT NOT NULL, quote INTEGER NOT NULL,
             actual INTEGER, evidence TEXT, uncertain INTEGER NOT NULL DEFAULT 0)""")

    def close(self):
        self.db.close()

    @contextmanager
    def atomic(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        else:
            self.db.commit()

    @staticmethod
    def cents(value):
        if type(value) is not int or not 0 <= value <= 10**8:
            raise ValueError("integer EUR cents required")
        return value

    def status(self, period=None):
        p = period or month()
        spent = self.db.execute("SELECT COALESCE(SUM(actual),0) FROM simulation_reservations WHERE month=?", (p,)).fetchone()[0]
        held = self.db.execute("SELECT COALESCE(SUM(quote),0) FROM simulation_reservations WHERE actual IS NULL").fetchone()[0]
        uncertain = self.db.execute("SELECT COUNT(*) FROM simulation_reservations WHERE actual IS NULL AND uncertain=1").fetchone()[0]
        return {"mode": "simulation-only", "month": p, "limit_cents": LIMIT,
                "billing_hold": bool(uncertain),
                "settled_cents": spent, "reserved_cents": held,
                "available_cents": LIMIT - spent - held, "external_generation": False}

    def reserve(self, key, quote, *, confirmed=False):
        self.cents(quote)
        if confirmed is not True or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", key):
            raise ValueError("explicit simulation confirmation and job id required")
        with self.atomic():
            p = month()
            old = self.db.execute("SELECT month,quote,actual,uncertain FROM simulation_reservations WHERE id=?", (key,)).fetchone()
            if old:
                if old[0] != p or old[1] != quote or old[2] is not None:
                    raise ValueError("conflicting or settled job")
                return not bool(old[3])  # idempotent lookup only; no second dispatch
            state = self.status(p)
            if state["billing_hold"] or quote > state["available_cents"]:
                return False
            self.db.execute("INSERT INTO simulation_reservations VALUES(?,?,?,NULL,NULL,0)", (key,p,quote))
            return True

    def mark_uncertain(self, key):
        with self.atomic():
            if self.db.execute("UPDATE simulation_reservations SET uncertain=1 WHERE id=? AND actual IS NULL", (key,)).rowcount != 1:
                raise ValueError("unknown or settled job")

    def reconcile(self, key, actual, *, evidence, terminal_confirmed=False):
        self.cents(actual)
        if terminal_confirmed is not True or not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("terminal evidence required")
        with self.atomic():
            # If the provider exceeded a quote, retain the actual and block future reservations.
            if self.db.execute("UPDATE simulation_reservations SET actual=?,evidence=? WHERE id=? AND actual IS NULL",
                               (actual,evidence,key)).rowcount != 1:
                raise ValueError("unknown or settled job")


class OfflineProvider:
    name = "local-procedural-fixture"
    def quote(self, plan):
        validate(plan)
        return {"provider": self.name, "currency": "EUR", "max_cents": 0, "external": False}
    def submit(self, plan, target):
        validate(plan)
        for shot in plan["shots"]:
            art(shot["id"], target / (shot["id"] + ".ppm"))


def art(scene, path):
    """Original, deliberately illustrative lunar concept. No external assets."""
    w, h = 540, 960
    rng = random.Random(261226 + SCENES.index(scene))
    pixels = bytearray(w*h*3)
    for y in range(h):
        t = y/h
        color = (int(8+12*t), int(18+17*t), int(33+20*t))
        pixels[y*w*3:(y+1)*w*3] = bytes(color)*w

    def rect(x0,y0,x1,y1,c):
        x0,x1=max(0,x0),min(w,x1)
        for y in range(max(0,y0),min(h,y1)):
            pixels[(y*w+x0)*3:(y*w+x1)*3] = bytes(c)*(x1-x0)
    def circle(cx,cy,r,c):
        for y in range(max(0,cy-r),min(h,cy+r+1)):
            d=int(math.sqrt(max(0,r*r-(y-cy)**2)))
            rect(cx-d,y,cx+d+1,y+1,c)
    def ridge(points, shade):
        for (x0,y0),(x1,y1) in zip(points,points[1:]):
            for x in range(x0,x1):
                y=int(y0+(y1-y0)*(x-x0)/(x1-x0))
                rect(x,y,x+1,h,shade)
    for _ in range(125):
        x,y=rng.randrange(w),rng.randrange(510)
        b=rng.randrange(85,185)
        circle(x,y,1 if b<160 else 2,(b,b,min(255,b+25)))
    if scene == "arrival":
        circle(391,300,102,(22,49,76))
        circle(384,295,91,(45,92,122))
        circle(366,268,69,(68,128,152))
        for x,y,r in [(351,253,18),(403,282,24),(365,315,20),(428,326,14)]:
            circle(x,y,r,(93,151,137))
    else:
        circle(420,285,45,(193,202,210))
        circle(438,269,41,(14,26,44))
    ridge([(0,630),(81,570),(160,606),(238,545),(334,610),(453,560),(540,612)],(48,57,70))
    ridge([(0,665),(125,615),(230,680),(361,615),(540,655)],(70,78,88))
    ridge([(0,735),(120,692),(250,720),(375,684),(540,747)],(93,101,110))
    # A low geometric habitat, solar arrays and stylised illuminated windows.
    x = 70 if scene == "arrival" else 115
    y = 665 if scene != "outlook" else 640
    scale = 1 if scene == "arrival" else 2
    circle(x+59*scale,y,41*scale,(111,131,145))
    rect(x,y,x+118*scale,y+45*scale,(133,149,158))
    rect(x+5,y+5,x+113*scale,y+10,(201,216,218))
    for k in range(4):
        rect(x+12+k*25*scale,y+14,x+26+k*25*scale,y+31*scale,(32,64,78))
        rect(x+14+k*25*scale,y+16,x+24+k*25*scale,y+20,(246,181,103))
    rect(x+42*scale,y+45*scale,x+76*scale,y+54*scale,(51,61,73))
    for sx in (365,430):
        rect(sx,635,sx+56,668,(26,49,75))
        for gx in range(sx+4,sx+56,13):
            rect(gx,638,gx+1,665,(105,143,169))
        rect(sx+26,668,sx+30,685,(152,167,174))
    for _ in range(120):
        x,y=rng.randrange(w),rng.randrange(752,h)
        c=rng.randrange(78,116)
        rect(x,y,min(w,x+rng.randrange(2,10)),y+1,(c,c+3,c+8))
    # Dark caption band; text is applied after zoom by FFmpeg.
    rect(0,0,w,5,(79,182,183))
    path.write_bytes(f"P6\n{w} {h}\n255\n".encode()+pixels)


def tools():
    found = {name: shutil.which(name) for name in ("ffmpeg","ffprobe")}
    if not all(found.values()) or not FONT.is_file() or not BOLD.is_file():
        raise RuntimeError("local FFmpeg/ffprobe and DejaVu Sans fonts required")
    return found


def run(argv, cwd, timeout=180):
    # Fixed executable/argv; no shell, no user-supplied FFmpeg options or URLs.
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(cwd)}
    return subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=timeout)


def stamp(seconds):
    return f"00:00:{seconds:02d}.000"


def render(out):
    plan = validate(load_json(ROOT / "fixture.json"))
    bins = tools()
    out = Path(out).absolute()
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    write_json(out/"storyboard.json",plan)
    provider=OfflineProvider()
    quote=provider.quote(plan)
    provider.submit(plan,out)
    filters=[]
    args=[bins["ffmpeg"],"-nostdin","-hide_banner","-loglevel","error","-n","-filter_complex_threads","1"]
    for shot in plan["shots"]:
        sid=shot["id"]
        args += ["-protocol_whitelist","file","-f","image2","-i",sid+".ppm"]
        (out/(sid+"-title.txt")).write_text(shot["title"],encoding="utf-8")
        (out/(sid+"-subtitle.txt")).write_text(shot["subtitle"],encoding="utf-8")
    for i,shot in enumerate(plan["shots"]):
        sid=shot["id"]; frames=(shot["end"]-shot["start"])*30
        filters.append(f"[{i}:v]scale=1080:1920,zoompan=z='1+0.00012*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1080x1920:fps=30,"
            f"drawbox=x=72:y=104:w=100:h=6:color=0x65d4d0:t=fill,"
            f"drawtext=fontfile={BOLD}:text=NOXIA:fontsize=36:fontcolor=0xb3dedf:x=72:y=130,"
            f"drawtext=fontfile={BOLD}:textfile={sid}-title.txt:expansion=none:fontsize=58:fontcolor=white:x=72:y=1440:box=1:boxcolor=0x101b2c@0.80:boxborderw=20,"
            f"drawtext=fontfile={FONT}:textfile={sid}-subtitle.txt:expansion=none:fontsize=32:fontcolor=0xd4e7ed:x=72:y=1545,"
            f"drawtext=fontfile={FONT}:text=KONZEPTSTUDIE / NICHT SPIELGRAFIK:fontsize=23:fontcolor=0xb3c3cf:x=72:y=1745,"
            f"setsar=1,format=yuv420p[v{i}]")
    filters.append("[v0][v1][v2]concat=n=3:v=1:a=0[v]")
    args += ["-filter_complex",";".join(filters),"-map","[v]","-an","-c:v","libx264","-preset","fast",
             "-crf","23","-threads","2","-movflags","+faststart","-map_metadata","-1","preview.mp4"]
    run(args,out)
    probe=json.loads(run([bins["ffprobe"],"-v","error","-protocol_whitelist","file","-show_streams","-show_format","-of","json","preview.mp4"],out).stdout)
    stream=probe["streams"]
    if len(stream)!=1 or stream[0]["codec_name"]!="h264" or stream[0]["width"]!=1080 or stream[0]["height"]!=1920 or stream[0]["r_frame_rate"]!="30/1" or abs(float(probe["format"]["duration"])-20)>0.05:
        raise RuntimeError("render failed technical validation")
    vtt="WEBVTT\n\n"+"\n\n".join(f"{stamp(s['start'])} --> {stamp(s['end'])}\n{s['title']}\n{s['subtitle']}" for s in plan["shots"])+"\n"
    (out/"captions.vtt").write_text(vtt,encoding="utf-8")
    run([bins["ffmpeg"],"-nostdin","-v","error","-n","-protocol_whitelist","file","-i","preview.mp4","-frames:v","1","poster.png"],out)
    version=run([bins["ffmpeg"],"-version"],out).stdout.decode().splitlines()[0]
    manifest={"version":VERSION,"job":plan["id"],"media_id":None,"plan_sha256":digest(canonical(plan)),
              "source_sha256":filehash(ROOT/"fixture.json"),"generator_sha256":filehash(Path(__file__)),
              "provider":quote,"ffmpeg":version,"fonts":{"regular":filehash(FONT),"bold":filehash(BOLD)},
              "format":{"width":1080,"height":1920,"fps":30,"duration_seconds":20,"audio":"none"},
              "rights":plan["source"],"publication":"blocked-pending-review","actual_api_cents":0,
              "artifacts":{p.name:filehash(p) for p in sorted(out.iterdir()) if p.is_file()}}
    write_json(out/"manifest.json",manifest)
    return manifest


def review_export(root, *, expected_manifest_hash, expected_video_hash, channel, caption, confirmed=False):
    """Record operator intent only; never authorize real publication or create network traffic."""
    if confirmed is not True or channel not in ("instagram","youtube","website") or not caption.strip():
        raise ValueError("explicit review confirmation, channel and caption required")
    root=Path(root)
    manifest_path=root/"manifest.json"
    if filehash(manifest_path)!=expected_manifest_hash:
        raise ValueError("manifest changed")
    m=load_json(manifest_path)
    if m["publication"]!="blocked-pending-review" or m["rights"]["review"]!="pending":
        raise ValueError("unexpected review state")
    if m["artifacts"]["preview.mp4"]!=expected_video_hash:
        raise ValueError("video identity mismatch")
    expected={"storyboard.json","preview.mp4","captions.vtt","poster.png"}
    for scene in SCENES:
        expected.update({scene+".ppm",scene+"-title.txt",scene+"-subtitle.txt"})
    if set(m["artifacts"])!=expected:
        raise ValueError("unexpected artifact set")
    for name,sha in m["artifacts"].items():
        if not (root/name).is_file() or (root/name).is_symlink() or filehash(root/name)!=sha:
            raise ValueError("artifact missing or modified")
    record={"mode":"review-intent-only","manifest_sha256":expected_manifest_hash,"video_sha256":expected_video_hash,
            "channel":channel,"caption":caption,"publication_allowed":False,"rights_review":"pending"}
    with open(root/"review-intent.json","xb") as f:
        f.write(canonical(record)+b"\n")
    return record


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True)
    r=s.add_parser("render"); r.add_argument("out",type=Path)
    q=s.add_parser("quote")
    b=s.add_parser("sim-budget"); b.add_argument("database",type=Path)
    a=s.add_parser("review-intent"); a.add_argument("root",type=Path); a.add_argument("--manifest-sha",required=True)
    a.add_argument("--video-sha",required=True); a.add_argument("--channel",required=True); a.add_argument("--caption",required=True)
    a.add_argument("--confirmed",action="store_true",required=True)
    args=p.parse_args()
    if args.action=="render": result=render(args.out)
    elif args.action=="quote": result=OfflineProvider().quote(load_json(ROOT/"fixture.json"))
    elif args.action=="sim-budget":
        ledger=SimulationLedger(args.database)
        try: result=ledger.status()
        finally: ledger.close()
    else: result=review_export(args.root,expected_manifest_hash=args.manifest_sha,expected_video_hash=args.video_sha,
                    channel=args.channel,caption=args.caption,confirmed=args.confirmed)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
