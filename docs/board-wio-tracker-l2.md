# Wio Tracker L2 and L2 Pro

The board definition in `boards/seeed/wio_tracker_l2` was written from the
maker's documents. It builds, but **no image has run on this board yet**. This
page names the source of every pin and lists what is still to find on the board.

**Boat tracker only.** No document shows a line from the time pulse of the
positioning receiver to the processor. Unless such a line is found or a wire is
added, this board cannot be a committee device, a station, a mark or a safety
boat: they need the pulse to send at the exact moment. The build refuses these
roles as long as the board file names no pulse pin.

## Sources

| Short name | Document |
|---|---|
| pin list | Seeed Studio wiki, page "Wio Tracker L2 Introduction", section "Pin List", state of 26 October 2026 |
| diagram | the block diagram "Schematic Diagram" on the same page; a full schematic is not published there |
| module | "Wio-S3 Module Datasheet", table 2 "SX1262 Pin Mapping", version 1.3 in its history |

All three were read on 25 December 2026.

## Pins with a source

`EXP_P..` is a line of the port expander on the I2C bus, not of the processor.

| Part | Pins | Source | In the board file |
|---|---|---|---|
| Radio SX1262 | select 21, clock 4, MISO 5, MOSI 6, reset 7, busy 8, DIO1 9 | pin list, diagram, module | yes |
| Radio, inside the module | DIO2 switches the antenna; DIO3 supplies oscillator and switch, 3.0 V recommended | module | yes |
| I2C bus | data 47, clock 48 | pin list, diagram | yes, without parts |
| Button (User/Boot) | 0 | diagram | yes |
| LED ("MESH LED") | 43, also the output of the chip's start messages | pin list, diagram | yes |
| USB | 19, 20 | pin list, diagram | yes |
| Receiver L76K, serial lines | "GNSS_RX" 18, "GNSS_TX" 17 | pin list, diagram | yes, switched off |
| Receiver, supply and reset | EXP_P15, EXP_P11 | pin list, diagram | no |
| Screen 320 x 240 | clock 42, data 41 40 39 38, select 46, supply EXP_P05, reset EXP_P06 | pin list, diagram | no |
| E-ink screen instead | clock 42, data 41, select 40, data/command 39, busy 38 | pin list, diagram | no |
| Memory card | clock 2, command 3, data 1, card present EXP_P02 | pin list, diagram | no |
| Sound | master clock 10, bit clock 11, word clock 12, data 16 and 15 | pin list, diagram | no |
| Grove connector | 14, 13, supply EXP_P07 | pin list, diagram | no |
| Second LED, wake-up button | EXP_P12, EXP_P00 | pin list, diagram | no |

The module has 16 MB flash and 8 MB extra RAM. The extra RAM occupies GPIO 33
to 37.

## Still to find on the board

Before the first write, read the whole flash into a file
([flashing.md](flashing.md)).

| To find | How | What it decides |
|---|---|---|
| to find: time pulse | With a position fix, an oscilloscope on the pulse pad of the L76K (pad 4). Then, with the power off, continuity from that pad to the processor's pins and test pads | A line to a processor pin makes the other roles possible. A line to the expander is too inexact to use |
| to find: way for a pulse wire | Only if no line exists: look for resistors or level parts between GPIO 14 or 13 and the Grove connector, and measure the level of the pulse; at most 3.3 V may reach the pin | A wire from the pulse pad to GPIO 14 or 13 |
| to find: port expander, type and address | Print on the chip; I2C scan on 47 and 48 | Receiver, screen and second LED cannot be switched without it |
| to find: does the receiver run without the expander | After power-up, listen on 17 and 18 as inputs | If silent, the expander driver comes before any position |
| to find: direction of the serial lines | In the same test: the pin that carries text at 9600 baud is the receiver's output. The board file expects it on 18 | `uart1` is switched on after this, not before |
| to find: start time of the radio's oscillator | Read the radio's error flags after a start with 5 ms, then shorter | The value `tcxo-power-startup-delay-ms` |
| to find: screen controller and bus | Print on the flat cable of the screen; read its identity | Which driver is needed; Zephyr v4.5.1 may have none |
| to find: touch chip and address | I2C scan | Whether touch is used |
| to find: battery converter, type and address | Print on the chip; I2C scan; compare with a voltmeter | Battery level |
| to find: level that lights the LED | Look at the LED while the image runs and prints its state | `GPIO_ACTIVE_HIGH` or `GPIO_ACTIVE_LOW` of `led0` |
| to find: power amplifier | Print next to the antenna socket; the diagram shows a filter only | The power limit of the radio |
