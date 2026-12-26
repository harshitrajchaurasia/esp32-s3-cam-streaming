# To do

## Open problems

- [ ] **Thin horizontal lines.** Take pictures with Wi-Fi off, then on, with the camera fixed and the same light. If they disappear with Wi-Fi off, the board's own radio is the cause, and lower transmit power is worth a try.
- [ ] **4-second freeze.** A 10-minute run was clean, so leave it on for several hours. Catch it with the logging now in the sketch. `Camera gave no picture` points at the camera, `Slow Wi-Fi send` at the network.
- [ ] **Slow sends just after boot.** Seen once, up to 2.7 s. Check whether lost packets are the cause.

## Better numbers

- [ ] Repeat the main speed tests with a fixed view and longer runs. Most were 4 to 15 seconds, the longest 10 minutes.
- [ ] Measure the delay between real life and the screen. So far only pictures per second are measured.
- [ ] Test further from the router.
- [ ] Try a second board. Everything here comes from one.

## Improvements

- [ ] Build the core with a larger `CONFIG_LWIP_TCP_SND_BUF_DEFAULT` instead of changing the counter at run time.
- [ ] More than one viewer.
- [ ] A password on the page.
- [ ] Find the microSD pins and test the slot.
- [ ] Run `camera_bus_probe` with the right pins. It has only been run with the wrong ones.
