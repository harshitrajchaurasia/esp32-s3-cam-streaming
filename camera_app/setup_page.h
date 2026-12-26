// Shown on the camera's own Wi-Fi network until it knows yours.
static const char SETUP_PAGE[] PROGMEM = R"HTML(<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Camera setup</title>
<style>
body{margin:0 auto;max-width:420px;padding:20px;background:#14171a;color:#eee;font:17px system-ui,sans-serif}
label{display:block;margin:16px 0}
input,select,button{font:inherit;width:100%;box-sizing:border-box;padding:10px;border-radius:6px;border:1px solid #667}
button{background:#2563a8;color:#fff;border:0}
</style></head><body>
<h1>Connect the camera to your Wi-Fi</h1>
<p>It needs a 2.4 GHz network. 5 GHz will not work.</p>
<form id="form">
<label>Networks found <select id="list"><option value="">Choose one, or type the name below</option></select></label>
<label>Wi-Fi name <input id="ssid" required maxlength="32" autocapitalize="off" autocomplete="off"></label>
<label>Wi-Fi password <input id="pass" type="password" maxlength="63"></label>
<button>Save and connect</button></form>
<p id="message" role="status"></p>
<script>
const $ = id => document.getElementById(id);
fetch('/networks').then(r => r.json()).then(names => {
  for (const n of new Set(names.filter(Boolean))) $('list').add(new Option(n, n));
});
$('list').onchange = () => $('ssid').value = $('list').value;
$('form').onsubmit = async e => {
  e.preventDefault();
  $('message').textContent = 'Saving...';
  try {
    const r = await fetch('/save', {method: 'POST', body: new URLSearchParams({ssid: $('ssid').value, password: $('pass').value})});
    $('message').textContent = r.ok
      ? 'Saved. Go back to your own Wi-Fi and open http://esp32cam.local/ in about 15 seconds. If the network "ESP32-CAM-Setup" comes back, the name or password was wrong.'
      : await r.text();
  } catch { $('message').textContent = 'No answer from the camera. Is your phone still on ESP32-CAM-Setup?'; }
};
</script></body></html>)HTML";
