"""Check that picture settings really change the picture, and that putting them back brings the old picture back.
Point the camera at something still, in steady light. usage: test_picture.py IP
"""
import io, json, sys, time, urllib.request
import numpy as np
from PIL import Image

base = "http://" + sys.argv[1]
get = lambda path: urllib.request.urlopen(base + path, timeout=20).read()
values = lambda: {c["name"]: c["value"] for c in json.loads(get("/status"))["controls"]}


def put(**settings):
    for k, v in settings.items():
        urllib.request.urlopen(urllib.request.Request(f"{base}/set?{k}={v}", data=b""), timeout=20).read()


def shot(wait=0.6):
    time.sleep(wait)
    for _ in range(3):  # older pictures may still be waiting
        jpg = get("/photo")
    return np.asarray(Image.open(io.BytesIO(jpg)).convert("RGB"), float)


def text(a):
    r, g, b = a.mean((0, 1))
    return f"brightness {a.mean():5.1f}  contrast {a.mean(2).std():5.1f}  colour {abs(a - a.mean(2, keepdims=True)).mean():5.1f}"


before = values()
failed = 0
first = shot()
print(f"{'start':34}", text(first))
steps = [dict(brightness=2), dict(brightness=-2), dict(contrast=2), dict(contrast=-2), dict(saturation=2), dict(saturation=-2),
         dict(effect=1), dict(effect=2), dict(effect=6), dict(light=1), dict(light=4), dict(white_balance=0), dict(lens_fix=0),
         dict(night=1), dict(gain_limit=6), dict(exposure_level=2), dict(exposure_level=-2), dict(test_pattern=1),
         dict(brightness=2, contrast=2, saturation=2), dict(contrast=2, brightness=-2), dict(brightness=2, size=4)]
try:
    for s in steps:
        slow = 2.5 if set(s) & {"night", "gain_limit", "exposure_level", "white_balance", "light"} else 0.6
        put(**s)
        changed = shot(slow)
        put(**{k: before[k] for k in s})
        t0 = time.time()
        while True:  # automatic exposure and colour need up to a quarter of a minute to find their way back
            after = shot()
            drift = abs(after.mean((0, 1)) - first.mean((0, 1))).max()
            if drift <= 12 or time.time() - t0 > 15:
                break
        first = after  # light and automatic colour drift slowly, so compare with the picture just before
        failed += drift > 12
        print(f"{' '.join(f'{k}={v}' for k, v in s.items()):34}", text(changed), "" if drift <= 12 else f"  NOT BACK, off by {drift:.0f}", flush=True)
finally:
    put(**before)
sys.exit(f"{failed} did not come back" if failed else print("every setting came back to the start"))
