# Time of the device

How a device knows the UTC second and the microsecond in it. This page holds the
rules of `subsys/gnss_feed` and the numbers in them.

## The path

1. The time pulse of the receiver marks the start of a second. The clock driver
   (`hwtime.h`) notes the time of the edge in microseconds of the device.
2. The message of the receiver comes later and says which second it was.
3. `gnss_feed` names the second of each pulse and posts it to the bus
   (`bus.h`), with the positions and the state of the pulse.
4. `obl-core` (`obl/timebase.h`) makes UTC out of it.

The firmware only names the second and refuses what cannot be right. It does not
correct the clock.

## What obl-core does itself

- It checks the second of each pulse against the second of the messages and
  refuses a pulse that is more than half a second off.
- It measures the rate of the crystal between pulses.
- It says how uncertain the time is, and goes on without pulses for a while.
- It decides whether the device may send: the uncertainty has to be 5 µs or less.
  3 seconds after the last pulse HB sending is off.

## Naming the second

| Rule | Number |
| --- | --- |
| A message of a whole second belongs to the pulse before it when it arrives this long after it | up to 0.9 s |
| Pulses in a row that must agree with their messages before a pulse is reported | 2 |
| After that the next pulse is the second before it plus the seconds between them | |
| Error allowed between two pulses (`OBLFW_PPS_TOLERANCE_US`) | 100 µs, and 20 µs for each further second |
| Missing time over which the count goes on | up to 10 s, then two pairs again |
| Message that names another second than the pulse | the pairing ends, two pairs again |
| Edges at a wrong time in a row that end the pairing | 2 |
| Edges ignored after an edge, because a pulse can have false edges at its end | 150 ms |
| Earliest date accepted | 1 December 2026 |

A message that is always more than one second late would name every pulse one
second wrong, and nobody could see it. The delay is therefore measured on every
receiver. `obl-core` expects a message within half a second of its second; for a
slower one the engine sets `gnss_delay_us`.

## Trust in UTC

A receiver starts with GPS time and learns the difference to UTC from the
satellites, which repeat it every 12.5 minutes. Before that its second can be
wrong, so no pulse is reported and no second is passed on.

- The receiver says that it knows the difference: trusted at once. It says that it
  does not: never trusted.
- It cannot say: trusted after 750 s with a fix without a break
  (`OBLFW_GNSS_UTC_WAIT_S`). A lost fix, or 3 s without a message, starts the wait
  again.
- Once reached, the trust stays over a gap, for example while the receiver sleeps.
  The first second after the gap has to be the one that the clock of the device
  expects. If it is not, or the gap was longer than 6 hours
  (`OBLFW_GNSS_TRUST_HOLD_S`), the wait starts again.

## Loss of the pulse

| Time without a pulse | State |
| --- | --- |
| 1.1 s | `PPS_LATE` |
| 2.1 s | `PPS_LOST`, counted |

The states come also while no second is known yet, and when the pulse never came
at all. Without a fix, and 3 s after the last message, no pulse is reported even if
the pulse goes on: a receiver under a covered antenna keeps it running on its own
clock.

## Clocks

| Driver | For | Exact to |
| --- | --- | --- |
| `obl,hwtime-sim` | the PC simulation, with a rate error that a test sets | one kernel tick |
| `obl,hwtime-soft` | a board without a time pulse | about a millisecond, never a source of time |
| `obl,hwtime-nrf` | nRF52840 | steps of 62.5 ns; every pulse of 1000 within 1 µs of its prediction, under load |
| `obl,hwtime-esp32s3` | ESP32-S3 | steps of 12.5 ns, actions 25 ns; every pulse of 1000 within 1 µs of its prediction, under load |

The node of chosen `obl,hwtime` names the pins: `pps-gpios` for the time pulse
and `radio-gpios` for the interrupt of the radio. A board without `pps-gpios` has
no time pulse, and the build then refuses every role except the boat. Give
`pps-gpios` a pull-down: a pulse that comes through a diode is not drawn low by the
receiver, and the slow fall gives false edges. An input without its wire picks up
noise.

### nRF52840

- timer3 counts 16 MHz from the crystal, which the driver keeps running. timer0
  and timer1 belong to the Bluetooth controller.
