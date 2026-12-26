# Contracts between the phases

Written on 25 December 2026, so that the plans of Phases 2 to 10 fit together. `ARCHITECTURE.md` says where things live; this page fixes the names and the calls that more than one phase uses. A plan that has to change a line here changes it in the same commit and says why.

## 1. What obl-core delivers now

`obl-core` Phases 1 to 7.1 are done; Phase 8 (race reports, on-board record) is being built (25 December 2026), Phase 8.1 (heading, display, conformance) follows. The firmware therefore uses the real node from the start. A stub is written only for what is missing when a plan runs.

| Topic | Fact | Consequence |
| --- | --- | --- |
| Entry points | `obl_node_init`, `obl_node_step(node, event, actions, ...)`; one node, caller-owned memory, no heap | `subsys/engine` is the only caller |
| Size on a Cortex-M4 (`-Os`, all layers, 25 December 2026) | about 200 KB code and tables; node 8.7 KB, track work 8.7 KB, 201 fixes 8 KB RAM, plus tables of peers and certificates | fits the 640 KiB image and 256 KB RAM of the smallest board; a committee node for 150 boats needs about 210 KB and so PSRAM |
| Times in events | `local_us` (own monotonic microseconds) and `unix_s` | every bus event carries `local_us` |
| Times in send actions | UTC second, frame, slot and frequency, not a local count | `subsys/engine` turns them into a local count with `obl/plan.h` and `obl/timebase.h`. This replaces the sentence "every action says at that count" in `ARCHITECTURE.md` section 6 |
| Time base | pulses by `OBL_NODE_EV_PPS`, `fix.whole_second`, `rx.rx_unc_us` for a node without pulse | the firmware names the UTC second of each pulse (`unix_s`), from the receiver's last message before it, and reports no pulse while the receiver has no valid UTC (GPS-UTC offset unknown); `obl-core` checks that second against the GNSS message and does rate, uncertainty and the send gates. Events reach the node in the order of `local_us` (`oblfw_bus_get` moves an event that is up to 1 ms late to the time of the one before it); only a received packet may be older. This corrects "it pairs nothing" in `ARCHITECTURE.md` section 4 |
| Event rate | at least 1 event a second; at least 10 while `lora_job.state`, `relay_job.len` or `obl_node_sec_busy` | the engine has a tick timer with two rates |
| Actions | array of at least `OBL_NODE_ACTIONS_MIN` | static in the engine |
| Crew and button | `OBL_NODE_EV_CREW`, `OBL_NODE_EV_BUTTON`; crew events from the device only, never from a link | `ui` posts them. The one exception: the accepted phone may answer an open invitation or package with CONFIRM or REJECT (JOIN-04), never a pairing, a retirement or the choice of a regatta. Leaving a regatta: crew event `OBL_NODE_CREW_LEAVE_REGATTA` on a board with a screen, `OBL_NODE_CMD_LEAVE_REGATTA` from the phone, whose app asks first (`obl-core` D-92) |
| Phone | pairing request, commands, regatta package, certificates as events; the caller authenticates the phone's key | `link_ble` proves possession of the phone key before it posts |
| Storage port | parts IDENTITY and SETTINGS, at most 896 bytes each, written whole | atomic entries of Zephyr settings (on ZMS) in `storage_partition`, shared with the Bluetooth bonds. Nobody erases that partition: a reset deletes by key and keeps `fw/duty` |
| Record | module `app/log` (Phase 8, plan 08-04): signed blocks, power-loss recovery, order of overwriting, hours left, copy by block number, CSV; it needs unit storage (read, write into erased space, erase; 4 KB units), a key store and a small atomic part for confirmed ranges | the firmware writes only the flash port, the rate choice and the calls. No FCB and no own ring for the track |
| Update gate | `obl_node_firmware_update_allowed` | copied into the snapshot |
| Certificates of the regatta | kept by the library in RAM only | `store` keeps them and gives them again after a restart; the package itself comes back with the node's own storage |

## 2. Public headers in `include/oblfw/`

