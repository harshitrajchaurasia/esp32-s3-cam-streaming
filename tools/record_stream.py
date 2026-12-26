"""Record the MJPEG stream and measure it.
usage: record_stream.py IP OUTDIR SECONDS "size=vga&q=10&xclk=8" [more queries...]
Each query gets OUTDIR/<name>/ with every JPEG plus times.txt. First 2 s are thrown away
(the sensor is still changing over).
"""
import sys, os, time, socket, re, io
from PIL import Image

ip, out, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])


def record(query):
    s = socket.create_connection((ip, 80), timeout=10)
    s.sendall(f"GET /stream?{query} HTTP/1.1\r\nHost: {ip}\r\n\r\n".encode())
    buf, frames, start = b"", [], time.time()
    try:
        while time.time() - start < secs + 2:
            d = s.recv(65536)
            if not d:
                break
            buf += d
            while True:
                m = re.search(rb"Content-Length: (\d+)\r\n\r\n", buf)
                if not m or len(buf) < m.end() + int(m[1]):
                    break
                now = time.time()
                if now - start > 2:
                    frames.append((now, buf[m.end() : m.end() + int(m[1])]))
                buf = buf[m.end() + int(m[1]) :]
    except socket.timeout:
        pass
    s.close()
    return frames


for query in sys.argv[4:]:
    name = re.sub(r"\W+", "_", query)
    os.makedirs(f"{out}/{name}", exist_ok=True)
    frames = record(query)
    if len(frames) < 3:
        print(f"{query}: only {len(frames)} frames", flush=True)
        continue
    bad, size = 0, None
    with open(f"{out}/{name}/times.txt", "w") as t:
        for i, (ts, jpg) in enumerate(frames):
            with open(f"{out}/{name}/{i:05d}.jpg", "wb") as f:
                f.write(jpg)
            t.write(f"{ts - frames[0][0]:.3f}\n")
            try:
                im = Image.open(io.BytesIO(jpg))
                im.load()  # full decode, fails on truncated data
                size = im.size
                if jpg[-2:] != b"\xff\xd9" and b"\xff\xd9" not in jpg[-64:]:
                    bad += 1
            except Exception:
                bad += 1
    dt = frames[-1][0] - frames[0][0]
    g = sorted((b[0] - a[0]) * 1000 for a, b in zip(frames, frames[1:]))
    kb = sum(len(j) for _, j in frames) / len(frames) / 1024
    print(f"{query}: {size} {(len(frames) - 1) / dt:.1f} fps, {kb:.1f} KB/frame, "
          f"{kb * (len(frames) - 1) / dt:.0f} KB/s, gap p95 {g[int(len(g) * .95)]:.0f} ms, "
          f"max {g[-1]:.0f} ms, damaged {bad}/{len(frames)}", flush=True)
    time.sleep(0.5)
