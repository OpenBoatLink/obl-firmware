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

## Tracks for the PC simulation

The simulated receiver replays a track: a CSV file with the columns
`t_s,lat,lon,sog_mps,cog_deg` and one row a second. A test puts the text into the
program; a program built with `CONFIG_OBLFW_GNSS_SIM_TRACK_FILE=y` takes a file with
`--gnss-track=<file>`. `tools/sim/gnss_track.py` writes the synthetic track of the
tests and converts GPX files. Recorded tracks are never committed.