- An edge goes from the pin to the timer through hardware only (GPIOTE, PPI).
- A pin or a task of the hardware is set through hardware only. A register action
  can only start a task, so its value has to be 1.
- A compare interrupts only while it is in use. Its register goes on matching once
  in 268 s, each time the counter passes the value again.
- A function runs from the interrupt, `OBLFW_HWTIME_SPIN_US` early, and waits for
  the exact time. Its interrupt has the usual priority, so another interrupt can
  delay it. For the send instant use a pin or a task.
- While a compare is armed with a pin action, the hardware owns that pin. Before
  and after, the pin follows `gpio_pin_set` as usual.

### ESP32-S3

- The capture timer of MCPWM unit 0 counts 80 MHz and stores the time of an edge in
  hardware. It has no alarm.
- Two general purpose timers (group 1) carry out the actions, from an interrupt
  that comes `OBLFW_HWTIME_SPIN_US` early and waits. The send instant interrupts at
  level 3, the second action at level 2. Both handlers lie in RAM. A function given
  as an action has to lie in RAM too, else it is refused.
- A kernel lock (`irq_lock`) blocks both levels. A lock longer than the early time
  makes an action late. How often that happens is to measure.
- The offset between the clock and each timer is measured at the start and once a
  second. A change of more than 25 ns is counted; it must never happen.
- Power management has to stay off, because it changes the clock that is counted.

## The L76K receiver

The driver (`obl,gnss-l76k`) sets up the receiver at every start, because the
receiver forgets everything without its supply and answers no command:

1. It looks for messages at the speed that it knows, then at the other one (9600
   and 115200 baud), and raises the speed to 115200.
2. It asks for GGA and RMC messages only, for the satellite systems and the rate.
3. It counts messages for 2 s. When the rate is not the one wanted, it starts over,
   three times, then it warns and goes on trying every few seconds. Positions are
   passed on in the meantime.
4. After 5 s without a message it starts from the beginning.

| Setting | What the maker's document says |
| --- | --- |
| Rate (`PCAS02`) | 1, 2 or 5 positions a second, nothing else |
| Systems (`PCAS04`) | bit 0 GPS, bit 1 BeiDou, bit 2 GLONASS; GPS and BeiDou unless set otherwise, as the maker does |
| Messages (`PCAS03`), speed (`PCAS01`), restart (`PCAS10`) | as used here |
| Sleep | no command; only the wake-up pin. Without the pin: -ENOTSUP |
| Length and mode of the time pulse | no command: -ENOTSUP |
| Whether the receiver knows the difference between GPS time and UTC | no message: -ENOTSUP, so the wait of 750 s holds |

The effect of the systems cannot be seen in GGA and RMC messages; the bench
program can switch on the messages that show it.

Seen on the boards: a change of the systems can cost the fix for minutes when the
signal is weak, so set them at the start only. A change of the rate keeps the fix.
Without a fix the receiver gives no pulse. Flash writing without a pause on the
ESP32-S3 loses messages, not pulses.

## Bench program

`tests/hil/time` runs on a board and takes commands on the USB console: pulses on
an output, times of edges, a search for the pulse pin, the time path, the error of
the time without pulses, the receiver, and load beside it (Bluetooth, flash, log).
Its overlays name the test pins. `load flash on` erases the record and the settings
of the board. When the application ran before it, the board restarts once within
30 s: the watchdog of the application goes on and this program does not feed it.

## Tracks for the PC simulation

The simulated receiver replays a track: a CSV file with the columns
`t_s,lat,lon,sog_mps,cog_deg` and one row a second. A test puts the text into the
program; a program built with `CONFIG_OBLFW_GNSS_SIM_TRACK_FILE=y` takes a file with
`--gnss-track=<file>`. `tools/sim/gnss_track.py` writes the synthetic track of the
tests and converts GPX files. Recorded tracks are never committed.

## Documents

| Document | Version | Where | SHA-256 |
| --- | --- | --- | --- |
| Quectel, L76K&L26K GNSS Protocol Specification (in Chinese) | V1.2, 16 December 2021 | https://forums.quectel.com/uploads/short-url/kmb3zNuV2SldThkOOJoNg9th40S.pdf | `690ec40af6174d05cbff7cbde5f2200bd55b117b789adbb29c59e21079386595` |

The file is not part of this repository.
