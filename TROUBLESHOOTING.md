# S3 CAM troubleshooting

Pins and board facts are in [docs/hardware.md](docs/hardware.md).

## Quick table

| You see | Likely cause | Do |
|---|---|---|
| `0x106` `Detected camera not supported` | Wrong pin map (my case), or loose ribbon | Check pins first, then ribbon |
| `0x105` | Nothing answered on the control bus | Same checks |
| Init OK but no frame | Data pins wrong or ribbon half seated (not seen here) | Check D0-D7, VSYNC, HREF, PCLK |
| Stream very slow, ping to board high | Bad Wi-Fi spell, or a fast camera clock | Wait a minute, the app slows the camera clock by itself. If it keeps happening, set the camera clock to 8. See Case 8 |
| Page says "Wi-Fi is struggling" | The app went down to 8 MHz | Nothing, it tries the faster clock again later |
| Board will not join Wi-Fi | Name or password wrong, or 5 GHz | Read the network list the board prints |
| No network called ESP32-CAM-Setup | The camera already knows a Wi-Fi network | Hold BOOT for 5 seconds while it runs |
| `esp32cam.local` not found | Your device does not know `.local` names | Use the number address from your router or the Serial Monitor |
| Page asks for a password you forgot | | Hold BOOT for 5 seconds, then set the camera up again |
| Picture went dark after changing contrast | Driver bug, in sketches that use `set_contrast` | See Case 7 |
| Board restarts forever, `partition 3 invalid` | Flash size set to 4 MB | Set Flash Size to 16MB and upload again |
| Stream page stays blank | Board restarted or address changed | Refresh, read the address over serial |
| Board restarts when you close the Serial Monitor | The `USB` socket resets the chip when a program lets go of the port. Seen with Python on Windows | Nothing, it is back in about 10 seconds |
| Serial Monitor empty | Wrong USB socket setting | `USB` socket: CDC On Boot Enabled. `UART` socket: Disabled |
| COM port cannot be opened | Cable moved (port number changed) or another program holds it | List ports, close Serial Monitor |
| `UART` socket shows as `USB Serial`, error code 28 | CH340 driver missing | Install WCH `CH341SER.EXE` |
| Upload cannot connect | Board not in download mode | Hold BOOT, tap RESET, release BOOT |

## Case 1: camera error 0x106 (2026-12-26)

1. First pin map tried: XCLK 15, SDA 4, SCL 5 (the common "ESP32S3_EYE" map).
2. Driver log: `Camera probe failed with error 0x106(ESP_ERR_NOT_SUPPORTED)`. Driver messages only showed after `Serial.setDebugOutput(true)` and starting the camera after the PC was listening.
3. Own bus probe on 4/5, three scans, clock on: nothing answered. Both wires idle LOW.
4. Reseated ribbon: no change.
5. Read the factory demo from the flash backup: it uses XCLK 40, SDA 17, SCL 18.
6. With those pins: `SENSOR OV2640 PID=0x26`. Fixed.

Not explained: the driver reported "detected" on the wrong pins while the probe saw nothing. Probably a false detection. Trust the pin map over that message.

The label on the camera module (`8225N V2.0 171026`) is a maker code, not the sensor name. Read the sensor ID from the chip.

### Reseating the ribbon (safe steps)

Unplug USB first. Lift the small latch gently, check the contacts, slide the ribbon fully and straight in, close the latch.

### Reading pins from a factory firmware

