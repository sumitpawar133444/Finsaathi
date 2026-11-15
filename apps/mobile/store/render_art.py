"""Renders FinSaathi's launcher PNGs and Play Store art with headless Edge or Chrome.

    python apps/mobile/store/render_art.py

Writes the legacy launcher icons (android/app/src/main/res/mipmap-*/ic_launcher.png; Android 8+ uses the adaptive
icon in mipmap-anydpi-v26), store/icon-512.png and store/feature-graphic.png. Needs httpx and websockets (both in
the API's dev requirements) and a browser: set CHROME_PATH if Edge isn't in its default place.
"""

import asyncio
import base64
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import httpx
import websockets

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "android" / "app" / "src" / "main" / "res"
FONTS = HERE.parents[1] / "website" / "src" / "assets" / "fonts"
BROWSER = os.environ.get("CHROME_PATH", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PORT = 9341

CYAN, NIGHT, RED = "#00B8F0", "#06132E", "#E5484D"
SHIELD = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 '
    '1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>'
    "</svg>"
)
MIC = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/>'
    '<path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>'
)
PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Anek; src: url('{fonts}/anek-latin.woff2') format('woff2'); font-weight: 100 900;
  font-stretch: 75% 100%; }}
@font-face {{ font-family: Inter; src: url('{fonts}/inter.woff2') format('woff2'); font-weight: 100 900; }}
html, body {{ margin: 0; background: transparent; }}
</style></head><body>{body}</body></html>"""


def icon(size: int, *, rounded: bool) -> str:
    radius = f"{round(size * 0.22)}px" if rounded else "0"
    mark = round(size * (0.58 if rounded else 0.5))
    return (
        f'<div style="width:{size}px;height:{size}px;background:{CYAN};border-radius:{radius};display:grid;'
        f'place-items:center"><div style="width:{mark}px;height:{mark}px">{SHIELD.format(color=NIGHT)}</div></div>'
    )


FEATURE = f"""<div style="width:1024px;height:500px;background:radial-gradient(circle at 78% 50%, #0b2a52 0, {NIGHT} 60%);
  color:white;position:relative;overflow:hidden;font-family:Inter">
  <div style="position:absolute;left:72px;top:64px;display:flex;align-items:center;gap:16px">
    <div style="width:56px;height:56px;border-radius:16px;background:{CYAN};display:grid;place-items:center">
      <div style="width:32px;height:32px">{SHIELD.format(color=NIGHT)}</div></div>
    <span style="font-family:Anek;font-weight:700;font-stretch:86%;font-size:40px">FinSaathi</span>
  </div>
  <div style="position:absolute;left:72px;top:176px;width:560px">
    <div style="font-family:Anek;font-weight:700;font-stretch:86%;font-size:76px;line-height:.98;letter-spacing:-.01em">
      Life happened?<br>Tell Saathi.</div>
    <div style="margin-top:22px;font-size:24px;line-height:1.35;color:#9fb2d1">
      One clear, approved plan for any money emergency.</div>
  </div>
  <div style="position:absolute;right:120px;top:110px;width:280px;height:280px;border-radius:50%;
    background:rgba(0,184,240,.08);display:grid;place-items:center">
    <div style="width:200px;height:200px;border-radius:50%;border:1.5px solid rgba(0,184,240,.35);display:grid;
      place-items:center">
      <div style="width:136px;height:136px;border-radius:50%;background:{RED};display:grid;place-items:center;
        box-shadow:0 20px 50px rgba(229,72,77,.35)"><div style="width:56px;height:56px">{MIC}</div></div>
    </div>
  </div>
</div>"""

JOBS: list[tuple[Path, int, int, str]] = [
    *(
        (RES / f"mipmap-{density}" / "ic_launcher.png", size, size, icon(size, rounded=True))
        for density, size in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192))
    ),
    (HERE / "icon-512.png", 512, 512, icon(512, rounded=False)),
    (HERE / "feature-graphic.png", 1024, 500, FEATURE),
]


async def render(ws_url: str) -> None:
    async with websockets.connect(ws_url, max_size=50_000_000) as ws:
        counter = 0

        async def send(method: str, **params: object) -> dict:
            nonlocal counter
            counter += 1
            mine = counter
            await ws.send(json.dumps({"id": mine, "method": method, "params": params}))
            while True:
                message = json.loads(await ws.recv())
                if message.get("id") == mine:
                    return message.get("result", {})

        await send("Page.enable")
        await send("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
        with tempfile.TemporaryDirectory() as tmp:
            for out, width, height, body in JOBS:
                page = Path(tmp, "art.html")
                page.write_text(PAGE.format(fonts=FONTS.as_uri(), body=body), encoding="utf-8")
                await send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
                await send("Page.navigate", url=page.as_uri())
                await asyncio.sleep(1.0)
                await send("Runtime.evaluate", expression="document.fonts.ready", awaitPromise=True)
                shot = await send("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": width, "height": height, "scale": 1})
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(base64.b64decode(shot["data"]))
                print(f"wrote {out.relative_to(HERE.parents[1])} ({width}x{height})")


def main() -> None:
    with tempfile.TemporaryDirectory() as profile:
        browser = subprocess.Popen(
            [BROWSER, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
             f"--user-data-dir={profile}", f"--remote-debugging-port={PORT}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                try:
                    targets = httpx.get(f"http://127.0.0.1:{PORT}/json/list").json()
                    page = next(t for t in targets if t["type"] == "page")
                    break
                except Exception:
                    time.sleep(0.2)
            else:
                raise SystemExit("The browser did not start; set CHROME_PATH.")
            asyncio.run(render(page["webSocketDebuggerUrl"]))
        finally:
            browser.terminate()
            browser.wait()


if __name__ == "__main__":
    main()
