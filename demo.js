// Stands in for the camera board: draws a small room and answers the same web addresses as the real one.
const demo = (() => {
  const SIZES = [[320, 240], [640, 480], [800, 600], [1024, 768], [1280, 720], [1600, 1200]], SPEED = [15, 15, 15, 7.5, 7.2, 5.8];  // pictures/s measured on the board
  const value = Object.fromEntries(CONTROLS.map(c => [c.name, c.value])), started = Date.now();
  let name = 'esp32cam', timer, last, kb = 24, dark = false;
  const canvas = document.createElement('canvas'), pen = canvas.getContext('2d');

  function room(pen, t) {  // drawn on a 800x600 grid
    const g = pen.createLinearGradient(0, 0, 0, 600); g.addColorStop(0, '#c9b79c'); g.addColorStop(1, '#a8937a');
    pen.fillStyle = g; pen.fillRect(-200, 0, 1200, 600);
    pen.fillStyle = '#6e4f35'; pen.fillRect(-200, 470, 1200, 130);
    pen.fillStyle = '#f5f1e6'; pen.fillRect(70, 60, 270, 220);  // window with moving clouds
    pen.save(); pen.beginPath(); pen.rect(82, 72, 246, 196); pen.clip();
    pen.fillStyle = '#7db8e8'; pen.fillRect(82, 72, 246, 196); pen.fillStyle = '#fff';
    for (const [x, y, r] of [[0, 120, 22], [150, 170, 17], [260, 105, 14]]) { const cx = 60 + (x + t * 14) % 320; for (const d of [-r, 0, r]) { pen.beginPath(); pen.arc(cx + d, y - (d ? 0 : r * .5), r, 0, 7); pen.fill(); } }
    pen.fillStyle = '#5f9b57'; pen.beginPath(); pen.ellipse(205, 285, 170, 50, 0, 0, 7); pen.fill(); pen.restore();
    pen.fillStyle = '#f5f1e6'; pen.fillRect(201, 72, 8, 196);
    pen.fillStyle = '#fffdf7'; pen.beginPath(); pen.arc(560, 140, 62, 0, 7); pen.fill(); pen.lineWidth = 8; pen.strokeStyle = '#333'; pen.stroke();  // clock with the real time
    const d = new Date(), s = d.getSeconds() + d.getMilliseconds() / 1000, m = d.getMinutes() + s / 60, h = d.getHours() + m / 60;
    for (const [turn, long, wide, colour] of [[h / 12, 30, 7, '#222'], [m / 60, 44, 5, '#222'], [s / 60, 48, 2, '#c22']]) {
      pen.lineWidth = wide; pen.strokeStyle = colour; pen.beginPath(); pen.moveTo(560, 140); pen.lineTo(560 + Math.sin(turn * 6.2832) * long, 140 - Math.cos(turn * 6.2832) * long); pen.stroke(); }
    pen.fillStyle = '#b5563b'; pen.beginPath(); pen.moveTo(630, 400); pen.lineTo(740, 400); pen.lineTo(722, 490); pen.lineTo(648, 490); pen.fill();  // plant
    for (let i = -3; i <= 3; i++) { pen.save(); pen.translate(685, 402); pen.rotate(i * .28 + Math.sin(t * 1.3 + i) * .03); pen.fillStyle = i % 2 ? '#3f7d43' : '#4f9650'; pen.beginPath(); pen.ellipse(0, -62, 13, 62, 0, 0, 7); pen.fill(); pen.restore(); }
    pen.fillStyle = '#2f6db5'; pen.beginPath(); pen.roundRect(120, 390, 90, 100, 10); pen.fill(); pen.lineWidth = 12; pen.strokeStyle = '#2f6db5'; pen.beginPath(); pen.arc(212, 438, 26, -1.4, 1.4); pen.stroke();  // mug
    const x = 420 + Math.sin(t * .9) * 130, hop = Math.abs(Math.sin(t * 3.2)) * 90;  // ball
    pen.fillStyle = 'rgba(0,0,0,.25)'; pen.beginPath(); pen.ellipse(x, 522, 34 - hop * .12, 8, 0, 0, 7); pen.fill();
    const b = pen.createRadialGradient(x - 12, 475 - hop, 5, x, 485 - hop, 38); b.addColorStop(0, '#ffb38a'); b.addColorStop(1, '#e0521c'); pen.fillStyle = b; pen.beginPath(); pen.arc(x, 485 - hop, 36, 0, 7); pen.fill();
  }

  let grain;  // what a small sensor shows when it has to amplify a dark room
  function noise(pen, w, h, strength) {
    if (!grain) { grain = document.createElement('canvas'); grain.width = grain.height = 256; const p = grain.getContext('2d'), d = p.createImageData(256, 256); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = d.data[i + 1] = d.data[i + 2] = Math.random() * 255; d.data[i + 3] = 255; } p.putImageData(d, 0, 0); }
    pen.save(); pen.globalAlpha = strength; pen.globalCompositeOperation = 'overlay'; const x = Math.random() * 256, y = Math.random() * 256; pen.translate(-x, -y); pen.fillStyle = pen.createPattern(grain, 'repeat'); pen.fillRect(0, 0, w + 256, h + 256); pen.restore();
  }

  function draw(size = value.size) {
    const [w, h] = SIZES[size]; canvas.width = w; canvas.height = h;
    const v = value, light = v.auto_exposure ? 1 + v.exposure_level * .12 + (v.night ? .1 : 0) : Math.min(2.2, .25 + v.exposure / 400);
    const room_light = dark ? Math.min(.95, .16 * (v.night ? 2.2 : 1) * (v.auto_gain ? 1 + v.gain_limit * .35 : 1)) : 1;
    const look = [`brightness(${room_light * light * (v.auto_gain ? 1 : .8 + v.gain / 25) * (1 + v.brightness * .15)})`, `contrast(${1 + v.contrast * .18})`, `saturate(${1 + v.saturation * .35})`,
      ['', 'invert(1)', 'grayscale(1)', 'sepia(1) hue-rotate(-40deg) saturate(2)', 'sepia(1) hue-rotate(60deg) saturate(2)', 'sepia(1) hue-rotate(170deg) saturate(2)', 'sepia(1)'][v.effect]];
    pen.save();
    pen.translate(v.hmirror ? w : 0, v.vflip ? h : 0); pen.scale(v.hmirror ? -1 : 1, v.vflip ? -1 : 1);
    pen.filter = look.join(' ');
    if (v.test_pattern) ['#fff', '#ff0', '#0ff', '#0f0', '#f0f', '#f00', '#00f', '#000'].forEach((c, i) => { pen.fillStyle = c; pen.fillRect(i * w / 8, 0, w / 8 + 1, h); });
    else {  // the scene goes to its own canvas first, so the filter runs once for the whole picture
      const scene = draw.scene ||= document.createElement('canvas'), own = scene.getContext('2d'), scale = h / 600;
      scene.width = w; scene.height = h; own.translate((w - 800 * scale) / 2, 0); own.scale(scale, scale);
      room(own, (Date.now() - started) / 1000); pen.drawImage(scene, 0, 0);
    }
    pen.restore();
    if (dark && !v.test_pattern) noise(pen, w, h, room_light * .3);
    if (!v.test_pattern) { const tint = ['', 'rgba(255,190,90,.12)', 'rgba(255,170,60,.18)', 'rgba(90,150,255,.14)', 'rgba(70,120,255,.2)'][v.light]; if (tint) { pen.fillStyle = tint; pen.fillRect(0, 0, w, h); } }
    return new Promise(done => canvas.toBlob(done, 'image/jpeg', Math.max(.05, 1 - v.q / 66)));
  }
  const answer = (body, status = 200) => new Response(body, { status });
  const real = window.fetch;
  window.fetch = async (address, options) => {
    if (typeof address !== 'string' || !address.startsWith('/')) return real(address, options);
    const url = new URL(address, 'http://camera'), what = url.pathname, q = url.searchParams;
    await new Promise(r => setTimeout(r, 40));
    if (what === '/status') return answer(JSON.stringify({ version: VERSION, name, ip: '192.168.1.50 (demo)', camera: true, fps: SPEED[value.size], kb, viewers: 1, signal: -48 - Math.round(Math.random() * 4),
      uptime: 5400 + (Date.now() - started) / 1000, camera_restarts: 0, clock: value.xclk, controls: CONTROLS.map(c => ({ ...c, value: value[c.name] })) }));
    if (what === '/set') { const [k, v] = [...q][0]; value[k] = +v; if (k === 'size' && timer) demo.play(demo.img); return answer('ok'); }
    if (what === '/photo') return answer(await draw(q.has('full') ? 5 : value.size));
    if (what === '/defaults') { CONTROLS.forEach(c => value[c.name] = c.value); return answer('ok'); }
    if (what === '/device') { const n = options.body.get('name'); if (n) name = n; return answer('ok'); }
    if (what === '/update') return answer('this demo has no board to update', 403);
    return answer('ok');
  };
  return {
    play(img) {
      demo.stop(); demo.img = img;
      const next = async () => { const blob = await draw(); if (!blob) return; kb = Math.round(blob.size / 1024); const old = last; last = img.src = URL.createObjectURL(blob); img.onload = () => old && URL.revokeObjectURL(old); };
      next(); timer = setInterval(next, 1000 / SPEED[value.size]);
    },
    stop() { clearInterval(timer); timer = 0; },
    extras() {  // only in the demo: a room light to switch off, and a clear sign that a button did something
      const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, presets = [...document.querySelectorAll('[data-preset]')], mark = b => presets.forEach(x => x.setAttribute('aria-pressed', x === b));
      const lamp = $('lamp'); lamp.onclick = () => { dark = !dark; lamp.textContent = dark ? 'Switch the room light on' : 'Switch the room light off'; if (dark) hold('The light is off. Press Dark room and watch the camera adjust.', 7000); };
      presets.forEach(b => b.addEventListener('click', () => { mark(b); if (dark && b.dataset.preset === 'dark') hold('Longer exposure and more gain: you can see again, with some grain.', 7000); }));
      document.querySelector('aside').addEventListener('change', e => { if (e.isTrusted) mark(); }); mark(presets[0]);
      const saveFile = download; window.download = (blob, file) => { saveFile(blob, file); hold('Saved to your downloads: ' + file, 5000); };
      for (const id of ['photo', 'full']) $(id).addEventListener('click', () => calm || document.querySelector('.finder').animate([{ filter: 'brightness(3)' }, { filter: 'none' }], { duration: 380, easing: 'ease-out' }));
    },
  };
})();
