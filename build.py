"""Makes index.html from the real camera page. Usage: python build.py path/to/camera_app"""
import json
import re
import sys
from pathlib import Path

app = Path(sys.argv[1])
page = re.search(r'R"HTML\((.*)\)HTML"', (app / "page.h").read_text(encoding="utf-8"), re.S)[1]
code = (app / "camera_app.ino").read_text(encoding="utf-8")
start = {"size": 2, "q": 12, "auto_exposure": 1, "night": 0, "exposure": 300, "auto_gain": 1, "white_balance": 1, "lens_fix": 1, "white_pixels": 1, "xclk": 12}
controls = []
for m in re.finditer(r'\{"(\w+)", "([^"]+)", (-?\d+), (\d+),(.*?)(true|false)\},', code[code.index("CONTROLS[] = {"):], re.S):
    options = re.search(r'R"~\((.*?)\)~"', m[5])
    controls.append({"name": m[1], "label": m[2], "min": int(m[3]), "max": int(m[4]), "value": start.get(m[1], 0), "advanced": m[6] == "true",
                     **({"options": json.loads(options[1])} if options else {})})
assert len(controls) == 22, len(controls)
version = re.search(r'APP_VERSION "([^"]+)"', code)[1]

def swap(old, new):
    global page
    assert old in page, old
    page = page.replace(old, new, 1)

swap("$('video').src = '/stream?t=' + Date.now()", "demo.play($('video'))")
swap("$('video').removeAttribute('src')", "demo.stop()")
swap("<title>ESP32 camera</title>", "<title>ESP32 camera, live demo</title>")
swap("</style>", ".note{flex:1 1 100%;margin:0;padding:10px 16px;background:#1f3147;box-sizing:border-box}.note a{color:#9cf}\n</style>")
swap("<main>", '<p class="note">This is the page the camera board serves, running without the board. Your browser draws the picture, and every button and slider works. '
     '<a href="https://github.com/harshitrajchaurasia/esp32-s3-cam-streaming">Read the code</a></p>\n<main>')
swap("<script>", f"<script>window.CONTROLS = {json.dumps(controls)}; window.VERSION = {json.dumps(version)};</script>\n<script src=\"demo.js\"></script>\n<script>")
Path(__file__).with_name("index.html").write_text(page, encoding="utf-8", newline="\n")
