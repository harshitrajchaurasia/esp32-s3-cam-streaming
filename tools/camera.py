"""Install the camera app on a board, and use the camera from a computer: photos, video files, time-lapse, motion detection.

Start it without anything behind it for a menu. Or give a command:

    python camera.py install
    python camera.py esp32cam.local open
    python camera.py esp32cam.local photo picture.jpg --full
    python camera.py esp32cam.local video clip.mp4 --seconds 30
    python camera.py esp32cam.local timelapse day.mp4 --every 60 --count 480
    python camera.py esp32cam.local motion pictures/ --seconds 3600
    python camera.py esp32cam.local settings
    python camera.py esp32cam.local set size=4 brightness=1

If the camera has a password, add --password or set the variable CAMERA_PASSWORD.
Needs: pip install opencv-python numpy esptool certifi
"""
import argparse, base64, getpass, hashlib, json, os, re, ssl, sys, tempfile, time, urllib.error, urllib.request, webbrowser
import cv2
import numpy as np

RELEASE = "https://api.github.com/repos/harshitrajchaurasia/esp32-s3-cam-streaming/releases/latest"
USB_CHIPS = {0x303A: "USB socket", 0x1A86: "UART socket"}  # Espressif, and the CH340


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


def download(url):
    import certifi  # the executables have no other list of trusted certificates

    request = urllib.request.Request(url, headers={"User-Agent": "esp32-s3-cam"})
    return urllib.request.urlopen(request, timeout=60, context=ssl.create_default_context(cafile=certifi.where())).read()


def newest_firmware():
    """Downloads the firmware for a new board from the latest release and checks it. Returns the file name."""
    files = {a["name"]: a["browser_download_url"] for a in json.loads(download(RELEASE))["assets"]}
    name = next(n for n in files if n.endswith("-full.bin"))
    print("downloading", name)
    data = download(files[name])
    if hashlib.sha256(data).hexdigest() + "  " + name not in download(files["SHA256SUMS.txt"]).decode().splitlines():
        raise SystemExit("The download is damaged. Please try again.")
    path = os.path.join(tempfile.mkdtemp(prefix="esp32cam-"), name)
    with open(path, "wb") as f:
        f.write(data)
    return path


def esptool(*args):
    import esptool as tool

    try:
        tool.main(list(args))
    except SystemExit as e:  # it ends the program when it is done, also when all went well
        if e.code:
            raise
    except (tool.FatalError, OSError) as e:
        raise SystemExit(f"{e}\nHold BOOT, tap RESET, let go of BOOT, then try again. Close other programs that use the board.")


def choose_port():
    from serial.tools import list_ports

    ports = [p for p in list_ports.comports() if p.vid in USB_CHIPS]
    if not ports:
        raise SystemExit("No board found. Use a USB cable that carries data and the socket marked USB. Or hold BOOT, tap RESET, let go of BOOT.")
    for i, p in enumerate(ports, 1):
        print(f"  {i}  {p.device}  ({USB_CHIPS[p.vid]})")
    if len(ports) == 1:
        return ports[0].device
    pick = input("Which one is the camera board? ").strip()
    if not pick.isdigit() or not 1 <= int(pick) <= len(ports):
        raise SystemExit("Nothing installed.")
    return ports[int(pick) - 1].device


def install(args=()):
    p = argparse.ArgumentParser(prog="install", description="Put the camera app on a board that is connected by USB.")
    p.add_argument("--port", help="for example COM10 or /dev/ttyACM0")
    p.add_argument("--file", help="use this -full.bin file instead of downloading the latest one")
    p.add_argument("--yes", action="store_true", help="do not ask before replacing what is on the board")
    p.add_argument("--check", action="store_true", help="only download and check the firmware")
    a = p.parse_args(args)
    if a.check:
        esptool("image-info", a.file or newest_firmware())
        return print("The firmware is fine. Nothing was installed.")
    port = a.port or choose_port()
    print("Only for the ESP32-S3 CAM with 16 MB flash and 8 MB PSRAM.")
    if not a.yes and input(f"This replaces everything on the board at {port}, also its settings. Type yes to go on: ").strip().lower() != "yes":
        raise SystemExit("Nothing installed.")
    esptool("--chip", "esp32s3", "--port", port, "write-flash", "0", a.file or newest_firmware())
    print("""
Done. Now:
  1. Press RESET on the board and wait 15 seconds.
  2. On your phone, join the Wi-Fi network ESP32-CAM-Setup and choose your home Wi-Fi.
  3. Back on your home Wi-Fi, open http://esp32cam.local/""")


