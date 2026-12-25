#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Tests of gnss_track.py.  python -B -m unittest discover -s tools/sim -t tools/sim"""

import tempfile
import unittest
from pathlib import Path

import gnss_track

COMMITTED = Path(__file__).resolve().parents[2] / "tests" / "data" / "tracks" / "synthetic_1hz.csv"


def gpx_text(points):
    body = "".join('<trkpt lat="%s" lon="%s"><time>%s</time></trkpt>' % p for p in points)
    return '<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>%s</trkseg></trk></gpx>' % body


class Track(unittest.TestCase):
    def convert(self, points):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "track.gpx"
            path.write_text(gpx_text(points), encoding="utf-8")
            rows = gnss_track.gpx(path)
        self.assertEqual(rows[0], gnss_track.HEADER)
        return [[float(v) for v in r.split(",")] for r in rows[1:]]

    def test_committed_track_is_the_one_synth_writes(self):
        self.assertEqual(COMMITTED.read_text(encoding="ascii").splitlines(), gnss_track.synth())

    def test_points_are_brought_to_one_a_second(self):
        rows = self.convert([("56.0", "3.0", "2026-12-20T10:00:00Z"), ("56.0009", "3.0", "2026-12-20T10:00:05Z"),
                             ("56.0009", "3.0", "2026-12-20T10:00:07.5Z")])
        self.assertEqual([r[0] for r in rows], list(range(8)))
        self.assertAlmostEqual(rows[1][1], 56.00018, places=6)
        self.assertAlmostEqual(rows[1][3], 20.0, delta=0.1)
        self.assertEqual(rows[1][4], 0.0)
        self.assertEqual(rows[6][3], 0.0)

    def test_a_break_stays_a_break(self):
        rows = self.convert([("56.0", "3.0", "2026-12-20T10:00:00Z"), ("56.0", "3.001", "2026-12-20T10:00:02Z"),
                             ("56.0", "3.1", "2026-12-20T10:01:00Z"), ("56.0", "3.101", "2026-12-20T10:01:02Z")])
        self.assertEqual([r[0] for r in rows], [0, 1, 60, 61])

    def test_across_the_date_line(self):
        rows = self.convert([("0", "179.9999", "2026-12-20T10:00:00Z"), ("0", "-179.9999", "2026-12-20T10:00:04Z")])
        self.assertTrue(all(abs(r[2]) > 179.99 for r in rows))
        self.assertAlmostEqual(rows[0][4], 90.0)

    def test_too_little_is_refused(self):
        with self.assertRaises(ValueError):
            self.convert([("56.0", "3.0", "2026-12-20T10:00:00Z")])


if __name__ == "__main__":
    unittest.main()
