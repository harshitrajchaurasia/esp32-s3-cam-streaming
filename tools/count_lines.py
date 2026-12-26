"""Count thin horizontal noise lines in recorded frames.
usage: count_lines.py DIR [DIR...]     count_lines.py --selftest
A line = one pixel row that differs the same way from the rows above and below, across most of
the width. Rows flagged in more than half the frames are scene detail, not noise, and ignored.
"""
import sys, glob, os, collections
import numpy as np
from PIL import Image

LIMIT = 2.5  # brightness steps (0-255); finds the lines seen in real screenshots, misses the faintest


def line_rows(rgb):
    a = rgb.astype(np.float32)
    up, down = a[2:-2] - a[:-4], a[2:-2] - a[4:]  # against rows two above and two below
    d = np.where(up * down > 0, np.sign(up) * np.minimum(np.abs(up), np.abs(down)), 0)  # must differ from both
    m = np.abs(np.median(d, axis=1)).max(axis=1)  # median: short scene edges do not count
    return set((np.nonzero(m > LIMIT)[0] + 2).tolist())


def analyze(folder):
    files = sorted(glob.glob(f"{folder}/*.jpg"))
    per = [line_rows(np.asarray(Image.open(f).convert("RGB"))) for f in files]
    seen = collections.Counter(r for p in per for r in p)
    fixed = {r for r, n in seen.items() if n > len(files) / 2}
    moving = [len(p - fixed) for p in per]
    return len(files), sum(moving) / len(files), sum(1 for n in moving if n) / len(files), len(fixed)


def selftest():
    img = np.random.default_rng(0).integers(98, 103, (100, 200, 3)).astype(np.uint8)
    assert not line_rows(img)
    img[50] += 20
    assert line_rows(img) == {50}, line_rows(img)


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        selftest()
        print("selftest ok")
    else:
        for d in sys.argv[1:]:
            n, avg, share, fixed = analyze(d)
            print(f"{os.path.basename(d.rstrip('/'))}: {n} frames, {avg:.2f} moving lines/frame, "
                  f"{share * 100:.0f}% of frames have one, {fixed} fixed rows")
