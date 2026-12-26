# Getting started

This installs the ready-made camera app. No programming needed, about ten minutes.

You need the board with its camera attached, a USB-C cable that carries data (some only charge), a computer, a phone, and a 2.4 GHz Wi-Fi network.

## The quick way

1. Open the [demo page](https://harshitrajchaurasia.github.io/esp32-s3-cam-streaming/) in Chrome or Edge on a computer.
2. Connect the socket marked **USB** and press **Install on my board**. This replaces everything on the board. For a backup first, do steps 1 to 4 below.
3. Continue with [step 6](#6-connect-it-to-your-wi-fi).

No Chrome or Edge? The [desktop program](desktop.md) does the same with number 1 in its menu.

If you prefer commands, follow all the steps.

## 1. Plug it in

The board has two USB-C sockets. Use the one marked **USB**. It needs no driver on Windows 10 or 11.

The other one, marked **UART**, goes through a CH340 chip and may need the [driver from its maker, WCH](https://www.wch-ic.com/downloads/CH341SER_EXE.html).

## 2. Install the flashing tool

Install [Python](https://www.python.org/downloads/) (tick "Add to PATH" on Windows), then run this in a terminal:

```
python -m pip install esptool
```

## 3. Find the port

Windows, in PowerShell:

```powershell
Get-CimInstance Win32_PnPEntity | Where-Object { $_.DeviceID -match 'VID_(1A86|303A)' } | Select-Object Name
```

The name ends in something like `COM10`. On Linux the port is usually `/dev/ttyACM0`, on a Mac `/dev/cu.usbmodem...`.

## 4. Back up what's on the board (optional)

It takes a few minutes and lets you go back to the factory demo.

```
python -m esptool --port COM10 read-flash 0 ALL backup.bin
```

Keep that file to yourself. A flash backup can contain saved Wi-Fi passwords.

## 5. Install the app

Download `esp32-s3-cam-v...-full.bin` from the [Releases page](../../../releases), then:

```
python -m esptool --port COM10 write-flash 0 esp32-s3-cam-v1.1.0-full.bin
```

This replaces everything on the board, including saved settings.

If it can't connect: hold **BOOT**, tap **RESET**, let go of BOOT, and run the command again.

## 6. Connect it to your Wi-Fi

1. Wait about 15 seconds. On your phone, join the Wi-Fi network **ESP32-CAM-Setup**.
2. The setup page should open by itself. If not, open `http://192.168.4.1/`. Your phone may warn that this network has no internet. Stay connected anyway.
3. Choose your network, enter its password and press **Save and connect**.
4. Go back to your own Wi-Fi.

![Setup page](images/setup-page.png)

The setup network has no password, so someone close by could listen in for that minute. Do it at home, not in a café.

## 7. Open the camera

Go to `http://esp32cam.local/`. If your device doesn't know `.local` names, which is common on Android, use the number address instead. Your router lists it, and the board prints it in the Serial Monitor every 10 seconds.

From here on the board only needs power, so a phone charger is fine.

## 8. Set a password

Anyone on your Wi-Fi can watch until you do. Open **Camera and Wi-Fi** on the page, enter a password and save. The user name is always `admin`.

The password keeps out other people in your house, not a determined attacker: the page uses plain HTTP, without encryption. Don't make the camera reachable from the internet. If you need it away from home, use a VPN.

## Later

- **New version:** download the `-update.bin` file, then use **Update from file** on the camera page. Your settings stay. A password has to be set for this.
- **New Wi-Fi or lost password:** hold the **BOOT** button for 5 seconds while the camera is running. It forgets Wi-Fi, name and password and opens the setup network again.
- **Router was off:** if the camera can't join, it opens the setup network, then tries your Wi-Fi again after about three minutes.
- **Back to the factory demo:** `python -m esptool --port COM10 write-flash 0 backup.bin`
