# Connecting other programs

Everything on the camera page uses plain web addresses, and your own programs can use them too. The examples use `esp32cam.local`. Use the number address if that name doesn't work for you.

## Addresses

| Address | Method | Answer |
|---|---|---|
| `/` | GET | The camera page |
| `/stream` | GET | Live video as MJPEG |
| `/photo` | GET | One JPEG in the current size |
| `/photo?full=1` | GET | One 1600x1200 JPEG |
| `/status` | GET | JSON: speed, signal, version, running time, camera clock in use, and every setting with its range |
| `/set?name=value` | POST | Changes one setting and remembers it |
| `/device?name=...` or `?password=...` | POST | Changes the network name or password, then restarts. An empty password removes it |
| `/defaults` | POST | Picture settings back to the start, then restarts |
| `/restart-camera` | POST | Restarts only the camera |
| `/restart` | POST | Restarts the board |
| `/forget` | POST | Forgets Wi-Fi, name and password |
| `/update` | POST | Firmware update as a form upload. Needs a password to be set |

`/stream` also takes `size`, `q` and `xclk`, for example `/stream?size=hd&q=10`. These apply at once, for everyone watching, but are forgotten after a restart. Sizes are `qvga`, `vga`, `svga`, `xga`, `hd` and `uxga`.

If a password is set, every address needs it (HTTP Basic, user `admin`).

Setting names: `size` (0 to 5, in the order above), `q`, `brightness`, `contrast`, `saturation`, `light`, `effect`, `hmirror`, `vflip`, `auto_exposure`, `exposure_level`, `night`, `exposure`, `auto_gain`, `gain_limit`, `gain`, `white_balance`, `lens_fix`, `black_pixels`, `white_pixels`, `test_pattern`, `xclk`. Ranges are in `/status`.

## From the command line

```
curl -o photo.jpg "http://esp32cam.local/photo?full=1"
curl -X POST "http://esp32cam.local/set?brightness=1"
curl -u admin:yourpassword http://esp32cam.local/status
```

## Python

`tools/camera.py` does the common jobs (`pip install opencv-python numpy`). It also comes as a [program without Python](desktop.md):

```
python tools/camera.py esp32cam.local photo picture.jpg --full
python tools/camera.py esp32cam.local video clip.mp4 --seconds 30
python tools/camera.py esp32cam.local timelapse day.mp4 --every 60 --count 480
python tools/camera.py esp32cam.local motion pictures/ --seconds 3600
python tools/camera.py esp32cam.local set size=4 brightness=1
```

You can also use it from your own code:

```python
from camera import Camera

cam = Camera("esp32cam.local")          # add password="..." if you set one
cam.set("size", 2)
open("photo.jpg", "wb").write(cam.photo(full=True))
for picture in cam.frames():            # OpenCV pictures, one after another
    print(picture.shape)
```

## OpenCV

```python
import cv2

video = cv2.VideoCapture("http://esp32cam.local/stream")
while True:
    ok, picture = video.read()
    if not ok:
        break
    cv2.imshow("camera", picture)
    if cv2.waitKey(1) == 27:   # Esc
        break
```

## VLC, OBS, Home Assistant

I haven't tested these three myself, but they all accept MJPEG:

- **VLC:** Media > Open Network Stream > `http://esp32cam.local/stream`
- **OBS:** add a Browser source with the address `http://esp32cam.local/stream`
- **Home Assistant:** add the "MJPEG IP Camera" integration, with MJPEG URL `http://<number address>/stream` and still image URL `http://<number address>/photo`

Only three programs can watch at once. A fourth takes the place of one that is already watching.

## On another web page

```html
<img src="http://esp32cam.local/stream" alt="Camera">
```

This works from a page opened over `http`. Pages on `https` may block it, because the camera has no encryption. Changing settings from another website is refused on purpose.
