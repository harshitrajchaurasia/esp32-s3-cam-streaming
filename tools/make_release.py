"""Build the files for a GitHub release from what is committed, so no private file can slip in.
usage: make_release.py <arduino-cli> <output folder>
Makes a full image for new boards, an update for the camera page, and checksums. Needs esptool.
"""
import glob, hashlib, io, os, re, subprocess, sys, tarfile, tempfile

cli, out = sys.argv[1], os.path.abspath(sys.argv[2])
repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FQBN = ("esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashMode=qio,FlashSize=16M,"
        "PartitionScheme=app3M_fat9M_16MB,PSRAM=opi,CPUFreq=240")
os.makedirs(out, exist_ok=True)

with tempfile.TemporaryDirectory() as tmp:
    tar = subprocess.run(["git", "-C", repo, "archive", "HEAD", "camera_app"], check=True, capture_output=True).stdout
    tarfile.open(fileobj=io.BytesIO(tar)).extractall(tmp, filter="data")
    sketch = os.path.join(tmp, "camera_app")
    assert not os.path.exists(os.path.join(sketch, "secrets.h")), "secrets.h must never be committed"
    version = re.search(r'APP_VERSION "([^"]+)"', open(os.path.join(sketch, "camera_app.ino"), encoding="utf-8").read())[1]
    build = os.path.join(tmp, "build")
    home = os.path.expanduser("~")  # error messages contain source paths; keep your user name out of them
    hide = [x for lang in ("c", "cpp") for x in ("--build-property", f'compiler.{lang}.extra_flags="-fmacro-prefix-map={home}=~"')]
    subprocess.run([cli, "compile", "--clean", "-b", FQBN, *hide, "--output-dir", build, sketch], check=True)
    app = os.path.join(build, "camera_app.ino.bin")
    boot_app0 = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Arduino15\packages\esp32\hardware\esp32\*\tools\partitions\boot_app0.bin"))
    boot_app0 += glob.glob(os.path.expanduser("~/.arduino15/packages/esp32/hardware/esp32/*/tools/partitions/boot_app0.bin"))
    names = [f"esp32-s3-cam-v{version}-full.bin", f"esp32-s3-cam-v{version}-update.bin"]
    subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3", "merge-bin", "-o", os.path.join(out, names[0]),
                    "--flash-mode", "keep", "--flash-freq", "keep", "--flash-size", "keep",
                    "0x0", os.path.join(build, "camera_app.ino.bootloader.bin"), "0x8000", os.path.join(build, "camera_app.ino.partitions.bin"),
                    "0xe000", boot_app0[-1], "0x10000", app], check=True)
    data = open(app, "rb").read()
    open(os.path.join(out, names[1]), "wb").write(data)

# Last check: your user folder and your own Wi-Fi details, if you keep a secrets.h, must not be in the files.
for n in names:
    assert home.encode() not in open(os.path.join(out, n), "rb").read(), n + " contains the path of your user folder"
private = os.path.join(repo, "camera_app", "secrets.h")
if os.path.exists(private):
    for text in re.findall(r'"([^"]{4,})"', open(private, encoding="utf-8").read()):
        for n in names:
            assert text.encode() not in open(os.path.join(out, n), "rb").read(), n + " contains your Wi-Fi details"
with open(os.path.join(out, "SHA256SUMS.txt"), "w", newline="\n") as f:
    for n in names:
        f.write(hashlib.sha256(open(os.path.join(out, n), "rb").read()).hexdigest() + "  " + n + "\n")
print("done:", *names)
