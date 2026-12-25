# SPDX-License-Identifier: Apache-2.0
"""Builds the boards that must not build and checks that each stops at its own message.

Run it in the west workspace with the Zephyr environment set:
    python -B <repository>/tests/unit/subsys/caps/must_not_build.py [-j N] [extra CMake arguments]
Exit 0 when every build stops at the expected message, else 1.
"""

import argparse
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED = {
    "boat_without_gnss": "role boat needs a radio",
    "boat_without_radio": "role boat needs a radio",
    "committee_without_link": "role committee needs Bluetooth",
    "committee_without_pulse": "role committee needs a time pulse",
    "mark_without_pulse": "role mark needs a time pulse",
    "safety_without_pulse": "role safety needs a time pulse",
    "station_without_pulse": "role station needs a time pulse",
    "station_without_usb": "role station needs a radio (alias lora0) and USB",
}


def build(name, folder, extra):
    cmd = ["west", "build", "-p", "always", "-b", "native_sim/native/64", str(HERE), "-d", str(Path(folder) / name),
           "--", "-DDTC_OVERLAY_FILE=%s" % (HERE / (name + ".overlay"))] + extra
    done = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if done.returncode == 0:
        return "built, but must not"
    if 'static assertion failed: "%s' % EXPECTED[name] not in done.stdout:
        return "stopped for another reason:\n" + done.stdout[-1500:]
    return None


def main():
    ap = argparse.ArgumentParser(description="Boards that must not build.")
    ap.add_argument("-j", type=int, default=4, help="builds at the same time (default 4)")
    args, extra = ap.parse_known_args()
    found = {p.stem for p in HERE.glob("*_without_*.overlay")}
    if found != set(EXPECTED):
        print("overlays and expected messages differ:", sorted(found ^ set(EXPECTED)))
        return 1
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(args.j) as pool:
        results = dict(zip(sorted(EXPECTED), pool.map(lambda n: build(n, folder, extra), sorted(EXPECTED))))
    for name, problem in results.items():
        print("%s: %s" % (name, problem or "stops as expected"))
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
