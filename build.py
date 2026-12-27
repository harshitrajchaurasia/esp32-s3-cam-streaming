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
<header><h1><svg class="appicon" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#15181c"/><circle cx="30" cy="35" r="16" fill="#c9ced5"/><circle cx="30" cy="35" r="9" fill="#15181c"/><circle cx="26.5" cy="31.5" r="2.6" fill="#fff" opacity=".85"/><circle cx="51" cy="13" r="4.5" fill="#d3202b"/></svg>Wi-Fi camera</h1>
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
STORY = """<div class="story">
<section class="housing" id="speed" aria-labelledby="speed-h">
<h2 id="speed-h">From one picture a second to fifteen</h2>
<p>A stock-style stream on this board runs at 1 to 5 pictures a second, even with a strong Wi-Fi signal. I measured why. Both screens below play at the rate I measured.</p>
<div class="pair">
<figure><div class="tv" data-fps="1.4"><i class="sweep"></i><span class="count">0</span></div><figcaption><b>1.4</b> pictures/s <small>My first stream: 20 MHz camera clock, stock settings, 640x480</small></figcaption></figure>
<figure><div class="tv" data-fps="15.3"><i class="sweep"></i><span class="count">0</span></div><figcaption><b>15.3</b> pictures/s <small>The app now: 12 MHz clock, larger send window, 800x600, 10 minutes on a phone charger</small></figcaption></figure>
</div>
</section>
<section class="panel" id="fixes" aria-labelledby="fixes-h">
<h2 id="fixes-h">Three things made the difference</h2>
<ol class="fixes">
<li><b>A slower camera clock</b> The usual 20 MHz disturbed Wi-Fi on this board: pinging it took 175 ms, against 2 ms for the router. 12 MHz was the fastest clock that stayed steady in my tests, and when a picture takes far too long to send, the app drops to 8 MHz by itself and tries again later.</li>
<li><b>A bigger send window</b> The Arduino core lets one connection have only 5,744 bytes in flight, so the board kept waiting for replies. Raising it to about 23 KB took 800x600 from 6.9 to 10.0 pictures a second at the same clock.</li>
<li><b>No waiting on silent connections</b> Browsers open spare connections that send nothing, and the web server waited 5 seconds on each. With three of them, a simple request took 14.8 seconds. Now it moves on after half a second: 1.3 seconds.</li>
</ol>
</section>
<section class="panel" id="clock" aria-labelledby="clock-h">
<h2 id="clock-h">Why 12 MHz</h2>
<p>With the bigger window, a faster clock helps until it falls off a cliff. Pictures a second at 800x600:</p>
<ol class="bars" aria-label="Pictures per second by camera clock: 8 MHz 10.0, 10 MHz 12.2, 12 MHz 15.4, 13 MHz 16.7, 14 MHz 18.0, 16 MHz 7.9, 20 MHz 5.8"><li class="b" style="--v:0.556"><span>10.0</span><i></i><b>8 MHz</b></li><li class="b" style="--v:0.678"><span>12.2</span><i></i><b>10 MHz</b></li><li class="b pick" style="--v:0.856"><span>15.4</span><i></i><b>12 MHz</b></li><li class="b" style="--v:0.928"><span>16.7</span><i></i><b>13 MHz</b></li><li class="b" style="--v:1.000"><span>18.0</span><i></i><b>14 MHz</b></li><li class="b one" style="--v:0.439"><span>7.9</span><i></i><b>16 MHz</b></li><li class="b one" style="--v:0.322"><span>5.8</span><i></i><b>20 MHz</b></li></ol>
<p class="small">13 and 14 MHz are a little faster, but they sit closer to where it falls apart, so the app uses 12. The 16 and 20 MHz bars are single runs.</p>
</section>
<section class="panel" id="limits" aria-labelledby="limits-h">
<h2 id="limits-h">What I have not solved</h2>
<ul class="open">
<li>Some pictures have thin horizontal lines: 16% of 824 on laptop USB, 36% of 283 on a phone charger.</li>
<li>Spells of bad Wi-Fi come and go. The board lost packets even with the camera never started, so the clock is not the whole story.</li>
<li>All of it was measured on one board, one router, one room. <a href="https://github.com/harshitrajchaurasia/esp32-s3-cam-streaming/blob/main/docs/whitepaper.md">The full write-up</a> has every table.</li>
</ul>
</section>
<section class="panel" id="pins" aria-labelledby="pins-h">
<h2 id="pins-h">Building your own sketch?</h2>
<p>Most guides for S3 camera boards use XCLK 15, SDA 4, SCL 5. On this board that fails with error <code>0x106</code>. These pins work, and use a 12 MHz clock if Wi-Fi is on:</p>
<ul class="pins"><li><b>XCLK</b>40</li><li><b>SDA</b>17</li><li><b>SCL</b>18</li><li><b>D0</b>13</li><li><b>D1</b>47</li><li><b>D2</b>14</li><li><b>D3</b>3</li><li><b>D4</b>12</li><li><b>D5</b>42</li><li><b>D6</b>41</li><li><b>D7</b>39</li><li><b>VSYNC</b>21</li><li><b>HREF</b>38</li><li><b>PCLK</b>11</li></ul>
</section>
<section class="end" id="contact" aria-labelledby="end-h">
<h2 id="end-h">Rather have it built for you?</h2>
<p>I build software for small devices like this one, and measure until it is fast and steady.</p>
<a class="cta" href="https://harshit.saakura.dev">See my work</a>
</section>
</div>
<script>
// both screens tick at the measured rate; parts rise in once as they scroll into view
document.documentElement.classList.add('js');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const seen = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); seen.unobserve(e.target); } }), {threshold: .25});
document.querySelectorAll('.story section').forEach(s => seen.observe(s));
document.querySelectorAll('.tv').forEach(tv => {
  const n = tv.querySelector('.count'), line = tv.querySelector('.sweep'), start = performance.now();
  if (calm) { n.textContent = tv.dataset.fps + ' a second'; return; }
  let shown = -1;
  const tick = now => {  // a new picture only when the measured rate says one has arrived
    const f = Math.floor((now - start) / 1000 * tv.dataset.fps);
    if (f !== shown) { shown = f; n.textContent = 'picture ' + f; line.style.left = (((now - start) / 2000) % 1 * 100).toFixed(1) + '%'; }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
});
</script>"""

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
swap("</aside>", "</aside></div>\n" + NOTE + "\n" + STORY)
swap("</body>", "<script>demo.extras()</script>\n" + OPEN + "</body>")
swap("<script>", f"<script>window.CONTROLS = {json.dumps(controls)}; window.VERSION = {json.dumps(version)};</script>\n<script src=\"demo.js\"></script>\n<script>")
Path(__file__).with_name("index.html").write_text(page, encoding="utf-8", newline="\n")