1. Back up first: `python -m esptool --port COM10 read-flash 0 ALL backup.bin`
2. Look for readable messages such as `Camera init` in the file. If present, the camera code is there.
3. Run `tools/find_camera_setup.py`. objdump is under `%LOCALAPPDATA%\Arduino15\packages\esp32\tools\esp-x32\<version>\bin\`.
4. Before the call to camera init, constants are loaded (`movi`) and stored (`s32i`) into the settings block. The store offset, counted from the start of the block, says which setting it is:

| Offset | 0 | 4 | 8 | 12 | 16 | 20 | 24 | 28 | 32 | 36 | 40 | 44 | 48 | 52 | 56 | 60 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Setting | PWDN | RESET | XCLK | SDA | SCL | D7 | D6 | D5 | D4 | D3 | D2 | D1 | D0 | VSYNC | HREF | PCLK |

In my demo the block started at `a1+8` (`a1` is the stack pointer).

## Case 2: stream slow (about 1 picture/s)

How it was narrowed down:

1. Board timed both halves: camera wait 0 ms, Wi-Fi send over 1000 ms. So not the camera speed.
2. Ping: router 2 ms, board 175 ms average. So the board's radio link.
3. Changed only the camera clock: 8 MHz gave 6 ms ping and about 5 pictures/s.

Measure again any time:

```
python tools/record_stream.py <board-ip> out 10 "size=vga&q=10&xclk=12" "size=vga&q=10&xclk=20"
```

A first round of size tests was invalid: an open browser tab held the only viewer slot, so every line still said `vga`. The app now allows three viewers.

Earlier, smaller fix: `setNoDelay(true)` took the stream from 2.4 to about 5 pictures/s. That was measured before the clock finding, so speed varied between runs.

## Case 3: Wi-Fi not joining

- If it cannot join, the app prints the router's reason and the networks it can see, then opens its setup network.
- Names are case-sensitive: `MyHome` and `Myhome` are different networks. I lost time to exactly this.
- The reason `STA_LEAVING` can appear after the sketch itself disconnects to scan. Use the network list.
- On Windows, `netsh wlan` may need Windows Location permission to list networks. Asking the board is easier.

## Case 4: video freezes for 4 seconds (open)

Seen 2026-12-26, VGA at 8 MHz, after the board had been running for a long time:

- Frames arrived every 0.1 s, but 2-3 times in each 20 s run nothing came for 4.0 s. Average fell to 5 pictures/s.
- Ping stayed low (6-10 ms average), so it did not look like the radio link.
- 4 s equals the camera driver's "no picture" timeout. Suspect, **not proven**: the sketch did not log that case then.
- Others report a similar timeout on ESP32-S3 once Wi-Fi is on: [esp32-camera #620](https://github.com/espressif/esp32-camera/issues/620).

After adding logging and re-uploading (which reboots), about 4.5 minutes of VGA at 8 MHz showed **no** freeze. A later 10-minute run (SVGA, 12 MHz) was clean too, longest gap 190 ms. A reboot may only be hiding it.

The app now restarts the camera when this happens and counts it as "camera restarts" on the page. It also prints `Camera gave no picture` or `Slow Wi-Fi send`. If video freezes, the line that appears tells which side stopped:

```powershell
python -m serial.tools.miniterm COM10 115200
```

For comparison, a 20 MHz clock makes lag on demand: `Slow Wi-Fi send` up to 2261 ms for a 10 KB picture, 5 pictures/s. Leave the camera clock at 12 MHz when streaming.

## Case 5: every size stuck at 90-140 KB/s (solved)

`wifi_speed_test/` sends filler bytes, no pictures. KB/s, 3 s per test:

| Camera clock | TCP stock | TCP, window +12 KB | TCP, window +17 KB | UDP |
|---|---|---|---|---|
| off | 417-621 | 1197-1324 | 1178-1377 | 4334-4533 |
| 8 MHz | 384-426 | 579-1181 | 874-887 | 4191-4502 |
| 20 MHz | 52 | 577 | 578 | 3759 |

- UDP does not wait for replies and reaches about 4 MB/s, so the radio is fine.
- TCP may only have a set number of unconfirmed bytes on the way (the "window"). The Arduino core is built with 5744, so the board mostly waited.
- Fix: `growSendWindow()` in `camera_app.ino` adds 17232 bytes. Same view, 8 MHz: svga 6.9 to 10.0 pictures/s, uxga 2.3 to 4.2. Compare with `/stream?win=0`.
- It changes an internal counter of the network library. Measure again after updating the ESP32 core.
- Then the camera clock was the limit: svga 10.0 (8 MHz), 12.5 (10), 15.4 (12), 16.7 (13), about 17.5 (14, more jitter), 7.9 (16), 5.8 (20).

Single sends of 1 to 7 s, often just after boot, belong to Case 8.

## Case 6: thin horizontal lines (open)

- One pixel high, at a different height in each picture. No row had a line in more than half the pictures, so not a fixed sensor fault.
- Share of pictures with a line varied from 0 to 57% between runs, also at the same settings. View and light changed between runs, so no setting is proven to help.
- Phone charger instead of PC USB (2026-12-26): lines still there, 36% of 283 pictures against 16% of 824 on the PC. The view differed and the camera moved, so this does not show the charger is worse, only that it is no cure.
- Darker views had more lines. PC power: 31% of pictures at brightness 70-100, 6% at 100-130. Charger: 75% below 70, 29% at 100-130. Views differed here too.
- Next test: camera fixed, same view and power, pictures taken with Wi-Fi off and then on. That shows whether the board's own radio causes the lines.

## Case 7: picture stays dark after changing contrast (solved)

Average brightness went from 75 to about 15 after setting contrast to 2 and back to 0, and stayed there. All settings were accepted without an error, so only measuring the picture showed it.

Cause: in the OV2640, brightness, contrast, colour strength and effect share registers, and the driver functions `set_brightness`, `set_contrast`, `set_saturation` and `set_special_effect` overwrite each other there. The app writes all four together in `applyLook()`. Check it with `tools/test_picture.py`.

## Case 8: bad Wi-Fi spells (open)

- Video drops below one picture per second, sends take 1 to 7 s, and pings to the board get lost. The router is fine. It can end by itself, once about 50 s after a restart.
- Measured with UDP packets during one spell: 12 MHz mostly lost over 40%, 8 MHz lost none. But with the camera never started it also lost 37-100%, so the clock is not the only cause.
- In a later spell 8 MHz did not help enough: video stayed at 3 pictures per second or less until it passed, within a minute or two. It came right after a restart, like most of the spells I saw.
- Outside a spell, every clock from 6 to 20 MHz lost 2% or less.
- Lower transmit power and a 20 MHz wide channel gave no clear improvement.
- The app drops to 8 MHz when sending stalls, and tries the faster clock again after 2 minutes, then 4, up to 30. `clock` and `clock_drops` in `/status` show it.
- A viewer that stops reading (a laptop that went to sleep) looks the same to the board. It is dropped after 4 seconds.

## Case 9: page hangs for 5 seconds or more, ping is fine (solved)

The web server in the Arduino core answers one connection at a time and waits 5 seconds for one that sends nothing. Browsers open spare connections like that, and the waits add up: three of them made `/status` take 14.8 s. `CameraServer` in the app moves on after half a second if somebody else is waiting (1.3 s in the same test). Sketches that use `WebServer` directly have this problem too.

## Diagnostic tools

| Tool | Use |
|---|---|
| `usb_photo_capture/` | Proves camera and pins work, no Wi-Fi needed |
| `camera_bus_probe/` | Asks the camera bus directly, without the driver |
| `tools/test_app.py` | Tests the whole app on a real board |
| `tools/test_picture.py` | Checks that each setting changes the picture and goes back |
| `tools/record_stream.py` | Saves every picture, reports speed, gaps, damaged files |
| `tools/count_lines.py` | Counts moving horizontal lines in a recording |
| `wifi_speed_test/` | Network speed without pictures, camera on or off |
| `tools/find_camera_setup.py` | Recover pins from factory firmware |

Still open: 4-second freeze (Case 4), thin horizontal lines (Case 6), cause of the bad Wi-Fi spells (Case 8), microSD.