def explain(e):
    if isinstance(e, urllib.error.HTTPError):
        return "Wrong or missing password." if e.code == 401 else f"The camera refused: {e.read().decode(errors='replace')}"
    return f"No answer ({e}). Is the camera on, and are you on the same Wi-Fi? Try its number address instead of the name."


def menu():
    cam, password = None, os.environ.get("CAMERA_PASSWORD")
    folder = os.path.join(os.path.expanduser("~"), "ESP32-CAM")

    def number(question, usual):
        text = input(f"{question} [{usual}]: ").strip()
        return float(text) if text else usual

    while True:
        print("""
ESP32-S3 CAM
  1  Install the camera app on a board (USB cable)
  2  Open the camera page
  3  Take a full-size photo
  4  Record a video
  5  Time-lapse
  6  Save a picture whenever something moves
  0  Quit""")
        try:
            pick = input("Your choice: ").strip()
            if pick in ("0", ""):
                return
            if pick == "1":
                install()
                continue
            if pick not in ("2", "3", "4", "5", "6"):
                continue
            if not cam:
                cam = Camera(input("Address of the camera [esp32cam.local]: ").strip() or "esp32cam.local", password)
            if pick == "2":
                webbrowser.open(cam.base)
                continue
            try:
                cam.settings()
            except urllib.error.HTTPError as e:
                if e.code != 401:
                    raise
                cam = Camera(cam.base[7:], getpass.getpass("Password of the camera: "))
                cam.settings()
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, time.strftime("%Y-%m-%d-%H-%M-%S"))
            if pick == "3":
                with open(path + ".jpg", "wb") as f:
                    f.write(cam.photo(full=True))
                print("saved", path + ".jpg")
            elif pick == "4":
                video(cam, path + ".mp4", number("How many seconds", 10))
            elif pick == "5":
                timelapse(cam, path + ".mp4", number("Seconds between pictures", 10), int(number("How many pictures", 100)))
            else:
                print("Pictures go to", folder, "- stop with Ctrl+C")
                motion(cam, folder, float("inf"), 0.01)
        except OSError as e:
            print(explain(e))
            cam = None
        except ValueError:
            print("Please enter a number.")
        except SystemExit as e:
            print(e)
        except KeyboardInterrupt:
            print("\nstopped")
        except EOFError:
            return


def main(args):
    if not args:
        return menu()
    if args[0] == "install":
        return install(args[1:])
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("address")
    p.add_argument("--password", default=os.environ.get("CAMERA_PASSWORD"))
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("photo"); c.add_argument("file"); c.add_argument("--full", action="store_true")
    c = sub.add_parser("video"); c.add_argument("file"); c.add_argument("--seconds", type=float, default=10)
    c = sub.add_parser("timelapse"); c.add_argument("file"); c.add_argument("--every", type=float, default=10); c.add_argument("--count", type=int, default=100)
    c = sub.add_parser("motion"); c.add_argument("folder"); c.add_argument("--seconds", type=float, default=3600)
    c.add_argument("--share", type=float, default=0.01, help="how much of the picture must change, 0.01 = 1 percent")
    sub.add_parser("open", help="show the camera page in the browser")
    sub.add_parser("settings")
    c = sub.add_parser("set"); c.add_argument("pairs", nargs="+", metavar="name=value")
    a = p.parse_args(args)
    cam = Camera(a.address, a.password)
    if a.command == "open":
        webbrowser.open(cam.base)
    elif a.command == "photo":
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


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except OSError as e:
        raise SystemExit(explain(e))
    except KeyboardInterrupt:
        print("\nstopped")