| Header | Owner, phase | Calls and types that others use |
| --- | --- | --- |
| `hwtime.h` | `drivers/hwtime`, 3 | `oblfw_hwtime_now_us(dev)`; `oblfw_hwtime_capture_start(dev, ch, cb, user)` with `cb(dev, ch, at_us, user)`; `oblfw_hwtime_compare_set(dev, ch, at_us, cb, user)`; `oblfw_hwtime_compare_cancel(dev, ch)`; `oblfw_hwtime_compare_action_set(dev, ch, action)`: what happens exactly at the compare (nothing, a pin, a register write or a call with interrupts blocked). Always 64-bit microseconds, never backwards |
| `gnss.h` | `drivers/gnss`, 3 | set rate, constellations, pulse, sleep and wake; `oblfw_gnss_utc_valid`: 1 the receiver knows the GPS-UTC offset, 0 it does not, -ENOTSUP it cannot say; answers without waiting |
| `gnss_feed.h` | `subsys/gnss_feed`, 3 | runs by itself; `oblfw_gnss_feed_stats_get`; `oblfw_gnss_feed_restart` after a cold start of the receiver |
| `hwtime_sim.h`, `gnss_sim.h` | the simulated drivers, 3 | test side only: edges, rate error, faults, track replay |
| `hwtime_esp32s3.h`, `gnss_l76k.h` | those drivers, 3 | bench programs only: offset between clock and timers; raw receiver commands and set-up state |
| `tick64.h` | `lib/tick64`, 3 | `oblfw_tick64_extend(ref, count)` for clock drivers |
| `bus.h` | `subsys/bus`, 3 (types and queue), 5 (snapshot) | `struct oblfw_event` (type, `local_us`, union), `oblfw_bus_post(ev, timeout)`, `oblfw_bus_get` (one taking thread; an event with `local_us` 0 gets the time now less 1 ms; a pulse older than the last event given is dropped and counted, any other older event is raised to it; Phase 4 excepts received packets); `oblfw_snapshot_read(&s)`, written only by the engine. Phase 6 adds the types for a regatta package and for certificates; Phase 8 posts them; also `OBLFW_EV_POWER_OFF` and `OBLFW_EV_RECORD_STATUS` |
| `radio.h` | `drivers/radio`, 4 | `struct oblfw_radio_tx` (modulation, bytes, length, `freq_hz`, `power_dbm`, `limit_dbm` = limit of the region at the antenna, 0 when not set, `at_us` = first symbol on air); `oblfw_radio_tx_prepare`, `oblfw_radio_tx_arm`, `oblfw_radio_rx_start(dev, mod, freq_hz, from_us, until_us)`, `oblfw_radio_standby`, `oblfw_radio_sleep` (deepest sleep of the chip, ends with the next prepare or receive), `oblfw_radio_rssi`; one callback: sent (with the start), received (bytes, start of the packet on air in `local_us`, uncertainty, RSSI, SNR), failed |
| `rffe.h` | `drivers/rffe`, 4 | OFF, RX, TX; requested power to chip power; temperature |
| `radio_exec.h` | `subsys/radio_exec`, 4 | `oblfw_radio_exec_submit(job)`, `oblfw_radio_exec_set_window(window)`, `oblfw_radio_exec_quiet_until(us)` for flash work: 0 when no job needs the processor before `us`, else -EBUSY; a question, not a reservation; `oblfw_radio_exec_stop(drop)` finishes or drops all jobs and puts the radio to sleep |
| `caps.h` | `subsys/caps`, 2 (board identity, abilities), 5 (`obl_node_radio_caps_t`) | board name, abilities, allowed roles, versions |
| `store.h` | `subsys/store`, 5 (identity, settings by the storage port), 6 (record, certificates, device settings) | get, set and delete by key with a format version; erased-ahead 4 KB flash units and an atomic part for the record (`record_state_partition`, its own ZMS); `oblfw_store_record_wipe` erases both, called only by `oblfw_record_erase` and at the first start after a role change (10-03). No `obl-core` header in `subsys/store` (layout rule F006) |
| `engine.h` | `subsys/engine`, 5 | `oblfw_engine_start(params)` with a callback that sets the node's configuration; `oblfw_engine_set_hooks` (`on_fix`, `on_received`, `on_second`, run in the engine thread) |
| `ports.h` | `subsys/ports`, 5 | the four ports of `obl-core` (crypto, key store, random, storage), public key of the device, make the key |
| `prov.h` | `subsys/prov`, 5 | first provisioning over the shell (PRV-01) |
| `record.h` | `subsys/ports/record`, 6 | `oblfw_record_*`: the thin layer over `obl/log.h` on the flash units of `store`; read a block by number, confirm ranges, hours left, oldest unconfirmed, `oblfw_record_held` (confirmed ranges of phone or server). 08-02 adds the call for race events, 09-02 the minutes that nobody has copied yet |
| `link_usb.h` | `subsys/link_usb`, 9 (service link), 10 (station link added) | framed USB link; Phase 10 extends it and does not create it |
| `role.h` | `subsys/role`, 5 | `OBLFW_ROLE_REGISTER(name, needs, ops)`, stored choice, active role; `oblfw_role_set(role, confirm_loss)`; `oblfw_role_set_guard`: asked before a new role is stored, Phase 6 installs the guard of the record |
| `shorelink.h`, `shore.h`, `rolecert.h` | 10 | Shore Link records, computer session, certificate of the role |
| `outbox.h` | `subsys/outbox`, 7 (interface, RAM), 10 (flash) | put record, next from number n, acknowledge up to n; one sink at a time |
| `frame.h` | `lib/frame`, 7 | encode and decode frames with channel, sequence, check and fragments, plain C, used by Bluetooth and USB |
| `link_ble.h` | `subsys/link_ble`, 7 | session state and key of the phone, answer, pairing window, forget all |
| `ui.h` | `subsys/ui`, 7 | `struct oblfw_status` (the one status record) and its setters, ask, alert, identify, `action_register` (menu entries come in groups by it), `may_show` (display settings) |
| `power.h` | `subsys/power`, 6 | battery in percent, charging, steps, modes; `oblfw_power_off(confirmed)` (-EBUSY while racing if not confirmed, and always while an own call is active); `oblfw_power_long_race_set` and `_get` (-EBUSY while racing, -ENOTSUP without LoRa, applies after a restart) |
| `update.h`, `diag.h` | 9 (identity print already in 2, short confirm in 8.1) | gate, confirm, self-test list, kept log |

