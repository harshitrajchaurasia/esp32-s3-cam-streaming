# The desktop program

One program for Windows, Linux and macOS. It puts the camera app on your board and takes photos, videos, time-lapses and motion pictures from your computer. You don't need Python for it.

## Download

From the [latest release](../../../releases/latest):

| Computer | File |
|---|---|
| Windows 10 or 11 | `esp32-s3-cam-windows-x64.exe` |
| Linux PC | `esp32-s3-cam-linux-x64.tar.gz` |
| Raspberry Pi and other ARM Linux, 64-bit | `esp32-s3-cam-linux-arm64.tar.gz` |
| Mac with an M chip | `esp32-s3-cam-macos-apple-silicon.tar.gz` |
| Mac with an Intel chip | `esp32-s3-cam-macos-intel.tar.gz` |
| Anything with Python 3.10 or newer | `esp32-s3-cam.py` |

## Start it

**Windows:** double-click the file. Windows may say it protected your PC, because I don't pay for a signing certificate. Choose **More info**, then **Run anyway**. Virus scanners sometimes complain about programs packed this way. If you'd rather not trust it, use the Python file, which you can read.

**Linux:**

```
tar -xzf esp32-s3-cam-linux-x64.tar.gz
./esp32-s3-cam
```

If installing on the board fails with "permission denied", add yourself to the group that may use USB ports, then log out and in again: `sudo usermod -aG dialout $USER`. On Arch the group is `uucp`. The Linux programs are built on Ubuntu 22.04, so older systems may refuse to start them.

**macOS:** in the Terminal, in your Downloads folder:

```
tar -xzf esp32-s3-cam-macos-apple-silicon.tar.gz
xattr -d com.apple.quarantine esp32-s3-cam
./esp32-s3-cam
```

The second line tells macOS that you trust this file, since it isn't signed by Apple. If it says "No such xattr", carry on. The Mac programs are built on macOS 15, and older versions may not work.

**Python file:**

```
python -m pip install opencv-python numpy esptool certifi
python esp32-s3-cam.py
```

On an Intel Mac, use `opencv-python==4.12.0.88`. Newer versions there can't write video files.

The first start of the packed programs takes a few seconds, because they unpack themselves.

## The menu

```
ESP32-S3 CAM
  1  Install the camera app on a board (USB cable)
  2  Open the camera page
  3  Take a full-size photo
  4  Record a video
  5  Time-lapse
  6  Save a picture whenever something moves
  0  Quit
```

Photos and videos go to the folder `ESP32-CAM` in your home folder. Number 1 downloads the newest firmware and asks before it replaces anything on the board. It only starts writing if you type `yes`.

## Commands

The same program works without the menu, for scripts. Replace `esp32-s3-cam` with the name of your file.

```
esp32-s3-cam install
esp32-s3-cam install --port COM10 --file my-full.bin
esp32-s3-cam esp32cam.local open
esp32-s3-cam esp32cam.local photo picture.jpg --full
esp32-s3-cam esp32cam.local video clip.mp4 --seconds 30
esp32-s3-cam esp32cam.local timelapse day.mp4 --every 60 --count 480
esp32-s3-cam esp32cam.local motion pictures/ --seconds 3600
esp32-s3-cam esp32cam.local settings
esp32-s3-cam esp32cam.local set size=4 brightness=1
```

If the camera has a password, put `--password yours` before the address, or set the variable `CAMERA_PASSWORD`.

## What was tested

Each program runs through `tools/test_camera_tool.py` on its own system before it goes into a release: photo, video, time-lapse, motion, password, the menu, and downloading the firmware. That test uses a pretend camera. Writing to a real board was tested on Windows only. If you try it on Linux or a Mac, please tell me how it went.

## What's inside

The program is `tools/camera.py`, packed with [PyInstaller](https://pyinstaller.org/). It contains [esptool](https://github.com/espressif/esptool) (GPL 2 or later), [OpenCV](https://opencv.org/) (Apache 2.0) with FFmpeg (LGPL), [NumPy](https://numpy.org/) (BSD) and Python. My own code is MIT. The source of the packed programs is this repo plus those projects.
