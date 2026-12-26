"""Grab one photo from usb_photo_capture.ino: python capture.py COM10 photo.jpg"""
import sys
import time

import serial

HELP = {
    "ERR init 0x105": "No camera answered on the control bus. Check pin map, then ribbon.",
    "ERR init 0x106": "Something answered, but its ID is not a known sensor. Check pin map, then ribbon.",
    "ERR no frame": "Sensor answered but sent no picture. Check ribbon (the data wires).",
    "ERR jpeg": "Got a raw picture but could not compress it to JPEG.",
}

port, out = sys.argv[1], sys.argv[2]
print(f"[1/3] Opening {port} (the USB cable is used as a serial line)")
with serial.Serial(port, 115200, timeout=10) as s:
    time.sleep(2)  # board may still be booting
    s.reset_input_buffer()
    print("[2/3] Sending 'p' = please take a photo")
    s.write(b"p")
    while True:
        line = s.readline().decode("utf-8", "replace").strip()
        if not line:
            sys.exit("No reply. Is usb_photo_capture uploaded, and no Serial Monitor holding the port?")
        print("      board says:", line)
        if line.startswith("ERR"):
            sys.exit(next((m for k, m in HELP.items() if line.startswith(k)), "Unknown error."))
        if line.startswith("JPEG "):
            break
    size = int(line.split()[1])
    print(f"[3/3] Receiving {size} bytes of JPEG")
    data = s.read(size)

if len(data) != size or data[:2] != b"\xff\xd8" or b"\xff\xd9" not in data[-64:]:
    sys.exit(f"bad image: got {len(data)} of {size} bytes")
with open(out, "wb") as f:
    f.write(data)
print(f"OK: saved {out} (checked it starts and ends like a real JPEG)")