Kconfig symbols start with `CONFIG_OBLFW_`, devicetree compatibles with `obl,`, public C names with `oblfw_`. Role symbols are `CONFIG_OBLFW_ROLE_BOAT`, `_COMMITTEE`, `_STATION`, `_MARK`, `_SAFETY`.

Frame channels: 07-01 owns the list; channel 2 is the record read-out (08-03), channel 5 the live position (07-04), channel 16 the outbox. Control operations: 1 to 19 Phase 7, 20 to 39 Phase 8, 40 to 59 Phase 9 (40 factory reset, 41 information, 42 log, 43 update command), from 60 Phase 10.

Board targets: `wio_tracker_l1/nrf52840/obl` (e-ink `wio_tracker_l1/nrf52840/obl_eink`), `rak4631/nrf52840`, `t_beam_1w/esp32s3/procpu`, `wio_tracker_l2/esp32s3/procpu` (L2 and L2 Pro, boat role only until a time pulse is found). The plain name of the Wio Tracker L1 has the maker's flash map and cannot build our application. Boards are built with `--sysbuild`, so that build paths stay the same when our bootloader comes. Up to Phase 8 this builds no bootloader and needs no key: the boards keep their factory bootloader (ESP32-S3: direct start) and are flashed over USB (docs/flashing.md). From Phase 8.1 on every `--sysbuild` build needs `OBLFW_SIGNING_KEY`, a key outside the repository. The record, the outbox and the kept RAM have their final addresses from Phase 2 on; settings and identity move once, in Phase 8.1. `tools/footprint/measure.py` needs `--log` and `--board`.

Devicetree: aliases `lora0`, `gnss`, `obl-usb`. The time pulse pin is `pps-gpios` of the clock node, the radio interrupt pin its `radio-gpios` (chosen `obl,hwtime`); the receiver is chosen `obl,gnss`. Nodes for time, receiver and radio live in the board files (Wio: the shared `.dtsi` of both variants), not in `app/boards`, because the board tests need them too.

## 3. Contexts and priorities

