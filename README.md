# ESP32-S3 CAM: a camera app and a guide to the board

Everything I worked out about the Edgehax ESP32-S3 CAM (N16R8, OV2640): a ready-made network camera you can install without writing code, the pins and settings for your own projects, and why most examples run slowly on it.

![The camera page, showing the sensor's built-in test pattern](docs/images/camera-page.png)

**[Try the demo or install it from your browser](https://esp32-cam.saakura.dev/)**. The demo runs without a board, and below it the speed-up from this write-up plays at its measured rate.

## What the app does

- Live video in the browser, 10 to 15 pictures per second at 800x600, for up to three people at once
- Photos, including full 1600x1200 ones while the video runs at a smaller size
- Video recording, saved on your computer or phone
- 22 picture settings, remembered after a power cut, plus presets for smooth video, detail and dark rooms
- Wi-Fi setup from your phone, no code to edit
- Optional password, and updates from the browser
- Restarts the camera by itself if it stops giving pictures, and slows it down for a while when Wi-Fi struggles
- Plain web addresses for your own programs, and a Python tool for time-lapse and motion detection

## Start here

| I want to... | Go to |
|---|---|
| Install the camera app | [Getting started](docs/getting-started.md) |
| Use it from Windows, Linux or a Mac | [Desktop program](docs/desktop.md) |
| Know what a button or setting does | [Using the app](docs/using-the-app.md) |
| Get pictures into Python, OpenCV, VLC or Home Assistant | [Connecting other programs](docs/api.md) |
| Know which pins the camera uses and which are free | [The board](docs/hardware.md) |
| Find schematics, pinouts and datasheets | [Links](docs/hardware.md#schematics-pinouts-and-datasheets) |
| Write my own sketch or change the app | [Building from source](docs/build.md) |
| Publish my own release | [Making a release](docs/releasing.md) |
| Fix a problem | [Troubleshooting](TROUBLESHOOTING.md) |
| Read how the slow video was tracked down | [Whitepaper](docs/whitepaper.md) |

## If you only need the pins

Most guides for S3 camera boards use XCLK 15, SDA 4, SCL 5. That does **not** work here and fails with error `0x106`. This board matches Espressif's `CAMERA_MODEL_ESP32S3_CAM_LCD`:

| XCLK | SDA | SCL | D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7 | VSYNC | HREF | PCLK |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 40 | 17 | 18 | 13 | 47 | 14 | 3 | 12 | 42 | 41 | 39 | 21 | 38 | 11 |

Use a 12 MHz camera clock if Wi-Fi is on, or 8 MHz to be safest. The usual 20 MHz often makes video stutter badly.

## What's in the repo

| Folder | What it is |
|---|---|
| `camera_app/` | The camera app |
| `examples/camera_basics/` | The smallest working camera sketch, to start your own project from |
| `usb_photo_capture/` | One photo over the USB cable, no Wi-Fi. Good for checking a new board |
| `tools/camera.py` | The desktop program: install, photos, video files, time-lapse and motion detection |
| `tools/` (the rest) | The tests and measuring tools I used |
| `wifi_speed_test/`, `camera_bus_probe/` | Diagnosis sketches |
| `docs/` | The guides |

## Good to know

This was built and measured on one board. Three things are still unexplained: thin horizontal lines in some pictures, spells of very bad Wi-Fi that the app can only soften, and a 4-second freeze I saw in one session. All are described in [Troubleshooting](TROUBLESHOOTING.md), and [TODO.md](TODO.md) lists what's next. If you have the same board, reports of what you see are very welcome.

This is a personal project, not connected to Edgehax or Espressif. MIT licensed.
