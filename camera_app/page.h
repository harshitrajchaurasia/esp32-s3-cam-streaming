// The camera page. The board sends this once; after that the browser talks to the addresses in docs/api.md.
static const char PAGE[] PROGMEM = R"HTML(<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ESP32 camera</title><link rel="icon" href="data:,">
<style>
:root{color-scheme:dark}
body{margin:0;background:#14171a;color:#eee;font:16px system-ui,sans-serif;display:flex;flex-wrap:wrap}
main{flex:3 1 480px;padding:12px;box-sizing:border-box;text-align:center;min-width:0}
aside{flex:1 1 300px;padding:12px 16px;box-sizing:border-box}
#video{max-width:100%;max-height:82vh;background:#000;border-radius:6px}
label{display:block;margin:12px 0}
output{float:right}
input[type=range],select,input[type=text],input[type=password],input[type=file]{width:100%;box-sizing:border-box;font:inherit;margin-top:4px}
input[type=checkbox]{width:20px;height:20px;vertical-align:middle;margin-right:8px}
button{font:inherit;color:#fff;background:#2563a8;border:0;border-radius:6px;padding:9px 14px;margin:4px 2px;cursor:pointer}
button.quiet{background:#3a424b}
button.live{background:#b3261e}
button:focus-visible,summary:focus-visible{outline:2px solid #9cf}
details{border-top:1px solid #3a424b;padding:10px 0}
summary{cursor:pointer;font-weight:600}
.off{opacity:.45}
</style></head><body>
<main><img id="video" alt="Live camera picture">
<p id="info" role="status">Connecting...</p>
<button id="photo">Photo</button><button id="full">Full-size photo</button><button id="record">Record</button>
<button id="big" class="quiet">Full screen</button><button id="play" class="quiet">Reload video</button></main>
<aside>
<div><button class="quiet" data-preset="smooth">Smooth</button><button class="quiet" data-preset="detail">Detail</button><button class="quiet" data-preset="dark">Dark room</button></div>
<div id="basic"></div>
<details><summary>Advanced picture settings</summary><div id="advanced"></div></details>
<details><summary>Camera and Wi-Fi</summary>
<p id="about"></p>
<label>Name in the network <input type="text" id="name" maxlength="24" autocomplete="off"></label><button id="savename">Save name</button>
<label>Password for this page (user name: admin) <input type="password" id="pass" maxlength="63" autocomplete="new-password" placeholder="8 characters or more"></label>
<button id="savepass">Save password</button><button id="nopass" class="quiet">Remove password</button>
<label>Update from file (needs a password first) <input type="file" id="file" accept=".bin"></label><button id="update">Update</button>
<p><button id="defaults" class="quiet">Reset picture settings</button><button id="restart" class="quiet">Restart</button><button id="forget" class="quiet">Forget Wi-Fi</button></p>
</details></aside>
<script>
const $ = id => document.getElementById(id), inputs = {};
let busy = false;  // true while a message should stay on screen
const say = t => $('info').textContent = t;
const play = () => $('video').src = '/stream?t=' + Date.now();
const presets = {
  smooth: {size: 2, q: 12, night: 0, gain_limit: 0},
  detail: {size: 4, q: 10, night: 0, gain_limit: 0},
  dark: {size: 2, q: 12, night: 1, gain_limit: 4, auto_exposure: 1, auto_gain: 1},
};
// These only do something while the matching automatic setting is off.
const needsOff = {exposure: 'auto_exposure', gain: 'auto_gain'};
function grey() {
  for (const k in needsOff) if (inputs[k]) inputs[k].parentNode.className = inputs[needsOff[k]].checked ? 'off' : '';
}
async function post(path, body) {
  try {
    const r = await fetch(path, {method: 'POST', body});
    const text = await r.text();
    if (!r.ok) hold('The camera refused: ' + text);
    return r.ok;
  } catch { hold('No answer from the camera'); return false; }
}
function hold(text, ms = 6000) { busy = true; say(text); setTimeout(() => busy = false, ms); }
function show(c, v) {
  const el = inputs[c];
  if (el.type === 'checkbox') el.checked = v == 1; else el.value = v;
  el.dispatchEvent(new Event('input'));
}
function add(c) {
  const label = document.createElement('label'), shown = document.createElement('output');
  let el;
  if (c.options) {
    el = document.createElement('select');
    c.options.forEach((t, i) => el.add(new Option(t, i)));
  } else {
    el = document.createElement('input');
    if (c.min === 0 && c.max === 1) el.type = 'checkbox';
    else { el.type = 'range'; el.min = c.min; el.max = c.max; }
  }
  inputs[c.name] = el;
  el.oninput = () => { if (el.type === 'range') shown.textContent = el.value; grey(); };
  el.onchange = () => post('/set?' + c.name + '=' + (el.type === 'checkbox' ? +el.checked : el.value));
  if (el.type === 'checkbox') label.append(el, c.label); else label.append(c.label, shown, el);
  $(c.advanced ? 'advanced' : 'basic').append(label);
}
async function status() {
  if (busy) return;
  try {
    const r = await fetch('/status', {signal: AbortSignal.timeout(8000)});
    const s = await r.json();
    if (!busy) say(s.camera ? s.fps + ' pictures/s, ' + s.kb + ' KB each, ' + s.viewers + ' watching, signal ' + s.signal + ' dBm' + (s.clock < +inputs.xclk?.value ? '. Wi-Fi is struggling, so the camera runs slower for a while.' : '')
      : 'The camera is not answering. Check the ribbon cable, then restart.');
    if (inputs.size && s.camera && !s.viewers) play();  // our video was dropped, start it again
    const h = Math.floor(s.uptime / 3600), m = Math.floor(s.uptime % 3600 / 60);
    $('about').textContent = 'Version ' + s.version + ', address ' + s.ip + ', running ' + h + ' h ' + m + ' min, camera restarts: ' + s.camera_restarts;
    return s;
  } catch { if (!busy) say('No answer from the camera'); }
}
async function save(address, name) {
  const r = await fetch(address);
  if (!r.ok) return hold(await r.text());
  download(await r.blob(), name);
}
function download(blob, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}
const stamp = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace(/[T:]/g, '-'); };
const wrap = f => async e => { e.target.disabled = true; try { await f(); } catch { hold('No answer from the camera'); } e.target.disabled = false; };
$('photo').onclick = wrap(() => save('/photo', 'photo-' + stamp() + '.jpg'));
$('full').onclick = wrap(() => { hold('Taking a 1600x1200 photo, video pauses for a moment', 3000); return save('/photo?full=1', 'photo-' + stamp() + '.jpg'); });
$('big').onclick = () => $('video').requestFullscreen();
$('play').onclick = play;

// Recording happens in the browser: each picture is drawn on a canvas and the browser turns that into a video file.
let recorder;
$('record').onclick = () => {
  if (recorder) return recorder.stop();
  const v = $('video'), canvas = document.createElement('canvas'), parts = [], started = Date.now();
  if (!v.naturalWidth || !window.MediaRecorder) return hold('Recording is not possible right now');
  canvas.width = v.naturalWidth;
  canvas.height = v.naturalHeight;
  const pen = canvas.getContext('2d');
  const draw = setInterval(() => {
    pen.drawImage(v, 0, 0, canvas.width, canvas.height);
    $('record').textContent = 'Stop ' + Math.floor((Date.now() - started) / 1000) + ' s';
  }, 50);
  const type = ['video/webm;codecs=vp9', 'video/webm', 'video/mp4'].find(t => MediaRecorder.isTypeSupported(t));
  recorder = new MediaRecorder(canvas.captureStream(20), {mimeType: type, videoBitsPerSecond: 5e6});
  recorder.ondataavailable = e => parts.push(e.data);
  recorder.onstop = () => {
    clearInterval(draw);
    recorder = null;
    $('record').textContent = 'Record';
    $('record').className = '';
    download(new Blob(parts, {type}), 'video-' + stamp() + (type.includes('mp4') ? '.mp4' : '.webm'));
  };
  recorder.start(1000);
  $('record').className = 'live';
};

document.querySelectorAll('[data-preset]').forEach(b => b.onclick = wrap(async () => {
  for (const [k, v] of Object.entries(presets[b.dataset.preset])) if (await post('/set?' + k + '=' + v)) show(k, v);
}));
const reloadSoon = text => { hold(text, 60000); setTimeout(() => location.reload(), 12000); };
$('savename').onclick = async () => {
  const name = $('name').value;
  if (await post('/device', new URLSearchParams({name}))) hold('Saved. The camera is restarting. New address: http://' + name + '.local/', 60000);
};
$('savepass').onclick = async () => {
  if ($('pass').value.length < 8) return hold('Use 8 characters or more');
  if (await post('/device', new URLSearchParams({password: $('pass').value}))) reloadSoon('Password saved, restarting. Log in as admin.');
};
$('nopass').onclick = async () => { if (await post('/device', new URLSearchParams({password: ''}))) reloadSoon('Password removed, restarting'); };
$('defaults').onclick = async () => { if (await post('/defaults')) reloadSoon('Defaults restored, restarting'); };
$('restart').onclick = async () => { if (await post('/restart')) reloadSoon('Restarting'); };
$('forget').onclick = async () => {
  if (confirm('The camera will leave your Wi-Fi and open its own network, ESP32-CAM-Setup. Go on?') && await post('/forget'))
    hold('Done. Join the Wi-Fi network ESP32-CAM-Setup to set it up again.', 600000);
};
$('update').onclick = wrap(async () => {
  if (!$('file').files[0]) return hold('Choose the update .bin file first');
  $('video').removeAttribute('src');
  hold('Updating. Keep the power on, this takes about a minute.', 120000);
  const form = new FormData();
  form.append('file', $('file').files[0]);
  if (await post('/update', form)) reloadSoon('Updated, restarting'); else play();
});
async function start() {
  const s = await status();
  if (!s) return setTimeout(start, 3000);
  s.controls.forEach(add);
  s.controls.forEach(c => show(c.name, c.value));
  $('name').value = s.name;
  play();
  setInterval(status, 5000);
}
start();
</script></body></html>)HTML";
