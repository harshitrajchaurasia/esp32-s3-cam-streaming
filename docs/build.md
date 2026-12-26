# Building from source

## Settings

Install the Arduino IDE and the `esp32` boards package by Espressif. I used version 3.3.12. Then choose:

| Setting | Value |
|---|---|
| Board | ESP32S3 Dev Module |
| USB CDC On Boot | Enabled (for the socket marked `USB`) |
| Flash Size | 16MB (128Mb) |
| Partition Scheme | 16M Flash (3MB APP/9.9MB FATFS) |
| PSRAM | OPI PSRAM |

The two that bite: with the wrong PSRAM setting the camera won't start, and with a 4 MB flash size and a 16 MB partition scheme the board restarts forever.

With `arduino-cli`:

```
arduino-cli compile --upload -p COM10 -b esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashMode=qio,FlashSize=16M,PartitionScheme=app3M_fat9M_16MB,PSRAM=opi,CPUFreq=240 camera_app
```

To skip the phone setup while you develop, copy `camera_app/secrets.example.h` to `secrets.h` and fill it in. Git ignores that file. Anyone who gets a `.bin` you built this way can read your Wi-Fi password out of it, so never share one. `tools/make_release.py` builds clean files.

## Your own project

Start from `examples/camera_basics`. It sets up the camera and takes a picture every two seconds. Three things to remember:

- Give every picture back with `esp_camera_fb_return`, or the camera stops after two.
- Keep the camera clock at 12 MHz or lower if you use Wi-Fi. If sending stalls, try 8.
- If you send video over TCP, copy `growSendWindow` from the app. It's the difference between about 120 KB/s and several times that.

## How the app is put together

| File | Contents |
|---|---|
| `camera_app.ino` | Everything the board does, in sections: camera, video, web pages, update, Wi-Fi |
| `page.h` | The camera page |
| `setup_page.h` | The Wi-Fi setup page |

`loop()` alternates between answering web requests and sending one picture to everyone watching.

**Adding a picture setting** takes one line in the `CONTROLS` list: name, text, range, how to read it and how to change it. The page builds its sliders from that list, and saving works by itself.

## A bug in the camera driver

On the OV2640, brightness, contrast, colour strength and effect share a few registers. The driver's own functions overwrite each other there. On my board, setting contrast to 2 and back to 0 with `set_contrast` dropped the average brightness from about 75 to 15 out of 255, and it stayed there. Setting colour strength switches brightness and contrast off.

`applyLook()` in the app writes all four together, which fixes it. If you use the driver directly, set brightness **after** contrast.

## Tests

They need a real board on the network.

| Command | Checks |
|---|---|
| `python tools/test_app.py <address>` | Every setting, photos, three viewers, a viewer that stops reading, protection against other websites |
| `python tools/test_app.py <address> --device update.bin` | Also password and update. Restarts the board and installs that file |
| `python tools/test_picture.py <address>` | That each setting really changes the picture, and goes back |
| `python tools/record_stream.py <address> out 10 "size=svga&q=12"` | Speed, gaps between pictures, damaged pictures |
| `python tools/count_lines.py out/*` | Thin horizontal lines in a recording |

## Making a release

Change `APP_VERSION`, add to `CHANGELOG.md`, commit, then:

```
python tools/make_release.py <path to arduino-cli> release
```

The demo page with its install button lives in the `gh-pages` branch. Run `python build.py <path to camera_app> <the full .bin file>` there after each release.

The release script builds from the last commit, not from your folder, and stops if your own Wi-Fi details end up in a file.
