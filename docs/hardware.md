# The board

Edgehax ESP32-S3 CAM, N16R8. "Checked" means I read or measured it on my board.

[Block diagram](#block-diagram) | [Camera pins](#camera-pins) | [Free pins](#which-pins-are-left) | [Schematics, pinouts and datasheets](#schematics-pinouts-and-datasheets)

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

## Block diagram

I drew this from my own measurements. It isn't an official drawing.

```mermaid
flowchart LR
  USB["USB socket"] -->|"GPIO 19, 20"| S3
  UART["UART socket"] --> CH340["CH340 USB chip"] -->|"GPIO 43, 44"| S3
  BOOT["BOOT button"] -->|"GPIO 0"| S3
  RESET["RESET button"] -->|"EN"| S3
  S3["ESP32-S3<br/>16 MB flash, 8 MB PSRAM"]
  S3 -->|"clock: GPIO 40"| CAM
  S3 <-->|"control: SDA 17, SCL 18"| CAM
  CAM["OV2640 camera"] -->|"picture data D0 to D7:<br/>13, 47, 14, 3, 12, 42, 41, 39"| S3
  CAM -->|"timing: VSYNC 21, HREF 38, PCLK 11"| S3
  SD["microSD slot"] -.-|"wiring not known"| S3
```

## The two USB sockets

| Socket | How it works | Windows shows | "USB CDC On Boot" in Arduino |
|---|---|---|---|
| `USB` | Straight into the chip | USB Serial Device | Enabled |
| `UART` | Through a CH340 chip | USB-SERIAL CH340 | Disabled |

Both can program the board. If the Serial Monitor stays empty, this setting is the usual reason.

## Camera pins

I read these out of the factory firmware and proved them with a photo. Edgehax's own [sample code](https://github.com/edgehax/CAMPRO) uses the same map, `CAMERA_MODEL_ESP32S3_CAM_LCD`. So does the schematic of Espressif's ESP32-S3-Korvo-2, linked below: all 14 camera pins are the same.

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
- The Korvo-2 has its card on GPIO 15 (clock), 7 (command) and 4 (data). I tried those here and found no card, but I can't say for sure that one was in the slot.
- GPIO 10 is pulled up. It is the chip's standard select pin for a card, and its partners are GPIO 11, 12 and 13. All three are in use by the camera.

If that is how the slot is wired, card and camera can't run at the same time. This is a guess from measurements, not proven. The app doesn't use the card. It saves photos and videos through the browser instead.

## Power

It runs from a computer's USB port or a phone charger. I measured the same video speed on both.

## Schematics, pinouts and datasheets

I haven't found a public schematic or pinout for this exact board. These are the closest and most useful documents.

> **Careful:** Edgehax has a file called [ESP32-S3-WROOM-N16R8-Pinout.pdf](https://edgehax.com/wp-content/uploads/2026/02/ESP32-S3-WROOM-N16R8-Pinout.pdf). It belongs to their [S3 Pro board](https://github.com/edgehax/esp32-s3-wroom1-n16r8), which has no camera. The module is the same type, but don't use it for the camera pins or the header of this board.

**This board**

| Link | What it's good for |
|---|---|
| [Edgehax product page](https://edgehax.com/product/esp32-s3-wroom-n16r8-cam-development-board-with-ov2640-2mp-camera/) | Photos and the maker's description |
| [Edgehax CAMPRO sample code](https://github.com/edgehax/CAMPRO) | Their face detection example, with the camera pins |
| [Espressif's `camera_pins.h`](https://github.com/espressif/arduino-esp32/blob/master/libraries/ESP32/examples/Camera/CameraWebServer/camera_pins.h) | Pin maps of many camera boards. Ours is `CAMERA_MODEL_ESP32S3_CAM_LCD` |

**Board design you can compare with**

The ESP32-S3-Korvo-2 is a bigger Espressif board with sound and a display. Its camera is wired to the same pins. Everything else is different, so only use it for the camera part.

| Link | What it's good for |
|---|---|
| [Korvo-2 schematic (PDF)](https://dl.espressif.com/dl/schematics/SCH_ESP32-S3-Korvo-2_V3.1.2_20240116.pdf) | Page 2 has the pin list, page 3 the camera connector |
| [Korvo-2 circuit board layout (PDF)](https://dl.espressif.com/dl/schematics/PCB_ESP32-S3-Korvo-2_V3.1_20221104.pdf) | How the parts and tracks are placed (V3.1) |
| [Korvo-2 user guide](https://docs.espressif.com/projects/esp-adf/en/latest/design-guide/dev-boards/user-guide-esp32-s3-korvo-2.html) | Description of that board |
| [Schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) and [layout guide](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) | Espressif's rules for designing your own ESP32-S3 board |

**Chips**

| Link | What it's good for |
|---|---|
| [ESP32-S3-WROOM-1 module datasheet (PDF)](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) | Pin layout and size of the module, electrical limits |
| [ESP32-S3 chip datasheet (PDF)](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) | What each pin can do |
| [ESP32-S3 technical reference (PDF)](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf) | Every register. Long |
| [GPIO notes](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html) | Pins with restrictions |
| [OV2640 datasheet (PDF)](https://dl.espressif.com/dl/schematics/Camera_OV2640.pdf) | The camera sensor and its registers |
| [CH340 chip](https://www.wch-ic.com/products/CH340.html) and [Windows driver](https://www.wch-ic.com/downloads/CH341SER_EXE.html) | The `UART` socket |

**Software**

| Link | What it's good for |
|---|---|
| [esp32-camera](https://github.com/espressif/esp32-camera) | The camera driver |
| [Arduino core for ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/) | Arduino documentation |
| [esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/) | Flashing and backups |

If you have an official schematic of this board, or know how the card slot is wired, please open an issue.
