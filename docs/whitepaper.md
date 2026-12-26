# Why my ESP32-S3 camera stream was slow

Harshit Chaurasia, December 2026

## Summary

A stock-style MJPEG stream on an ESP32-S3 CAM board ran at 1 to 5 pictures per second, even with a strong Wi-Fi signal. Two causes explained most of it. The camera's 20 MHz clock badly disturbed TCP traffic on this board, and the Arduino core allows only 5744 unconfirmed bytes per TCP connection. With a 12 MHz clock and a window of about 23 KB, the same hardware streams 800x600 at 10 to 15 pictures per second and 1600x1200 at about 5.

Two problems remain open: thin horizontal lines in some pictures, and a 4-second freeze whose cause I never caught.

## Setup

| Part | Used |
|---|---|
| Board | Edgehax ESP32-S3 CAM, N16R8, chip revision v0.2 |
| Camera | OV2640 |
| Software | Arduino `esp32` core 3.3.12 |
| Receiver | Windows 11 laptop, also on Wi-Fi |
| Signal | about -50 dBm at the board |

The stream is plain MJPEG over HTTP. The sensor compresses each picture to JPEG and the board pushes them down one connection. The laptop script saves each picture with its arrival time, so freezes and damaged files show up as well as averages. The board logs how long it waited for the camera and how long each send took.

## Finding 1: the 20 MHz camera clock hurts Wi-Fi

The first stream ran at about one picture per second. The board's log put the time in the Wi-Fi send, and pinging the board took 175 ms on average, against 2 ms for the router. Changing only the camera clock gave this at VGA:

| Camera clock | Ping | Pictures/s |
|---|---|---|
| 20 MHz | 78 ms | 1.4 |
| 16 MHz | 145 ms | 1.4 |
| 12 MHz | 93 ms | 2.6 |
| 10 MHz | 192 ms | 2.1 |
| 8 MHz | 6 ms | 5.8 |
| 6 MHz | 7 ms | 4.5 |
| 5 MHz | 5 ms | 4.4 |

My best guess is electrical noise from the clock line reaching the antenna. I have no radio measurements to prove that. The effect itself was easy to repeat: going back to 20 MHz later brought sends of up to 2.3 seconds for a 10 KB picture.

## Finding 2: the TCP window is too small

At 8 MHz, every size from VGA to UXGA topped out between 93 and 142 KB/s. That looks like a hard limit somewhere, so I wrote a sketch that sends filler bytes with no pictures involved (`wifi_speed_test/`). Results in KB/s, 3 seconds per test:

| Camera clock | TCP, stock window | TCP, +12 KB | TCP, +17 KB | UDP |
|---|---|---|---|---|
| off | 417-621 | 1197-1324 | 1178-1377 | 4334-4533 |
| 8 MHz | 384-426 | 579-1181 | 874-887 | 4191-4502 |
| 20 MHz | 52 | 577 | 578 | 3759 |

UDP doesn't wait for confirmation, and it reached about 4 MB/s. So the radio could carry far more than the stream was using. TCP does wait, and the core is built with `CONFIG_LWIP_TCP_SND_BUF_DEFAULT=5744`, which is four packets. The board spent most of its time waiting for the laptop to reply.

The value is fixed when the core is built. Since the Arduino core comes precompiled, the sketch raises the counter of the open connection instead:

```cpp
LOCK_TCPIP_CORE();
for (tcp_pcb *p = tcp_active_pcbs; p; p = p->next)
  if (/* this is the viewer's connection */) p->snd_buf += 17232;
UNLOCK_TCPIP_CORE();
```

This reaches into the network library's internals. It works on core 3.3.12 but could break with an update. A custom build of the core with a larger setting would be cleaner.

On the real stream, at 8 MHz and quality 10:

| Size | Stock window | Larger window |
|---|---|---|
| SVGA | 6.9 pictures/s, longest gap 255 ms | 10.0 pictures/s, longest gap 117 ms |
| UXGA | 2.3 pictures/s, 64 KB each | 4.2 pictures/s, 90 KB each |

## Finding 3: then the camera is the limit

With the larger window, SVGA at 8 MHz spent more time waiting for the camera than for Wi-Fi, so a faster clock made sense again:

| Clock | Pictures/s (SVGA) | Longest gap |
|---|---|---|
| 8 MHz | 10.0, 10.0 | 117, 165 ms |
| 10 MHz | 12.2, 12.5 | 162, 95 ms |
| **12 MHz** | **15.4, 15.4** | **86, 80 ms** |
| 13 MHz | 16.7, 16.7 | 87, 98 ms |
| 14 MHz | 18.0, 17.3 | 98, 126 ms |
| 16 MHz | 7.9 (one run) | 421 ms |
| 20 MHz | 5.8 (one run) | 511 ms |

I settled on 12 MHz. 13 and 14 are a little faster, but they sit closer to where it falls apart. In a busier view, where pictures are about twice as big, SVGA drops to about 10 pictures per second.

## Still open

**Thin horizontal lines.** Some pictures have lines one pixel high, at a different height each time. No row had one in more than half the pictures, so a fixed sensor fault is unlikely. Running from a phone charger didn't remove them: 36% of 283 pictures had a line, against 16% of 824 on laptop USB. The camera moved between those recordings, so that is not proof the charger is worse. Darker views tended to have more. Electrical noise is the likely suspect, not a proven one.

**4-second freeze.** In one session the video stopped for 4 seconds, two or three times in every 20. The camera driver gives up on a picture after about 4 seconds, and others have reported [a similar timeout on the ESP32-S3 with Wi-Fi on](https://github.com/espressif/esp32-camera/issues/620). It went away after a restart, before I had logging in place, so I can't say what caused it.

The final version then ran for 10 minutes on a phone charger without a freeze: SVGA, quality 12, 12 MHz, 15.3 pictures per second, longest gap 190 ms. That is encouraging, but the original freeze showed up after the board had been on for much longer.

## How far to trust this

- One board, one router, one laptop, one room.
- Most runs were 4 to 15 seconds. The longest was 10 minutes.
- The view was not fixed, and picture size depends on the view. The stock and larger window tests were run back to back, but the UXGA pictures still differed in size.
- The first clock table was made with the small window and the second with the larger one, so don't compare their numbers directly.
- I measured pictures per second, not the delay between real life and the screen.

Everything needed to repeat the tests is in this repo. If you have the same board, I'd like to know whether you see the same thing.

## References

- [esp32-camera #620](https://github.com/espressif/esp32-camera/issues/620): capture timeouts on ESP32-S3 with Wi-Fi on
- [arduino-esp32 #11846](https://github.com/espressif/arduino-esp32/issues/11846): slow camera streaming reported on core 3.3.x, no confirmed cause
