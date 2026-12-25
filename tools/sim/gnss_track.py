#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Tracks for the simulated receiver: CSV with one row a second.

Usage:
    python -B tools/sim/gnss_track.py synth [-o FILE]
    python -B tools/sim/gnss_track.py gpx INPUT.gpx [-o FILE]

Columns: t_s,lat,lon,sog_mps,cog_deg.

synth writes the same ten minutes every time: a boat that beats against a north
wind in open sea, with a tack every 75 seconds. It is
tests/data/tracks/synthetic_1hz.csv.
gpx reads the points of a GPX file, brings them to one a second and works out
speed and course. A break of more than 10 seconds stays a break: the simulated
receiver has no fix there. Recorded tracks are never put into the repository.

Python standard library only. Open only GPX files that you trust.
"""

import argparse
import math
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

HEADER = "t_s,lat,lon,sog_mps,cog_deg"
EARTH_M = 6371008.8
GAP_S = 10.0

SYNTH_S = 600
SYNTH_START = (56.0, 3.0)
LEG_S = 75
TURN_S = 8
SPEED_MPS = 3.2
TURN_SPEED_MPS = 1.9
WIND_ANGLE_DEG = 43.0


def move(lat, lon, distance, course):
    """The point after `distance` metres on `course`; exact enough for steps of a few metres."""
    lat2 = lat + math.degrees(distance * math.cos(math.radians(course)) / EARTH_M)
    lon2 = lon + math.degrees(distance * math.sin(math.radians(course)) / (EARTH_M * math.cos(math.radians(lat))))
    return lat2, lon2


def leg(lat1, lon1, lat2, lon2):
    """Distance in metres and course in degrees between two near points."""
    dlon = (lon2 - lon1 + 540.0) % 360.0 - 180.0
    north = math.radians(lat2 - lat1) * EARTH_M
    east = math.radians(dlon) * EARTH_M * math.cos(math.radians((lat1 + lat2) / 2.0))
    return math.hypot(north, east), math.degrees(math.atan2(east, north)) % 360.0


def row(t, lat, lon, speed, course):
    return "%d,%.7f,%.7f,%.2f,%.1f" % (t, lat, lon, speed, round(course, 1) % 360.0)


def synth():
    lat, lon = SYNTH_START
    rows = [HEADER]
    for t in range(SYNTH_S):
        side = 1.0 if (t // LEG_S) % 2 == 0 else -1.0
        since = t % LEG_S
        if t >= LEG_S and since < TURN_S:
            # Through the wind from the old side to the new one, slower on the way.
            part = since / TURN_S
            course = side * WIND_ANGLE_DEG * (2.0 * part - 1.0)
            speed = SPEED_MPS + (TURN_SPEED_MPS - SPEED_MPS) * math.sin(math.pi * part)
        else:
            course = side * WIND_ANGLE_DEG
            speed = SPEED_MPS
        rows.append(row(t, lat, lon, speed, course % 360.0))
        lat, lon = move(lat, lon, speed, course)
    return rows


def gpx_points(path):
    """(seconds, latitude, longitude) of every track point with a time, in order, without doubles."""
    points = []
    for node in ET.parse(path).iter():
        if node.tag.rsplit("}", 1)[-1] != "trkpt":
            continue
        stamp = next((c.text for c in node if c.tag.rsplit("}", 1)[-1] == "time" and c.text), None)
        if stamp is None:
            continue
        when = datetime.fromisoformat(stamp.strip().replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        points.append((when.timestamp(), float(node.get("lat")), float(node.get("lon"))))
    points.sort(key=lambda p: p[0])
    out = []
    for point in points:
        if not (-90.0 <= point[1] <= 90.0 and -180.0 <= point[2] <= 180.0):
            raise ValueError("a position is out of range")
        if not out or point[0] > out[-1][0]:
            out.append(point)
    return out


def gpx(path):
    points = gpx_points(path)
    if len(points) < 2:
        raise ValueError("fewer than two points with a time")
    start = math.ceil(points[0][0])
    rows = [HEADER]
    for (t1, lat1, lon1), (t2, lat2, lon2) in zip(points, points[1:]):
        if t2 - t1 > GAP_S:
            continue
        distance, course = leg(lat1, lon1, lat2, lon2)
        dlon = (lon2 - lon1 + 540.0) % 360.0 - 180.0
        # Each second belongs to one interval: its start is in, its end is not.
        for t in range(math.ceil(t1), math.ceil(t2)):
            part = (t - t1) / (t2 - t1)
            lon = (lon1 + dlon * part + 540.0) % 360.0 - 180.0
            rows.append(row(t - start, lat1 + (lat2 - lat1) * part, lon, distance / (t2 - t1), course))
    if len(rows) < 2:
        raise ValueError("no two points are within %d seconds" % GAP_S)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="Tracks for the simulated receiver.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("synth", help="the fixed ten minute track of the tests")
    two = commands.add_parser("gpx", help="convert a GPX file")
    two.add_argument("input")
    for sub in (one, two):
        sub.add_argument("-o", "--output", help="file to write (default: standard output)")
    args = parser.parse_args(argv)
    try:
        rows = synth() if args.command == "synth" else gpx(args.input)
    except (OSError, ValueError, TypeError, ET.ParseError) as err:
        print("gnss_track: %s" % err, file=sys.stderr)
        return 1
    text = "\n".join(rows) + "\n"
    if args.output:
        with open(args.output, "w", encoding="ascii", newline="\n") as out:
            out.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
