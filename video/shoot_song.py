"""Draw the music video.   python video/shoot_song.py stills 5 12.5 ...  |  film SONG.wav"""
import glob, json, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
H = Path(__file__).resolve().parent
FPS, PARTS = 60, 15


def page(p):
    exe = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
    g = p.chromium.launch(executable_path=exe[-1] if exe else None).new_page(viewport=dict(width=1920, height=1080))
    g.on("pageerror", lambda e: print("ERROR", e))
    g.goto(f"file://{H}/song.html")
    g.evaluate("document.fonts.load('800 40px Archivo').then(() => document.fonts.ready).then(() => (fit(), 1))")
    return g


def part(k):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        g = page(p)
        n = round(g.evaluate("SONG.length") * FPS)
        f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-threads", "2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                              "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(H / "build" / f"s{k}.mp4")], stdin=subprocess.PIPE)
        for i in range(n * k // PARTS, n * (k + 1) // PARTS):
            g.evaluate(f"render({i / FPS})")
            f.stdin.write(g.screenshot(type="jpeg", quality=92))
        f.stdin.close()
        return f.wait()


if __name__ == "__main__":
    b = json.loads((H.parent / "song" / "beats.json").read_text())
    ks, last = [], -1
    for i, v in enumerate(b["kick"]):
        t = i / b["kick_fps"]
        if v > .3 and t - last > .2:
            ks.append(round(t, 3)); last = t
    lines = []
    for l in (H / "song_lines.txt").read_text().splitlines():
        if l.strip() and not l.startswith("#"):
            who, x, chip, note, ws = [v.strip() for v in l.split("|")]
            lines.append(dict(who=who, x=x, chip=chip, note=note, w=[[w.rsplit("@", 1)[0].replace("_", " "), float(w.rsplit("@", 1)[1])] for w in ws.split()]))
    (H / "build" / "song_data.js").write_text("const SONG = " + json.dumps(dict(length=114.8, kicks=ks, lines=lines)))
    print(len(ks), "kicks", len(lines), "lines")
    if sys.argv[1] == "stills":
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            g = page(p)
            for t in sys.argv[2:]:
                g.evaluate(f"render({t})"); g.screenshot(path=str(H / "build" / f"song_{float(t):06.2f}.png"))
    else:
        with ProcessPoolExecutor(PARTS) as pool:
            assert not any(pool.map(part, range(PARTS)))
        (H / "build" / "slist.txt").write_text("".join(f"file s{k}.mp4\n" for k in range(PARTS)))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(H / "build" / "slist.txt"), "-i", sys.argv[2], "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-t", "114.8", "-movflags", "+faststart", str(H / "build" / "song.mp4")], check=True)
