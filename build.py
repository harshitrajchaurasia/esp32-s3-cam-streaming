"""Makes index.html from the real camera page, and puts the firmware next to it for the install button.
Usage: python build.py path/to/camera_app path/to/esp32-s3-cam-v...-full.bin"""
import json
import re
import shutil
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

image = Path(sys.argv[2])
assert f"v{version}-full" in image.name, "firmware file and app version differ"
firmware = Path(__file__).with_name("firmware")
shutil.rmtree(firmware, ignore_errors=True)
firmware.mkdir()
shutil.copy(image, firmware)
manifest = {"name": "ESP32-S3 CAM app", "version": version, "new_install_improv_wait_time": 0,
            "builds": [{"chipFamily": "ESP32-S3", "parts": [{"path": image.name, "offset": 0}]}]}
(firmware / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

REPO = "https://github.com/harshitrajchaurasia/esp32-s3-cam-streaming"
HEAD = f"""<div class="back"><a href="https://harshit.saakura.dev/projects/#esp32-cam"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="1.75" y="1.75" width="5" height="5" rx="1"/><rect x="9.25" y="1.75" width="5" height="5" rx="1"/><rect x="1.75" y="9.25" width="5" height="5" rx="1"/><rect x="9.25" y="9.25" width="5" height="5" rx="1"/></svg>More projects</a><a href="https://github.com/harshitrajchaurasia/esp32-s3-cam-streaming" target="_blank" rel="noopener"><svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.25-.6-.86-1.23-.85-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"/></svg>View on GitHub</a></div>
<header><h1>Wi-Fi camera</h1>
<p>A small camera board serves this page over your own Wi-Fi: live video, photos and recording. <b>This is a demo</b>, so your browser draws the room and you can try the buttons without a board. <a href="{REPO}">About this project</a>, or <a href="#install">set up your own camera</a>.</p></header>"""
NOTE = f"""<section class="note" id="install">
<h2>Set up your own camera</h2>
<ol>
<li>Connect the socket marked <b>USB</b> to your computer, then
<esp-web-install-button manifest="firmware/manifest.json"><button slot="activate">Install on my board</button>
<span slot="unsupported">open this page in Chrome or Edge on a computer to install from here, or use the <a href="{REPO}/blob/main/docs/desktop.md">program for Windows, Linux and Mac</a>.</span>
<span slot="not-allowed">open this page over https to install from here.</span></esp-web-install-button>
<br><small>Only for the ESP32-S3 CAM with 16 MB flash, 8 MB PSRAM and <a href="{REPO}/blob/main/docs/hardware.md#camera-pins">these camera pins</a>. It replaces everything on the board. If the board isn't in the list, hold BOOT, tap RESET, let go of BOOT and try again. Press RESET when it's done.</small></li>
<li>On your phone, join the Wi-Fi network <b>ESP32-CAM-Setup</b> and choose your home Wi-Fi.</li>
<li>Back on your home Wi-Fi: <form id="mine"><input type="text" id="address" value="esp32cam.local" aria-label="Address of your camera" autocapitalize="off" spellcheck="false" required><button>Open my camera</button></form>
<small>If that name doesn't work, enter the camera's number address. Your router lists it.</small></li>
</ol></section>"""
OPEN = """<script type="module" src="https://unpkg.com/esp-web-tools@10.5.2/dist/web/install-button.js"></script>
<script>
// A soft ring around the setup steps when somebody follows a link to them. It fades away completely.
const steps = document.getElementById('install');
const point = () => steps.animate([
  {boxShadow: '0 0 0 3px rgb(28 33 39 / .55), 0 10px 34px rgb(28 33 39 / .28)', backgroundColor: '#fff'},
  {boxShadow: '0 0 0 3px rgb(28 33 39 / .55), 0 10px 34px rgb(28 33 39 / .28)', backgroundColor: '#fff', offset: .35},
  {boxShadow: '0 0 0 3px rgb(28 33 39 / 0), 0 10px 34px rgb(28 33 39 / 0)'}], {duration: 1800, easing: 'ease-out'});
document.querySelectorAll('a[href="#install"]').forEach(a => a.addEventListener('click', point));
if (location.hash === '#install' && performance.getEntriesByType('navigation')[0]?.type === 'navigate') point();  // link from another page, not a reload
document.getElementById('mine').onsubmit = e => {
  e.preventDefault();
  const host = document.getElementById('address').value.trim().replace(/^https?:\\/\\//, '').split('/')[0];
  if (host) window.open('http://' + host + '/');  // the camera has no https
};
</script>"""

def swap(old, new):
    global page
    assert old in page, old
    page = page.replace(old, new, 1)

swap("$('video').src = '/stream?t=' + Date.now()", "demo.play($('video'))")
swap("$('video').removeAttribute('src')", "demo.stop()")
swap("<title>ESP32 camera</title>", "<title>ESP32 camera, live demo</title>")
swap('<link rel="icon" href="data:,">', """<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='14' fill='%2315181c'/><circle cx='30' cy='35' r='16' fill='%23c9ced5'/><circle cx='30' cy='35' r='9' fill='%2315181c'/><circle cx='26.5' cy='31.5' r='2.6' fill='%23fff' opacity='.85'/><circle cx='51' cy='13' r='4.5' fill='%23d3202b'/></svg>">""")
swap("</head>", '<link href="https://fonts.googleapis.com/css2?family=Saira:wdth,wght@75..100,400..700&display=swap" rel="stylesheet"><link rel="stylesheet" href="theme.css"></head>')
swap("<main>", HEAD + "\n<div class=\"kit\"><main>")
swap('<img id="video" alt="Live camera picture">', '<div class="finder"><img id="video" alt="Live camera picture"><button id="lamp" class="quiet">Switch the room light off</button></div>')
swap("</aside>", "</aside></div>\n" + NOTE)
swap("</body>", "<script>demo.extras()</script>\n" + OPEN + "</body>")
swap("<script>", f"<script>window.CONTROLS = {json.dumps(controls)}; window.VERSION = {json.dumps(version)};</script>\n<script src=\"demo.js\"></script>\n<script>")
Path(__file__).with_name("index.html").write_text(page, encoding="utf-8", newline="\n")
