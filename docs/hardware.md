# The board

Edgehax ESP32-S3 CAM, N16R8. "Checked" means I read or measured it on my board.

| Part | Value | |
|---|---|---|
| Chip | ESP32-S3 rev v0.2, two cores, 240 MHz | Checked |
| Flash | 16 MB | Checked |
| PSRAM | 8 MB, octal ("OPI") | Checked |
| Camera | OV2640, 2 megapixels, up to 1600x1200 | Checked |
| Radio | Wi-Fi 2.4 GHz, Bluetooth 5 LE | From the datasheet |
| USB | Two USB-C sockets, `USB` and `UART` | Checked |
| Buttons | BOOT (GPIO 0) and RESET | |

The label on my camera module says `8225N V2.0 171026`. That's a maker's code. The sensor identifies itself as an OV2640 (ID `0x26`).

## The two USB sockets

| Socket | How it works | Windows shows | "USB CDC On Boot" in Arduino |
|---|---|---|---|
| `USB` | Straight into the chip | USB Serial Device | Enabled |
| `UART` | Through a CH340 chip | USB-SERIAL CH340 | Disabled |

Both can program the board. If the Serial Monitor stays empty, this setting is the usual reason.

## Camera pins

I read these out of the factory firmware and proved them with a photo. Edgehax's own [sample code](https://github.com/edgehax/CAMPRO) uses the same map, `CAMERA_MODEL_ESP32S3_CAM_LCD`.

| Signal | GPIO | | Signal | GPIO |
|---|---|---|---|---|
| XCLK (clock to the camera) | 40 | | D3 | 3 |
| SDA (control) | 17 | | D4 | 12 |
| SCL (control) | 18 | | D5 | 42 |
| D0 | 13 | | D6 | 41 |
| D1 | 47 | | D7 | 39 |
| D2 | 14 | | VSYNC | 21 |
| PCLK | 11 | | HREF | 38 |

Reset and power-down aren't connected, so use -1.

## Which pins are left

| GPIO | State |
|---|---|
| 2, 4, 5, 6, 7, 8, 9, 15, 16, 48 | Nothing pulls on them, so good candidates for your own parts. Check that the pin is on your header |
| 1, 10 | Something on the board pulls them up. See the card slot below |
| 0 | BOOT button |
| 45, 46 | Read by the chip at start. Avoid them, or make sure nothing pulls them while it starts |
| 19, 20 | USB |
| 43, 44 | The `UART` socket |
| 26 to 32 | Flash. Never use |
| 33 to 37 | PSRAM. Never use |

ADC2 pins (11 to 20) can't measure voltages reliably while Wi-Fi is on. For analogue sensors use 2, 4, 5, 6, 7, 8 or 9.

## The microSD slot

I haven't got the slot working yet, and Edgehax's sample code doesn't use it. What I know:

- The pins many S3 camera boards use for the card (39, 38, 40) are camera pins here, so those examples can't work.
- GPIO 10 is pulled up. It is the chip's standard select pin for a card, and its partners are GPIO 11, 12 and 13. All three are in use by the camera.

If that is how the slot is wired, card and camera can't run at the same time. This is a guess from measurements, not proven. The app doesn't use the card. It saves photos and videos through the browser instead.

## Power

It runs from a computer's USB port or a phone charger. I measured the same video speed on both.
