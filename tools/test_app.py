"""Test the camera app on a real board. Picture settings are put back afterwards.
usage: test_app.py IP                          settings, photos, viewers, protection
       test_app.py IP --device update.bin      also password and update. Needs a camera WITHOUT a password,
                                               restarts it several times and installs update.bin
"""
import base64, json, re, socket, sys, threading, time, urllib.error, urllib.request

ip = sys.argv[1]
base = "http://" + ip
auth = None
failed = 0


def ask(path, post=False, data=None, headers=None, login=True, timeout=20):
    h = dict(headers or {})
    if auth and login:
        h["Authorization"] = "Basic " + base64.b64encode(auth.encode()).decode()
    if post and data is None:
        data = b""
    try:
        r = urllib.request.urlopen(urllib.request.Request(base + path, data=data, headers=h), timeout=timeout)
        return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except OSError as e:
        return 0, str(e).encode()


def check(what, ok, extra=""):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", what, extra, flush=True)


def status():
    return json.loads(ask("/status")[1])


def jpeg_size(jpg):
    i = 2
    while i < len(jpg) - 9:
        if jpg[i + 1] in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(jpg[i + 7 : i + 9], "big"), int.from_bytes(jpg[i + 5 : i + 7], "big")
        i += 2 + int.from_bytes(jpg[i + 2 : i + 4], "big")


def watch(seconds, out):
    """Adds (pictures per second, longest pause in seconds) to out."""
    n, start, last, gap = 0, time.time(), b"", 0
    before = start
    try:
        with socket.create_connection((ip, 80), timeout=10) as s:
            s.sendall(f"GET /stream HTTP/1.1\r\nHost: {ip}\r\n\r\n".encode())
            while time.time() - start < seconds and (d := s.recv(65536)):
                new = (last + d).count(b"--frame\r\n")
                last = d[-8:]
                if new:
                    n += new
                    gap = max(gap, time.time() - before)
                    before = time.time()
    except OSError:
        pass
    out.append((n / seconds, max(gap, time.time() - before)))


def back():
    for _ in range(40):
        time.sleep(1)
        if ask("/status", timeout=3)[0] in (200, 401):
            return
    sys.exit("the board did not come back")


def multipart(content):
    b = "xxBOUNDARYxx"
    head = f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="u.bin"\r\nContent-Type: application/octet-stream\r\n\r\n'
    return head.encode() + content + f"\r\n--{b}--\r\n".encode(), {"Content-Type": f"multipart/form-data; boundary={b}"}


before = status()["controls"]
for c in before:
    good = True
    for v in (c["min"], c["max"]):
        if c["name"] == "xclk":
            v = min(max(v, 8), 14)  # stay in the range where Wi-Fi keeps working
        code, text = ask(f"/set?{c['name']}={v}", post=True)
        now = next(x for x in status()["controls"] if x["name"] == c["name"])["value"]
        if code != 200 or now != v:
            good = False
            print("     set", v, "answered", code, text[:80], "and reads", now)
    ask(f"/set?{c['name']}={c['value']}", post=True)
    check("setting " + c["name"], good)
check("all settings put back", [c["value"] for c in status()["controls"]] == [c["value"] for c in before])

check("page", b"<title>ESP32 camera</title>" in ask("/")[1])
for path, want in (("/set?size=99", 400), ("/set?q=abc", 400), ("/set?nonsense=1", 404), ("/device?name=Bad_Name", 400), ("/device?password=short", 400)):
    check(path + " refused", ask(path, post=True)[0] == want)
check("changing by link refused", ask("/set?q=20")[0] == 404)
check("other website refused", ask("/set?q=20", post=True, headers={"Origin": "http://example.com"})[0] == 403)

time.sleep(1)
code, jpg = ask("/photo")
check("photo", code == 200 and jpg[:2] == b"\xff\xd8", str(jpeg_size(jpg)))
code, jpg = ask("/photo?full=1")
check("full-size photo", code == 200 and jpeg_size(jpg) == (1600, 1200), f"{jpeg_size(jpg)} {len(jpg) // 1024} KB")
time.sleep(1)
check("size is back afterwards", jpeg_size(ask("/photo")[1]) != (1600, 1200) or status()["controls"][0]["value"] == 5)

for n in (1, 3):
    got = []
    t = [threading.Thread(target=watch, args=(8, got)) for _ in range(n)]
    [x.start() for x in t]
    [x.join() for x in t]
    check(f"{n} viewer(s)", len(got) == n and min(got)[0] > 3, " ".join(f"{x:.1f}" for x, _ in got) + " pictures/s")
# A viewer that stops reading looks like a bad connection: the clock must drop to 8 MHz and the others must go on.
frozen = socket.create_connection((ip, 80), timeout=10)
frozen.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
frozen.sendall(f"GET /stream HTTP/1.1\r\nHost: {ip}\r\n\r\n".encode())
got = []
watch(20, got)
frozen.close()
check("frozen viewer is dropped", got[0][1] < 6, f"others paused {got[0][1]:.1f} s")
check("camera clock goes down when sending stalls", status()["clock"] == 8)
got = []
watch(6, got)
check("normal speed afterwards", got[0][0] > 5, f"{got[0][0]:.1f} pictures/s")
silent = [socket.create_connection((ip, 80), timeout=10) for _ in range(3)]  # what browsers do with spare connections
t0 = time.time()
code = ask("/status")[0]
check("silent connections do not block the page", code == 200 and time.time() - t0 < 4, f"{time.time() - t0:.1f} s")
for s in silent:
    s.close()
code = ask("/restart-camera", post=True)[0]
check("camera restart", code == 200 and ask("/photo")[0] == 200)

if "--device" in sys.argv:
    firmware = open(sys.argv[sys.argv.index("--device") + 1], "rb").read()
    body, kind = multipart(firmware[:4096])
    code, text = ask("/update", post=True, data=body, headers=kind)
    check("update without password refused", code == 400 and b"password" in text)
    ask("/device?password=test-password-1", post=True)
    back()
    for path, post in (("/", 0), ("/stream", 0), ("/photo", 0), ("/status", 0), ("/set?q=20", 1), ("/device?password=", 1), ("/defaults", 1),
                       ("/restart", 1), ("/restart-camera", 1), ("/forget", 1)):
        check("password needed: " + path, ask(path, post=bool(post), login=False)[0] == 401)
    auth = "admin:wrong-password"
    check("wrong password refused", ask("/status")[0] == 401)
    body, kind = multipart(firmware[:20000])
    check("update with wrong password refused", ask("/update", post=True, data=body, headers=kind)[0] in (400, 401))
    auth = "admin:test-password-1"
    bad, kind = multipart(b"this is not firmware" * 2000)
    check("broken update refused", ask("/update", post=True, data=bad, headers=kind)[0] == 400)
    cut, kind = multipart(firmware[: len(firmware) // 2])
    check("half an update refused", ask("/update", post=True, data=cut, headers=kind, timeout=90)[0] == 400)
    check("still running after bad updates", ask("/photo")[0] == 200)
    body, kind = multipart(firmware)
    t0 = time.time()
    code, text = ask("/update", post=True, data=body, headers=kind, timeout=120)
    check("real update", code == 200, f"{time.time() - t0:.0f} s {text.decode()}")
    back()
    s = status()
    check("runs after update, password kept", s["camera"] and s["password"], "version " + s["version"])
    ask("/device?password=", post=True)
    back()
    auth = None
    check("password removed", ask("/status")[0] == 200)

sys.exit(f"{failed} failed" if failed else print("all passed"))
