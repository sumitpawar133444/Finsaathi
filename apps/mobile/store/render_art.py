"""Renders FinSaathi's brand files from the official logo with headless Edge or Chrome.

    python apps/mobile/store/render_art.py

The sources are docs/Design/finsaathi-logo.svg (the companion S and the wordmark) and the app icon
docs/Design/finsaathi-app-icon-1024.png: the logo's S at about 3.5x, centred on a navy square with 229px corners. The
brand sheet (docs/Design/finsaathi-brand-sheet.png) keeps navy on light surfaces and reverses it to white on dark
ones; cyan never changes. This writes:

- the SVGs the apps use: the logo and the S alone, navy and reversed, in website/src/assets/brand/ and
  mobile/assets/brand/, and the app icon as a vector favicon (website/public/favicon.svg);
- the website's PNG icons (favicon-32, apple-touch-icon, icon-192, icon-512 in website/public/);
- the Android launcher: adaptive foreground (the S inside the 66dp safe zone, on the navy background colour in
  res/values/ic_launcher_colors.xml) and monochrome layers, and the legacy mipmap-*/ic_launcher.png;
- the iOS AppIcon.appiconset (full-bleed and without alpha, as App Store Connect requires);
- store/icon-512.png and store/feature-graphic.png.

Needs httpx, websockets and Pillow (all in the API's environment) and a browser: set CHROME_PATH if Edge isn't in
its default place.
"""

import asyncio
import base64
import io
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

import httpx
import websockets
from PIL import Image

HERE = Path(__file__).resolve().parent
MOBILE = HERE.parent
APPS = MOBILE.parent
DESIGN = APPS.parent / "docs" / "Design"
WEB = APPS / "website"
RES = MOBILE / "android" / "app" / "src" / "main" / "res"
APP_ICON_SET = MOBILE / "ios" / "Runner" / "Assets.xcassets" / "AppIcon.appiconset"
FONTS = WEB / "src" / "assets" / "fonts"
BROWSER = os.environ.get("CHROME_PATH", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PORT = 9341

NAVY, CYAN, WHITE = "#0A1F44", "#00B8F0", "#FFFFFF"
NIGHT, RED = "#06132E", "#E5484D"

SOURCE = re.sub(
    r"<metadata>.*?</metadata>", "", (DESIGN / "finsaathi-logo.svg").read_text(encoding="utf-8"), flags=re.S
)
SHAPES = SOURCE[re.search(r"<svg[^>]*>", SOURCE).end() : SOURCE.rindex("</svg>")]  # type: ignore[union-attr]
MARK = "".join(re.findall(r'<path [^>]*stroke="[^"]+"[^>]*/>', SHAPES))  # the S: two stroked arcs
LOGO_BOX = (35, 22, 973, 196)  # the logo's ink: x 36-1007, y 23-217
MARK_BOX = (35, 22, 116, 196)
MARK_CENTRE = (93, 120)
ICON_SCALE, ICON_RADIUS = 3.495, 229  # the S and the corner radius on the 1024px app icon (fitted to its PNG)


def svg(box: tuple[float, float, float, float], body: str) -> str:
    x, y, w, h = box
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w}" height="{h}">{body}</svg>\n'


def reversed_(body: str) -> str:
    return body.replace(NAVY, WHITE)


def s_mark(size: float, scale: float, *, mono: bool = False) -> str:
    """The reversed S centred on a size x size canvas; `mono` makes both arcs white (Android's themed icon)."""
    body = reversed_(MARK).replace(CYAN, WHITE) if mono else reversed_(MARK)
    cx, cy = MARK_CENTRE
    return f'<g transform="translate({size / 2:g} {size / 2:g}) scale({scale:g}) translate({-cx} {-cy})">{body}</g>'


def app_icon(*, rounded: bool) -> str:
    rect = f'<rect width="1024" height="1024" rx="{ICON_RADIUS if rounded else 0}" fill="{NAVY}"/>'
    return svg((0, 0, 1024, 1024), rect + s_mark(1024, ICON_SCALE))


def adaptive_layer(*, mono: bool) -> str:
    """108dp layer; the icon's 1024px square maps to the 72dp a launcher shows, so the S stays in the safe zone."""
    return svg((0, 0, 108, 108), s_mark(108, ICON_SCALE * 72 / 1024, mono=mono))


