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

For the model with the e-ink screen the board is `wio_tracker_l1/nrf52840/obl_eink`.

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

## T-Beam 1W with LR2021 (1W2)

**Connect an antenna before any program that transmits runs.** Without one the
power amplifier can be destroyed. Seen from the side of the OLED screen, the
socket on the left is for 2.4 GHz and the one at the top right for LoRa
(868 MHz).

Our image replaces the start-up software and the program of the factory. So
read the whole flash into a file first and keep it, one file for each board:

```sh
esptool --chip esp32s3 --port <port> read-flash 0 0x1000000 t-beam-backup.bin
```

If the read stops with "Corrupt data", read smaller pieces (0x40000 bytes) with
`--baud 921600` and repeat the piece that failed. `esptool verify-flash 0 <file>`
compares the file with a checksum that the chip computes itself.

The file can hold keys and Wi-Fi passwords of the former program. Do not
publish it.

Build and load. The image starts at address 0:

```sh
west build -p always --sysbuild -b t_beam_1w/esp32s3/procpu obl-firmware/app
esptool --chip esp32s3 --port <port> write-flash 0 build/app/zephyr/zephyr.bin
```

The way back is the same command with the file of the first step:

```sh
esptool --chip esp32s3 --port <port> write-flash 0 t-beam-backup.bin
```

If the port does not answer, hold BOOT, press and release RST, then release
BOOT. The chip is then in its download mode, which always works: this project
burns no eFuse and sets no secure boot option.

## Wio Tracker L2 and L2 Pro

**Not tried on a board yet.** What is known about the board and what is still
to find: [board-wio-tracker-l2.md](board-wio-tracker-l2.md).

As for the T-Beam: connect the antenna, read the whole flash into a file first,
then build and load at address 0.

```sh
esptool --chip esp32s3 --port <port> read-flash 0 0x1000000 l2-backup.bin
west build -p always --sysbuild -b wio_tracker_l2/esp32s3/procpu obl-firmware/app
esptool --chip esp32s3 --port <port> write-flash 0 build/app/zephyr/zephyr.bin
```

The User/Boot button is read by the chip itself at power-up: held while the
board is switched on or reset, it opens the download mode, and our image does
not start. So nothing in our image can use "held at power-up" on this board. If
the port does not answer, hold User/Boot, press and release RST, then release
User/Boot.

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

`reset:` names the last reset as the chip reports it. The reset button reads "pin"
on the Wio Tracker L1 and "power-on" on the T-Beam, and a reset of the T-Beam
over USB reads "unknown".

The LED blinks once a second. `failed at` names the part that did not answer.
If nothing starts, press reset twice and load another image.
