"""Use the camera from a computer: photos, video files, time-lapse and motion detection.

    python camera.py esp32cam.local photo picture.jpg --full
    python camera.py esp32cam.local video clip.mp4 --seconds 30
    python camera.py esp32cam.local timelapse day.mp4 --every 60 --count 480
    python camera.py esp32cam.local motion pictures/ --seconds 3600
    python camera.py esp32cam.local settings
    python camera.py esp32cam.local set size=4 brightness=1

If the camera has a password, add --password or set the variable CAMERA_PASSWORD.
Needs: pip install opencv-python numpy
"""
import argparse, base64, json, os, re, time, urllib.request
import cv2
import numpy as np


class Camera:
    def __init__(self, address, password=None):
        self.base = "http://" + address
        self.headers = {}
        if password:
            self.headers["Authorization"] = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()

    def open(self, path, post=False):
        return urllib.request.urlopen(urllib.request.Request(self.base + path, data=b"" if post else None, headers=self.headers), timeout=20)

    def photo(self, full=False):
        """One picture as JPEG bytes."""
        return self.open("/photo" + ("?full=1" if full else "")).read()

    def frames(self):
        """The live video, one OpenCV picture at a time."""
        with self.open("/stream") as r:
            buf = b""
            while True:
                part = r.read1(65536)
                if not part:
                    return
                buf += part
                while (m := re.search(rb"Content-Length: (\d+)\r\n\r\n", buf)) and len(buf) >= m.end() + int(m[1]):
                    jpg, buf = buf[m.end() : m.end() + int(m[1])], buf[m.end() + int(m[1]) :]
                    picture = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                    if picture is not None:
                        yield picture

    def settings(self):
        return json.loads(self.open("/status").read())["controls"]

    def set(self, name, value):
        self.open(f"/set?{name}={value}", post=True).read()


def writer(path, picture, fps):
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (picture.shape[1], picture.shape[0]))
    if not out.isOpened():
        raise SystemExit("cannot write " + path)
    return out


def video(cam, path, seconds, fps=15):
    out, start, written = None, time.time(), 0
    for picture in cam.frames():
        now = time.time() - start
        out = out or writer(path, picture, fps)
        while written <= now * fps:  # repeat pictures where needed, so the video plays at real speed
            out.write(picture)
            written += 1
        if now >= seconds:
            break
    if out:
        out.release()
    print(f"saved {path}, {written / fps:.0f} seconds")


def timelapse(cam, path, every, count):
    out = None
    for i in range(count):
        started = time.time()
        try:
            picture = cv2.imdecode(np.frombuffer(cam.photo(), np.uint8), cv2.IMREAD_COLOR)
            out = out or writer(path, picture, 25)
            out.write(picture)
            print(f"\rpicture {i + 1} of {count}", end="", flush=True)
        except OSError as e:  # one lost picture should not end a long run
            print(f"\nskipped one: {e}")
        if i < count - 1:
            time.sleep(max(0, every - (time.time() - started)))
    if out:
        out.release()
    print(f"\nsaved {path}")


def moved(old, new, share):
    """True if more than this share of the picture changed clearly."""
    return float((cv2.absdiff(old, new) > 25).mean()) > share


def motion(cam, folder, seconds, share):
    os.makedirs(folder, exist_ok=True)
    background, last, start = None, 0, time.time()
    for picture in cam.frames():
        now = time.time()
        grey = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(picture, (320, 240)), cv2.COLOR_BGR2GRAY), (15, 15), 0)
        if background is None:
            background = grey.astype(np.float32)
        if now - start > 3 and now - last > 1 and moved(cv2.convertScaleAbs(background), grey, share):
            last = now
            name = os.path.join(folder, time.strftime("motion-%Y-%m-%d-%H-%M-%S.jpg"))
            cv2.imwrite(name, picture)
            print("movement:", name, flush=True)
        cv2.accumulateWeighted(grey, background, 0.05)  # slow light changes become part of the background
        if now - start > seconds:
            break


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("address")
    p.add_argument("--password", default=os.environ.get("CAMERA_PASSWORD"))
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("photo"); c.add_argument("file"); c.add_argument("--full", action="store_true")
    c = sub.add_parser("video"); c.add_argument("file"); c.add_argument("--seconds", type=float, default=10)
    c = sub.add_parser("timelapse"); c.add_argument("file"); c.add_argument("--every", type=float, default=10); c.add_argument("--count", type=int, default=100)
    c = sub.add_parser("motion"); c.add_argument("folder"); c.add_argument("--seconds", type=float, default=3600)
    c.add_argument("--share", type=float, default=0.01, help="how much of the picture must change, 0.01 = 1 percent")
    sub.add_parser("settings")
    c = sub.add_parser("set"); c.add_argument("pairs", nargs="+", metavar="name=value")
    a = p.parse_args()
    cam = Camera(a.address, a.password)
    if a.command == "photo":
        data = cam.photo(a.full)
        open(a.file, "wb").write(data)
        print(f"saved {a.file}, {len(data) // 1024} KB")
    elif a.command == "video":
        video(cam, a.file, a.seconds)
    elif a.command == "timelapse":
        timelapse(cam, a.file, a.every, a.count)
    elif a.command == "motion":
        motion(cam, a.folder, a.seconds, a.share)
    elif a.command == "settings":
        for s in cam.settings():
            print(f"{s['name']:16}{s['value']:5}   {s['min']} to {s['max']}   {s['label']}")
    else:
        for pair in a.pairs:
            cam.set(*pair.split("=", 1))
            print("set", pair)
