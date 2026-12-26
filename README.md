# ESP32-S3 CAM: getting usable video out of a cheap camera board

I bought an Edgehax ESP32-S3 CAM (N16R8, OV2640) and wanted live video in a browser. The first working stream ran at about one picture per second. It now does 10 to 15 at 800x600, on the same board, camera and router.

Two things were in the way:

- **TCP was waiting, not the radio.** The Arduino core lets the board have only 5744 unconfirmed bytes on the way at a time. Raising that to about 23 KB took SVGA from 6.9 to 10.0 pictures/s and UXGA from 2.3 to 4.2, with nothing else changed.
- **The camera clock matters more than you'd expect.** At the usual 20 MHz, Wi-Fi on this board falls apart. At 12 MHz it is steady, and faster than at 8.

The full story, with numbers and the parts I still can't explain, is in [docs/whitepaper.md](docs/whitepaper.md). What's left to do is in [TODO.md](TODO.md).

## Try it

You need the Arduino IDE with the `esp32` core (I used 3.3.12). The Python tools need `pip install pyserial pillow numpy`.

1. In `wifi_live_stream/`, copy `secrets.example.h` to `secrets.h` and fill in your Wi-Fi name and password. The board only does 2.4 GHz.
2. Pick "ESP32S3 Dev Module" and set: USB CDC On Boot **Enabled** (for the socket marked `USB`), Flash Size 16MB, Partition Scheme "16M Flash (3MB APP/9.9MB FATFS)", PSRAM "OPI PSRAM".
3. Upload `wifi_live_stream.ino` and open the Serial Monitor at 115200. The board prints its address every 10 seconds.
4. Open that address in a browser.

There is no password on the page, so anyone on your Wi-Fi can watch. Only one viewer at a time: the newest one wins.

With `arduino-cli`, the same settings are:

```
esp32:esp32:esp32s3:UploadSpeed=921600,USBMode=hwcdc,CDCOnBoot=cdc,FlashMode=qio,FlashSize=16M,PartitionScheme=app3M_fat9M_16MB,PSRAM=opi,CPUFreq=240
```

## Which size to pick

Use the links on the page, or something like `/?size=hd&q=10`. `q` goes from 5 to 63, and lower means a better picture and a bigger file.

| Size | q | Pictures/s | KB per picture |
|---|---|---|---|
| SVGA 800x600, plain view | 10 | 15.4 | 17 |
| SVGA, plain view, 10-minute run | 12 | 15.3 | 16 |
| SVGA, busy view | 12 | 9.6-10.9 | 36 |
| XGA 1024x768 | 10 | 7.5 | 38 |
| HD 1280x720 | 10 | 7.2 | 39 |
| UXGA 1600x1200 | 10 | 5.8 | 92 |
| UXGA | 6 | 4.5 | 148 |

SVGA (q12, the default) is best for movement. HD is the one I'd pick for detail: side by side it looked almost as clean as UXGA. Apart from the 10-minute one, these are short runs with a strong signal (about -50 dBm), so expect less further from the router.

## Camera pins

Most guides for S3 camera boards use XCLK 15, SDA 4, SCL 5. That does **not** work here and fails with error `0x106`. This board matches Espressif's `CAMERA_MODEL_ESP32S3_CAM_LCD`:

| XCLK | SDA | SCL | D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7 | VSYNC | HREF | PCLK |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 40 | 17 | 18 | 13 | 47 | 14 | 3 | 12 | 42 | 41 | 39 | 21 | 38 | 11 |

GPIO 35, 36 and 37 belong to the PSRAM, so leave them alone.

## What's in here

| Folder | What it does |
|---|---|
| `wifi_live_stream/` | The video stream, plus `measure_stream.py` for speed and ping |
| `usb_photo_capture/` | Takes one photo over the USB cable. Start here if you're not sure the camera works |
| `wifi_speed_test/` | Measures the network alone, with the camera on or off |
| `camera_bus_probe/` | Looks for the camera on its control bus without using the driver |
| `tools/` | Record the stream, count noise lines, read camera pins out of a factory firmware |

Stuck? [TROUBLESHOOTING.md](TROUBLESHOOTING.md) lists every problem I ran into.

## Before you overwrite the factory firmware

Back it up. My pin map came out of that backup.

```
python -m esptool --port COM10 read-flash 0 ALL backup.bin
python -m esptool --port COM10 write-flash 0 backup.bin
```

The second line puts it back. Keep the file to yourself, since a flash backup can contain saved Wi-Fi passwords.
