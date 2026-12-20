"""Render docs/finger_interface.md as a self-contained page in docs/page/ (index.html + images)."""
import re
import shutil
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "page"
OUT.mkdir(exist_ok=True)
md = (ROOT / "docs" / "finger_interface.md").read_text()
for img in re.findall(r"\(\.\./figures/([\w.-]+)\)", md):
    shutil.copy(ROOT / "figures" / img, OUT / img)
md = md.replace("../figures/", "")
body = markdown.markdown(md, extensions=["tables", "fenced_code"])
title = "Finger interface at 45°"
html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="claude:search" content="Engineering note on how a solenoid finger on a horizontal carriage meets display bricks hinged at 45 degrees, and how to model that contact in SolidCraft. Section-view renders of set and reset strokes, a display-frame diagram of the finger path, a 3D interface view and command-script recipes. Also known as a mechanical flip-dot or flip-pixel actuator note.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Space+Grotesk:wght@600&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#ffffff,#0a0d18);--ink:light-dark(#111318,#e8ebf5);--zone:light-dark(#eef2ff,#141a33);--acc:#1240e0;--line:light-dark(#d5dbef,#28305a)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif;overflow-x:clip}}
header{{background:var(--acc);color:#fff;padding:28px 16px}}
header div,main{{max-width:960px;margin:0 auto}}
header h1{{font:600 clamp(30px,5vw,46px)/1.05 'Space Grotesk',Inter,sans-serif;margin:0 0 8px}}
header p{{margin:0;opacity:.9;max-width:70ch}}
main{{padding:8px 16px 64px}}
main>h1{{display:none}}
h2{{font:600 26px/1.15 'Space Grotesk',Inter,sans-serif;margin:44px 0 12px;padding-top:12px;border-top:2px solid var(--acc)}}
h3{{font:600 18px/1.3 Inter,sans-serif;margin:28px 0 8px}}
p,li{{max-width:72ch}}
img{{display:block;max-width:100%;height:auto;margin:18px 0 6px;border:1px solid var(--line);background:#fff}}
img+em,p>em:only-child{{font-size:14px}}
table{{border-collapse:collapse;width:100%;font-size:15px;margin:12px 0}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{background:var(--zone)}}
pre{{background:var(--zone);padding:14px;overflow-x:auto;font-size:13.5px;border-left:3px solid var(--acc)}}
code{{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.92em;overflow-wrap:anywhere}}
pre code{{overflow-wrap:normal}}
strong{{color:light-dark(#0b2fae,#9db4ff)}}
:root[data-theme=dark] strong{{color:#9db4ff}}:root[data-theme=light] strong{{color:#0b2fae}}
</style></head><body>
<header><div><h1>{title}</h1>
<p>How the actuator finger meets a brick hinged at 45°, and how to model it in SolidCraft. Mechanical display proof of concept.</p></div></header>
<main>
{body}
</main></body></html>"""
(OUT / "index.html").write_text(html)
print("wrote", OUT / "index.html")
