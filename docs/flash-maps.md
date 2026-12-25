# Flash maps

Where everything lies in the flash of each board, and the RAM that keeps its
content over a reset. `tools/flash/check_map.py` compares the tables below with
the devicetree of a build, and CI runs it for every board. So a table and the
files in `dts/oblfw/` change together or not at all.

**A map cannot be changed over the air.** An update replaces the application
only. Moving a partition needs a cable and erases what the partition held, on
every device.

"nRF52840 final" is used so far only by the build that checks whether our
bootloader fits. Up to Phase 8.1 the boards run with their factory start-up
software. The addresses of the external flash, and all addresses of the 16 MB
boards, are final already.

## Rules

- A factory reset clears `storage_partition` only. It never touches
  `factory_partition`, `record_partition` or `record_state_partition`.
- The largest application is slot 0 less the reserve named with the map.
  MCUboot keeps the state of an image swap there. The reserve of the ESP32-S3
  is an estimate until MCUboot is built for it.
- The kept RAM holds its content over a reset, not over a power loss. Factory
  start-up software may overwrite it, so nothing relies on it before our own
  bootloader is on the board.

## Room for the track record

The planning figure is 26 bytes for one position. It was measured by `obl-core`
on recorded tracks at about one position per second. No figure exists yet for
5 positions per second.

Every position that a boat sends as her own is recorded, whatever the rate of
the race. No position is stored twice: one that is due by the rate and is also
sent is one entry, and the points of a LoRa track that repeat earlier ones are
not stored again.

Hours until the record is full, on the open course, with an HB position every 4
seconds and a LoRa track once a minute. The lower figure is for sending times
that never meet the grid of the rate:

| Board | Record | Positions | 1 every 5 seconds | 1 every 10 seconds |
|---|---|---|---|---|
| Wio Tracker L1 | 1384 KiB | about 54 000 | 32 to 38 | 36 to 50 |
| Boards with 16 MB | 5760 KiB | about 226 000 | 135 to 158 | 151 to 210 |

- The figures are calculated, not measured. They leave out the extra positions
  around the start and near marks, and HB reports sent between the regular ones
  because the boat turned or changed speed.
- Out of range of a committee boat or station a boat sends half as many HB
  positions, and the record lasts longer.
- `obl_node_race_record_interval` counts a position with two uses twice, so its
  warning comes early: 118 hours for the boards with 16 MB at 1 every 5 seconds.
- Five days without a break need 120 hours. The boards with 16 MB hold them at
  1 every 5 seconds. The Wio Tracker L1 does not at any rate: a phone or a
  station has to collect the record on the way.
- The race committee sets two rates: one for the open course, and one for the
  start, the marks and the time when the device does not know the course.

The boards with 16 MB have `outbox_partition` for what a committee node still
has to pass on. The Wio Tracker L1 has none. Its committee role uses
`record_partition`, which is erased when the role changes.

## Maps

The tables are read by the check. "Flash" is the label of the chip in the
devicetree: `flash0` is the flash of the processor, `p25q16h` the external
flash. `RAM` rows give full addresses.

### nRF52840 with the factory bootloader

<!-- map boards="wio_tracker_l1/nrf52840/obl wio_tracker_l1/nrf52840/obl_eink" mcuboot="no" reserve="4096" -->

| Name | Flash | Offset | Size | Use |
|---|---|---|---|---|
| `reserved_partition_0` | flash0 | 0x000000 | 0x027000 | radio code of the factory, never written |
| `slot0_partition` | flash0 | 0x027000 | 0x0A1000 | the application |
| `factory_partition` | flash0 | 0x0EA000 | 0x002000 | identity |
| `storage_partition` | flash0 | 0x0EC000 | 0x008000 | settings |
| `boot_partition` | flash0 | 0x0F4000 | 0x00C000 | factory bootloader, never written |
| `slot1_partition` | p25q16h | 0x000000 | 0x0A2000 | second image, unused until Phase 8.1 |
| `record_state_partition` | p25q16h | 0x0A2000 | 0x004000 | which records were confirmed |
| `record_partition` | p25q16h | 0x0A6000 | 0x15A000 | the track record |
| `retained_boot_mode` | RAM | 0x2003F000 | 0x000010 | request to the bootloader |
| `retained_log` | RAM | 0x2003F010 | 0x000FF0 | last log lines and reset reason |

