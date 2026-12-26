"""Tests camera.py, or an executable made from it, against a pretend camera. No board needed, but internet for the firmware check.
usage: test_camera_tool.py <program> [arguments], for example: test_camera_tool.py python tools/camera.py
"""
import http.server, json, os, subprocess, sys, tempfile, threading, time
import cv2
import numpy as np

program = sys.argv[1:]
received = []


def picture(moved=False, size=(800, 600)):
    p = np.full((size[1], size[0], 3), 90, np.uint8)
    if moved:
        cv2.rectangle(p, (200, 150), (500, 450), (250, 250, 250), -1)
    return cv2.imencode(".jpg", p)[1].tobytes()


class PretendCamera(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, body, code=200):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return self.server.password is None or self.headers.get("Authorization") == self.server.password

    def do_POST(self):
        received.append(self.path)
        self.answer(b"ok")

    def do_GET(self):
        if not self.allowed():
            return self.answer(b"", 401)
        if self.path == "/status":
            return self.answer(json.dumps({"controls": [{"name": "q", "label": "Quality", "min": 5, "max": 63, "value": 12}]}).encode())
        if self.path.startswith("/photo"):
            return self.answer(picture(size=(1600, 1200) if "full" in self.path else (800, 600)))
        self.send_response(200)
        self.end_headers()
        start = time.time()
        try:
            while True:
                jpg = picture(moved=time.time() - start > 5)
                self.wfile.write(b"\r\n--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg) + jpg)
                time.sleep(0.1)
        except OSError:
            pass


def camera(password=None):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PretendCamera)
    server.password = password
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"127.0.0.1:{server.server_port}"


failed = 0


def check(name, ok, note=""):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", name, note, flush=True)


def run(*args, typed="", home=None):
    env = dict(os.environ, **({"HOME": home, "USERPROFILE": home} if home else {}))
    r = subprocess.run([*program, *args], input=typed, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=env)
    return r.returncode, r.stdout + r.stderr


def size_of(path):
    p = cv2.imread(path)
    return p is not None and p.shape[1::-1]


with tempfile.TemporaryDirectory() as tmp:
    ip, locked = camera(), camera("Basic YWRtaW46dGVzdC1wYXNzd29yZA==")  # admin:test-password
    f = lambda name: os.path.join(tmp, name)
    run(ip, "photo", f("a.jpg"))
    check("photo", size_of(f("a.jpg")) == (800, 600))
    run(ip, "photo", f("b.jpg"), "--full")
    check("full-size photo", size_of(f("b.jpg")) == (1600, 1200))
    code, text = run(ip, "video", f("c.mp4"), "--seconds", "3")
    v = cv2.VideoCapture(f("c.mp4"))
    n = 0
    while v.read()[0]:
        n += 1
    v.release()
    check("video", code == 0 and 40 <= n <= 60, f"{n} pictures {text.strip()[-200:] if code else ''}")
    code, _ = run(ip, "timelapse", f("d.mp4"), "--every", "0.2", "--count", "5")
    v = cv2.VideoCapture(f("d.mp4"))
    check("time-lapse", code == 0 and v.read()[0])
    v.release()
    run(ip, "motion", f("m"), "--seconds", "8")
    check("motion", os.path.isdir(f("m")) and 1 <= len(os.listdir(f("m"))) <= 5)
    check("settings", "Quality" in run(ip, "settings")[1])
    run(ip, "set", "q=15")
    check("set", received == ["/set?q=15"])
    code, text = run(locked, "photo", f("e.jpg"))
    check("missing password is explained", code != 0 and "password" in text and "Traceback" not in text)
    run("--password", "test-password", locked, "photo", f("e.jpg"))
    check("password", size_of(f("e.jpg")) == (800, 600))
    code, text = run("127.0.0.1:9", "photo", f("g.jpg"))
    check("no camera is explained", code != 0 and "No answer" in text and "Traceback" not in text)
    code, text = run(typed=f"3\n{ip}\n7\n0\n", home=tmp)
    saved = os.path.join(tmp, "ESP32-CAM")
    check("menu", code == 0 and os.path.isdir(saved) and size_of(os.path.join(saved, os.listdir(saved)[0])) == (1600, 1200), "" if code == 0 else text[-300:])
    code, text = run("install", "--check")
    check("firmware download and check", code == 0 and "firmware is fine" in text, "" if code == 0 else text[-600:])
    code, text = run("install", "--port", "no-such-port", "--file", f("a.jpg"), typed="no\n")
    check("install does nothing without a yes", code != 0 and "Nothing installed" in text)
    code, text = run("install", "--port", "no-such-port", "--file", f("a.jpg"), "--yes")
    check("wrong port is explained", code != 0 and "Hold BOOT" in text and "Traceback" not in text, text[-300:] if "Traceback" in text else "")
sys.exit(f"{failed} failed" if failed else print("all passed"))
