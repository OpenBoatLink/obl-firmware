# Flashing a board

Up to Phase 8 of the plan the boards keep the start-up software they are sold
with, and everything goes over USB. No debug probe and no key is needed.

**No device is given out in this state.** It runs any image that someone loads
over USB, and it cannot be updated over the air. Our own bootloader (Phase 8.1)
changes both.

## Wio Tracker L1

Build:

```sh
west build -p always --sysbuild -b wio_tracker_l1/nrf52840/obl obl-firmware/app
```

By hand: press the reset button twice quickly. The board appears as a USB drive.
Copy `build/app/zephyr/zephyr.uf2` onto it. The board restarts by itself.

By command, without a touch of the board: open its USB serial port once at
1200 baud and close it again. A running image of this repository then restarts
into the bootloader, which shows up as another serial port. Load the image there:

```sh
adafruit-nrfutil dfu genpkg --dev-type 0x0052 --sd-req 0x0123 --application build/app/zephyr/zephyr.hex image.zip
adafruit-nrfutil dfu serial -pkg image.zip -p <bootloader port> -b 115200 --singlebank
```

Another program that was built for the factory bootloader goes back the same way.
The bootloader and the radio software of the factory (below 0x27000 and from
0xF4000) are never written.

## What a healthy start looks like

The USB serial port repeats every 5 seconds:

```
oblfw 0.1.0 obl-core 0.7.0 spec 0.7.1
board: Wio Tracker L1
abilities: ...
roles: ...
reset: ...
start check: passed
```

The LED blinks once a second. `failed at` names the part that did not answer.
If nothing starts, press reset twice and load another image.
