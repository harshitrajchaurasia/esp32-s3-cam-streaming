# Changes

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