### nRF52840 final

<!-- map boards="wio_tracker_l1/nrf52840/obl wio_tracker_l1/nrf52840/obl_eink" mcuboot="yes" reserve="4096" -->

| Name | Flash | Offset | Size | Use |
|---|---|---|---|---|
| `boot_partition` | flash0 | 0x000000 | 0x020000 | MCUboot |
| `slot0_partition` | flash0 | 0x020000 | 0x0A1000 | the application |
| `storage_partition` | flash0 | 0x0F0000 | 0x008000 | settings |
| `factory_partition` | flash0 | 0x0F8000 | 0x002000 | identity |
| `slot1_partition` | p25q16h | 0x000000 | 0x0A2000 | second image, one sector larger for the swap |
| `record_state_partition` | p25q16h | 0x0A2000 | 0x004000 | which records were confirmed |
| `record_partition` | p25q16h | 0x0A6000 | 0x15A000 | the track record |
| `retained_boot_mode` | RAM | 0x2003F000 | 0x000010 | request to the bootloader |
| `retained_log` | RAM | 0x2003F010 | 0x000FF0 | last log lines and reset reason |

### ESP32-S3 with 16 MB, final

The T-Beam 1W and the Wio Tracker L2 share this map. Up to Phase 8.1 the chip
starts the application directly. The image lies from
0x000000 and may fill `boot_partition` and `slot0_partition` together. The size
limit is that of slot 0 all the same.

<!-- map boards="t_beam_1w/esp32s3/procpu wio_tracker_l2/esp32s3/procpu" mcuboot="any" reserve="16384" -->

| Name | Flash | Offset | Size | Use |
|---|---|---|---|---|
| `boot_partition` | flash0 | 0x000000 | 0x020000 | MCUboot |
| `slot0_partition` | flash0 | 0x020000 | 0x300000 | the application |
| `slot1_partition` | flash0 | 0x320000 | 0x301000 | second image, one sector larger for the swap |
| `factory_partition` | flash0 | 0x630000 | 0x010000 | identity |
| `storage_partition` | flash0 | 0x640000 | 0x010000 | settings |
| `record_state_partition` | flash0 | 0x650000 | 0x010000 | which records were confirmed |
| `record_partition` | flash0 | 0x660000 | 0x5A0000 | the track record |
| `outbox_partition` | flash0 | 0xC00000 | 0x400000 | what a committee node still has to pass on |
| `retained_boot_mode` | RAM | 0x50001000 | 0x000010 | request to the bootloader |
| `retained_log` | RAM | 0x50001010 | 0x000FF0 | last log lines and reset reason |

### RAK4631

Zephyr's own map. The board is built in CI only and has no place for a record.

<!-- map boards="rak4631/nrf52840" mcuboot="any" reserve="4096" -->

| Name | Flash | Offset | Size | Use |
|---|---|---|---|---|
| `boot_partition` | flash0 | 0x000000 | 0x010000 | MCUboot |
| `slot0_partition` | flash0 | 0x010000 | 0x060000 | the application |
| `slot1_partition` | flash0 | 0x070000 | 0x060000 | second image |
| `storage_partition` | flash0 | 0x0D0000 | 0x030000 | settings |
| `retained_boot_mode` | RAM | 0x2003F000 | 0x000010 | request to the bootloader |
| `retained_log` | RAM | 0x2003F010 | 0x000FF0 | last log lines and reset reason |
