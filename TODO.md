# To do

## Open problems

- [ ] **Thin horizontal lines.** Take pictures with Wi-Fi off, then on, with the camera fixed and the same light. If they disappear with Wi-Fi off, the board's own radio is the cause, and lower transmit power is worth a try.
- [ ] **4-second freeze.** A 15-minute run was clean, so leave it on for several hours. Catch it with the logging now in the app, or watch for "camera restarts" above 0 on the page. `Camera gave no picture` points at the camera, `Slow Wi-Fi send` at the network.
- [ ] **Bad Wi-Fi spells.** The board loses most packets for a while, then recovers (Case 8 in TROUBLESHOOTING.md). Find out what starts them: try another router, another channel and another power supply, and log which one is in use.

## Not tested yet

- [ ] A full install with the button on the demo page, in Chrome or Edge.
- [ ] Installing on a real board with the Linux and Mac programs.
- [ ] VLC, OBS and Home Assistant with the video address.
- [ ] Holding BOOT for 5 seconds to erase Wi-Fi, name and password.

## Better numbers

- [ ] Repeat the main speed tests with a fixed view and longer runs. Most were 4 to 15 seconds, the longest 15 minutes.
- [ ] Measure the delay between real life and the screen. So far only pictures per second are measured.
- [ ] Test further from the router.
- [ ] Try a second board. Everything here comes from one.

## Improvements

- [ ] Build the core with a larger `CONFIG_LWIP_TCP_SND_BUF_DEFAULT` instead of changing the counter at run time.
- [ ] Find out how the microSD slot is wired, with a card in it. See the guess in docs/hardware.md.
- [ ] Give each viewer its own task. A viewer that stops reading now pauses the others for up to 4 seconds.
- [ ] Report the contrast and brightness bug to the esp32-camera project.
- [ ] Run `camera_bus_probe` with the right pins. It has only been run with the wrong ones.