LOGO, LOGO_WHITE = svg(LOGO_BOX, SHAPES), svg(LOGO_BOX, reversed_(SHAPES))
SVG_FILES: dict[Path, str] = {
    WEB / "src" / "assets" / "brand" / "finsaathi-logo.svg": LOGO,
    WEB / "src" / "assets" / "brand" / "finsaathi-logo-white.svg": LOGO_WHITE,
    WEB / "src" / "assets" / "brand" / "finsaathi-mark.svg": svg(MARK_BOX, MARK),
    WEB / "src" / "assets" / "brand" / "finsaathi-mark-white.svg": svg(MARK_BOX, reversed_(MARK)),
    WEB / "public" / "favicon.svg": app_icon(rounded=True),
    MOBILE / "assets" / "brand" / "finsaathi-logo-white.svg": LOGO_WHITE,
}


def picture(markup: str, width: float, height: float) -> str:
    data = base64.b64encode(markup.encode()).decode()
    return (
        f'<img src="data:image/svg+xml;base64,{data}" alt="" style="width:{width}px;height:{height}px;display:block">'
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

FEATURE = f"""<div style="width:1024px;height:500px;
  background:radial-gradient(circle at 78% 50%, #0b2a52 0, {NIGHT} 60%);
  color:white;position:relative;overflow:hidden;font-family:Inter">
  <div style="position:absolute;left:72px;top:64px">{picture(LOGO_WHITE, 56 * 973 / 196, 56)}</div>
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

Job = tuple[Path, int, int, str, bool]  # output, width, height, page body, opaque


def square(out: Path, px: int, markup: str, *, opaque: bool) -> Job:
    return (out, px, px, picture(markup, px, px), opaque)


def per_density(dp: int) -> list[tuple[str, int]]:
    return [(d, round(dp * m)) for d, m in (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4))]


def ios_sizes() -> dict[str, int]:
    images = json.loads((APP_ICON_SET / "Contents.json").read_text(encoding="utf-8"))["images"]
    return {i["filename"]: round(float(i["size"].split("x")[0]) * int(i["scale"][0])) for i in images}


ROUNDED, FULL_BLEED = app_icon(rounded=True), app_icon(rounded=False)
JOBS: list[Job] = [
    *(square(RES / f"mipmap-{d}" / "ic_launcher.png", px, ROUNDED, opaque=False) for d, px in per_density(48)),
    *(
        square(RES / f"drawable-{d}" / f"ic_launcher_{layer}.png", px, adaptive_layer(mono=mono), opaque=False)
        for d, px in per_density(108)
        for layer, mono in (("foreground", False), ("monochrome", True))
    ),
    *(square(APP_ICON_SET / name, px, FULL_BLEED, opaque=True) for name, px in ios_sizes().items()),
    square(WEB / "public" / "favicon-32.png", 32, ROUNDED, opaque=False),
    square(WEB / "public" / "icon-192.png", 192, ROUNDED, opaque=False),
    square(WEB / "public" / "icon-512.png", 512, ROUNDED, opaque=False),
    square(WEB / "public" / "apple-touch-icon.png", 180, FULL_BLEED, opaque=True),
    square(HERE / "icon-512.png", 512, FULL_BLEED, opaque=True),
    (HERE / "feature-graphic.png", 1024, 500, FEATURE, True),
]


def save_png(out: Path, data: bytes, *, opaque: bool) -> None:
    image = Image.open(io.BytesIO(data))
    image = image.convert("RGB") if opaque else image.convert("RGBA")
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, optimize=True)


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
            for out, width, height, body, opaque in JOBS:
                page = Path(tmp, "art.html")
                page.write_text(PAGE.format(fonts=FONTS.as_uri(), body=body), encoding="utf-8")
                await send(
                    "Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False
                )
                await send("Page.navigate", url=page.as_uri())
                await asyncio.sleep(0.6)
                await send("Runtime.evaluate", expression="document.fonts.ready", awaitPromise=True)
                shot = await send(
                    "Page.captureScreenshot",
                    format="png",
                    clip={"x": 0, "y": 0, "width": width, "height": height, "scale": 1},
                )
                save_png(out, base64.b64decode(shot["data"]), opaque=opaque)
                print(f"wrote {out.relative_to(APPS)} ({width}x{height})")


def main() -> None:
    for out, markup in SVG_FILES.items():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markup, encoding="utf-8", newline="\n")
        print(f"wrote {out.relative_to(APPS)}")
    with tempfile.TemporaryDirectory() as profile:
        browser = subprocess.Popen(
            [
                BROWSER,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--no-first-run",
                f"--user-data-dir={profile}",
                f"--remote-debugging-port={PORT}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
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
