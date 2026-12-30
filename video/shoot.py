"""Draw the film.   python video/shoot.py stills 5 12.5 ...   or   python video/shoot.py film      (needs playwright, numpy and ffmpeg)"""
import json
import subprocess
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

H = Path(__file__).resolve().parent
FPS, PARTS = 30, 10


def page(p):
    import glob
    import os
    exe = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
    g = p.chromium.launch(executable_path=exe[-1] if exe else None).new_page(viewport=dict(width=1920, height=1080))
    g.on("pageerror", lambda e: print("ERROR", e))
    g.goto(f"file://{H}/film.html")
    g.evaluate("document.fonts.load('800 40px Archivo').then(() => document.fonts.ready).then(() => 1)")
    return g


def part(k):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        g = page(p)
        n = round(g.evaluate("LENGTH") * FPS)
        f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-threads", "2", "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                              "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(H / "build" / f"part{k}.mp4")], stdin=subprocess.PIPE)
        for i in range(n * k // PARTS, n * (k + 1) // PARTS):
            g.evaluate(f"render({i / FPS})")
            f.stdin.write(g.screenshot(type="jpeg", quality=95))
        f.stdin.close()
        return f.wait()


def sound(length, events):
    """Soft ticks when things appear, a low double knock for "I'd be guessing", over a very quiet pad."""
    import numpy as np
    sr = 48000
    out, rng = np.zeros(int(length * sr) + sr), np.random.default_rng(1)
    t = np.arange(len(out)) / sr
    for f, a in ((110, .010), (164.8, .007), (220, .005)):
        out += a * np.sin(2 * np.pi * f * t) * (.7 + .3 * np.sin(2 * np.pi * t / (7 + f / 50)))

    def hit(at, f, a, decay):
        n, i = int(sr * .5), int(at * sr)
        x = np.arange(n) / sr
        out[i:i + n] += a * np.sin(2 * np.pi * f * x) * np.exp(-x / decay) * np.minimum(1, x / .003)
    for at, kind in events:
        if kind == "scene":
            hit(at, 330, .05, .10)
        elif "gue" in kind:
            hit(at, 98, .30, .12), hit(at + .16, 82, .30, .16)
        elif "tag" in kind:
            hit(at, 523, .08, .12), hit(at + .08, 784, .06, .14)
        else:
            hit(at, 660, .035, .05)
    out = out[:int(length * sr)] * np.minimum(1, np.minimum(t, length - t)[:int(length * sr)] / .6).clip(0)
    with wave.open(str(H / "build" / "sound.wav"), "wb") as w:
        w.setparams((1, 2, sr, 0, "NONE", ""))
        w.writeframes((out.clip(-1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    (H / "build").mkdir(exist_ok=True)
    with sync_playwright() as p:
        g = page(p)
        length, events, caps = g.evaluate("[LENGTH, EVENTS, CAPTIONS]")
        for t in sys.argv[2:]:
            g.evaluate(f"render({t})")
            g.screenshot(path=str(H / "build" / f"still_{float(t):06.2f}.png"))
    print(f"{length:.1f} s", json.dumps([round(c[0], 1) for c in caps]))
    if sys.argv[1] == "film":
        stamp = lambda s: f"{int(s // 3600):02d}:{int(s // 60) % 60:02d}:{int(s) % 60:02d},{int(s * 1000) % 1000:03d}"
        (H / "captions.srt").write_text("\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{c}\n" for i, (a, b, c) in enumerate(caps, 1)))
        sound(length, events)
        with ProcessPoolExecutor(PARTS) as pool:
            assert not any(pool.map(part, range(PARTS)))
        (H / "build" / "list.txt").write_text("".join(f"file part{k}.mp4\n" for k in range(PARTS)))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(H / "build" / "list.txt"), "-i", str(H / "build" / "sound.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                        "-shortest", "-movflags", "+faststart", str(H / "build" / "can_we_pour_tomorrow.mp4")], check=True)
        print(H / "build" / "can_we_pour_tomorrow.mp4")