As in `ARCHITECTURE.md` section 7. Rule for all phases: nothing above the store work queue touches internal flash (one exception: provisioning writes the device key from the shell, on the bench and never in a race); e-ink and flash work ask `radio_exec` for a quiet window; a callback from a driver runs in interrupt context, or in the service thread of the driver (radio), and copies and posts, nothing else in both cases. P-256 checks run inside a step of the node; 05-04 measures how long they take.

## 4. Order of work inside a phase

1. Interface, simulated implementation and tests on `native_sim` come first; they need no board.
2. Code for the boards comes next and is proven to build.
3. Everything that needs a board, the probe, the analyser or a phone is a separate task of type `checkpoint:human-verify`, or the last plan of the phase, with exact steps, the expected value and the rule "if X then A, else B". Work that does not depend on the result goes on.

Phase 5 needs from Phases 3 and 4 only their first plans (interfaces and simulation), so it can start before the measurements of Phases 3 and 4 are done. Results that decide a design: Phase 4 before the record writes of Phase 6 are released, Phase 7 throughput before the committee link of Phase 10.

## 5. Button at power-up and memory kept over a reset

Held while power comes on: from Phase 8.1 on recovery of the bootloader (UPD-08), before that nothing of ours, except on the Wio Tracker L2 Pro, which uses the download mode of its chip. Held while the start screen shows (or while the start LED pattern runs): service mode (UI-04). The two never overlap.

A piece of RAM that keeps its content over a reset (kept log, reset reason, boot mode) is reserved in Phase 2 at one address in both the bootloader and the application of every board, because the bootloader cannot change over the air (the bootloader itself comes in Phase 8.1; until then nothing relies on content kept over a reset): 4 KiB at 0x2003F000 (nRF52840) and at 0x50001000 (ESP32-S3, to check), split into `retained_boot_mode` (16 bytes) and `retained_log` (4080 bytes).

Flash for the outbox of a committee: boards with 16 MB have their own `outbox_partition` of 4 MiB. The Wio Tracker L1 has none: a device is a boat or a committee node, never both, so the committee role uses `record_partition` there. A change to or from the committee role erases that partition; it is refused while unread blocks are in it unless the crew confirms their loss apart (REC-08). So a boat keeps the whole memory for its record.

## 6. Record profile

`base` (0.1, 0.2, 0.5, 1 Hz) for the race, `detail` (up to 5 Hz) around starts and marks, expected hours. Detail applies while `obl-core` holds the full reporting level (from the first start message until 3 minutes after the line, and near marks and lines of the course), so the firmware decides no race state itself. The base rate of a race comes from the committee in the start sequence (`rec_rate`, `obl-core` D-91; not given means every fix). For each fix the firmware sets `obl_log_set_step(obl_node_record_step(node, device_step_ms))` and `obl_log_set_brief(obl_node_record_brief(node))` (short form on the open course, D-96: a block then runs up to ten minutes) and calls `obl_log_fix(log, fix, obl_node_record_shared(node, fix_ms))`. From the first start message until 3 minutes after the line, near marks and the finishing line, and while the node does not know the course, the step is that of the second rate of the committee (`rec_rate_mark`, D-93; not given means every fix), never longer than on the open course. The five-day race: 120 hours without a break, base 0.1 Hz, detail 1 Hz near marks (owner, 25 December 2026); in the short form every board holds it, the Wio Tracker L1 with 126 to 148 hours (docs/flash-maps.md). The step counts from the fix recorded last (D-95). Of a LoRa track packet only its position must be in the record (D-94): the firmware keeps the fixes of the last 13 whole seconds with a mark "recorded", and after each `obl_node_step` gives the one of `obl_node_lora_fix_s(node)` to `obl_log_fix_sent` if it is not recorded yet. HB positions go to `obl_log_fix_sent` at hand-over. For each start, finish, zone and reference report the last fix up to the time of the report and the first one after it go to `obl_log_fix_report`, before `obl_log_fix` for the newer one; for that the firmware also keeps the fixes of the last seconds at the full rate of the receiver. The memory a race needs is asked with `obl_node_race_record_interval(node)`, which counts the sent positions, and `obl_node_race_record_brief(node)` for the parameter `brief`. A fix that was sent on the air is always recorded. Best effort: when the expected hours do not fit, the device lowers `detail` first, then `base`, and shows the rate it uses. The source of the profile is one function in `subsys/store`: the phone or the device menu; while racing the base rate of the committee goes first.
