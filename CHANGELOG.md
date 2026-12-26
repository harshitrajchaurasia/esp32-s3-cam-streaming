# Changes

## 1.1.0

- Desktop program for Windows, Linux and macOS, and the same as one Python file. It installs the app on a board and takes photos, videos, time-lapses and motion pictures
- `tools/camera.py` has a menu when started without a command
- Install button on the demo page
- The firmware itself is the same as 1.0.0, apart from its version number

## 1.0.0

First release of the camera app.

- Live video for up to three viewers, photos, full-size photos, recording in the browser
- 22 picture settings that survive a power cut, and three presets
- Wi-Fi setup from a phone, network name, optional password, update from the browser
- Larger TCP window and a 12 MHz camera clock, for 10 to 15 pictures per second at 800x600
- Works around a driver bug that leaves the picture dark after changing contrast
- Restarts the camera if it stops giving pictures
- Slows the camera clock when Wi-Fi struggles, and drops a viewer that stops reading after 4 seconds
- Keeps answering when a browser opens spare connections
- `tools/camera.py` for photos, video files, time-lapse and motion detection
