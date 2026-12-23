#!/usr/bin/env python3
"""
Cowes Week 2026 course to Expedition GPX converter
===================================================

What this does
--------------
Reads a daily Cowes Week course file such as:

    3WS,3RP,4JP,4QS,8AP

and creates:

    1. An Expedition-compatible GPX route file
    2. A printable course sheet as TXT
    3. A course sheet as CSV
    4. A warning list for gates, finish lines and marks needing manual handling

Course input format
-------------------
Each course token starts with the two-character Cowes Week mark ID.
You can then add optional letters after the ID:

    P = round / leave mark to port
    S = round / leave mark to starboard
    G = gate, alert only so you can add/handle manually in Expedition

Examples:

    3WS     Mark 3W, starboard rounding
    4JP     Mark 4J, port rounding
    3WG     Mark 3W is being used as a gate, no rounding specified
    3WSG    Mark 3W, starboard rounding, also flagged as a gate
    81      Finish line, no coordinate in Table 4, included in course sheet only
    8Z      Gate from South Bramble to Prince Consort, no single coordinate

Typical use in Spyder
---------------------
1. Put this script in a folder.
2. Put a file called course.txt in the same folder.
3. Run the script.
4. Import the generated .gpx into Expedition.
5. Print/check the generated course sheet.

Notes
-----
The mark database below is manually transcribed from the Cowes Week 2026
Sailing Instructions, Table 4: Racing Marks. Coordinates are published as
latitude north and longitude west in degrees and decimal minutes.

The GPX file uses decimal degrees, with west longitudes written as negative.
"""

from __future__ import annotations

import csv
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

COURSE_FILE = "course.txt"
OUTPUT_FOLDER = "."
EXPORT_MARK_DATABASE_CSV = True
MARK_DATABASE_OUTPUT = "cowes_week_2026_marks_decimal.csv"
GPX_NS = "http://www.topografix.com/GPX/1/1"


# -----------------------------------------------------------------------------
# Embedded mark database from Cowes Week 2026 Sailing Instructions Table 4
# Format: id, name, lat N in DDM, lon W in DDM, type
# type = mark, line, gate, laid, fixed
# -----------------------------------------------------------------------------

MARK_ROWS = """id,name,lat_n,lon_w,type
1A,Peveril Ledge,50 36.41,01 56.10,mark
1B,Poole Bar No 1,50 39.29,01 55.14,mark
1C,Stoneways Marine,50 40.31,01 54.02,mark
1D,The Rig Shop,50 41.08,01 54.26,mark
1E,Ledge Buoy,50 41.50,01 41.60,mark
1F,Needles Fairway,50 38.24,01 38.98,mark
1G,South West Shingles,50 39.29,01 37.52,mark
1H,Bridge,50 39.63,01 36.88,mark
1J,Shingles Elbow,50 40.37,01 36.05,mark
1K,North Head,50 42.69,01 35.52,mark
1L,Needles Lighthouse,50 39.73,01 35.50,mark
1M,Warden,50 41.48,01 33.55,mark
1N,North East Shingles,50 41.96,01 33.41,mark
11,East Hook,50 40.58,01 55.23,mark
13,Parkstone YC,50 39.61,01 55.20,mark
2A,Hill Robinson,50 42.77,01 32.43,mark
2B,Dunford Construction,50 43.38,01 31.54,mark
2C,Colten,50 43.83,01 30.86,mark
2D,Lymington Yacht Haven,50 44.24,01 29.90,mark
2E,Circle Marine Insurance,50 44.24,01 29.90,mark
2F,Berthon,50 44.20,01 29.22,mark
2G,Bridgeworks WAN Acceleration,50 44.79,01 28.47,mark
2H,Draycott Chartered Surveyors,50 44.30,01 28.16,mark
2J,Zwerver,50 45.11,01 27.34,mark
2K,Greenings Fintech,50 44.83,01 26.09,mark
2L,Royal Lymington YC,50 43.14,01 31.95,mark
2R,Powder Byrne,50 45.43,01 25.89,mark
2T,Lymington Bank,50 43.10,01 30.85,mark
2U,Tuakana Construction,50 43.67,01 29.50,mark
2X,Solent Bank,50 44.23,01 27.37,mark
20,Sconce,50 42.53,01 31.43,mark
21,Black Rock,50 42.57,01 30.59,mark
22,Charles Stanley,50 42.86,01 29.40,mark
24,BDM CX,50 42.86,01 28.42,mark
25,Contessa 26 Association,50 43.15,01 27.49,mark
26,Hamstead Ledge,50 43.87,01 26.18,mark
27,Adam Harding-Domeney,50 42.97,01 28.16,mark
28,Harwoods,50 42.73,01 28.69,mark
3A,West Lepe,50 45.24,01 24.09,mark
3B,Newtown East,50 44.36,01 23.80,mark
3C,Basher,50 45.64,01 23.12,mark
3D,Salt Mead,50 44.51,01 23.04,mark
3E,The Boss,50 46.13,01 22.19,mark
3F,Markby,50 44.72,01 21.95,mark
3G,Cowes Week 200,50 46.58,01 21.46,mark
3H,East Lepe,50 45.93,01 21.07,mark
3K,Lepe Spit,50 46.78,01 20.64,mark
3L,Gurnard Ledge,50 45.51,01 20.59,mark
3N,MDL Marinas,50 47.07,01 19.88,mark
3P,Cowes Yacht Haven,50 45.68,01 19.98,mark
3Q,Pollys Challenge,50 45.97,01 19.45,mark
3R,North East Gurnard,50 47.06,01 19.42,mark
3S,SCRA.ORG.UK,50 47.81,01 19.25,mark
3T,CHS,50 46.10,01 18.87,mark
3U,Gurnard,50 46.22,01 18.84,mark
3V,West Bramble,50 47.20,01 18.65,mark
3W,Williams Shipping,50 47.20,01 18.55,mark
3X,Island Sailing Club,50 46.10,01 18.43,mark
3Y,West Knoll,50 47.43,01 17.84,mark
3Z,Trinity House Buoy,50 46.31,01 17.75,mark
30,RORC,50 47.12,01 17.72,mark
31,South Bramble,50 46.98,01 17.72,mark
33,Prince Consort,50 46.41,01 17.56,mark
34,Cowes Corinthian,50 46.15,01 17.20,mark
39,Snowden,50 46.20,01 17.75,mark
4B,Coronation,50 49.55,01 17.62,mark
4C,Fumesy,50 49.21,01 17.46,mark
4E,Andy Cassell,50 47.67,01 17.00,mark
4F,Royal Thames,50 47.20,01 17.00,mark
4G,Chieftain Training,50 49.45,01 16.91,mark
4H,East Knoll,50 47.96,01 16.83,mark
4J,hamblewinterseries.com,50 48.63,01 16.56,mark
4K,Royal London YC,50 46.15,01 16.65,mark
4L,Jane,50 49.03,01 16.49,mark
4M,Hill Head,50 48.07,01 16.00,mark
4N,Ben F Wood,50 47.27,01 15.90,mark
4P,West Ryde Middle,50 46.48,01 15.79,mark
4Q,John Fisher,50 48.46,01 15.72,mark
4R,Darling Buoy,50 49.18,01 15.71,mark
4S,Royal Southern,50 48.86,01 15.43,mark
4T,Norris,50 45.97,01 15.51,mark
4U,Goodall Roofing,50 46.43,01 15.09,mark
4V,Hamble Yacht Services,50 48.13,01 14.64,mark
4W,Ancasta,50 47.33,01 14.59,mark
4X,Colette,50 45.53,01 14.39,mark
4Y,North Ryde Middle,50 46.61,01 14.31,mark
4Z,South Ryde Middle,50 46.13,01 14.16,mark
40,Haven Knox Johnston Specialist,50 47.66,01 13.65,mark
41,East Bramble,50 47.23,01 13.64,mark
42,Peel Bank,50 45.49,01 13.35,mark
43,Little Ship Club,50 46.16,01 13.09,mark
44,Royal Yacht Squadron,50 47.31,01 12.10,mark
45,South East Ryde Middle,50 45.93,01 12.10,mark
46,North East Ryde Middle,50 46.21,01 11.88,mark
47,Contessa 32 Class,50 47.70,01 15.25,mark
48,Paul Heys,50 48.21,01 16.68,mark
49,250th Anniversary,50 46.40,01 13.58,mark
5A,Quarr,50 45.03,01 11.89,mark
5B,Motherbank,50 45.49,01 11.21,mark
5C,Browndown,50 46.57,01 10.95,mark
5D,Kemps Quay,50 45.18,01 09.65,mark
5E,Stokes Bay East,50 46.26,01 08.76,mark
5F,North Sturbridge,50 45.33,01 08.23,mark
5G,Baker Trayte Marine,50 46.42,01 07.90,mark
5J,KB Dry Stack,50 46.61,01 07.29,mark
5M,Gleeds,50 46.11,01 06.52,mark
5Q,Outer Spit,50 45.44,01 05.46,mark
50,Fairhall West,50 46.81,01 10.40,mark
51,SBSC Central,50 46.60,01 09.85,mark
6A,No Mans Land Fort,50 44.40,01 05.70,mark
6B,Horse Sand Fort,50 45.01,01 04.34,mark
6C,Warner,50 43.87,01 03.99,mark
6D,Horse Elbow,50 44.26,01 03.88,mark
6E,West Princessa,50 40.16,01 03.65,mark
6F,Bembridge Ledge Buoy,50 41.15,01 02.81,mark
6G,St Helens Buoy,50 43.36,01 02.41,mark
6H,Dean Elbow,50 43.69,01 01.88,mark
6J,Nab East,50 42.86,01 00.80,mark
6K,Horse Tail,50 43.23,01 00.23,mark
6L,Winner,50 45.10,01 00.10,mark
6M,Nab End,50 42.63,00 59.49,mark
6N,Dean Tail,50 42.99,00 59.17,mark
6P,New Grounds,50 41.84,00 58.49,mark
6R,Nab Tower,50 40.08,00 57.15,mark
6S,Outer Nab No 2,50 38.43,00 57.70,mark
80,RYS Flagstaff,50 46.004,01 18.055,fixed
81,RYS Finish Line (RYS Flagstaff),50 46.004,01 18.055,line
88,Breakwater Finish Line (8G),50 46.29,01 17.30,line
89,RYS Outer Start / Finish (RYS Flagstaff),50 46.004,01 18.055,line
8A,Alpha,50 46.29,01 18.13,mark
8G,Gamma,50 46.29,01 17.30,mark
8F,Laid mark 8F,50 43.46,01 26.76,laid
8H,Laid mark 8H,50 45.20,01 20.66,laid
8J,Laid mark 8J,50 45.62,01 24.08,laid
8K,Laid mark 8K,50 44.99,01 21.16,laid
8S,Laid mark 8S,50 45.79,01 15.25,laid
8X,Laid mark 8X,50 47.47,01 12.90,laid
8W,Laid Windward Mark,,,laid
8Z,Gate: South Bramble (31) to Prince Consort (33),50 46.41,01 17.56,gate
"""


@dataclass
class Mark:
    id: str
    name: str
    lat: Optional[float]
    lon: Optional[float]
    type: str


@dataclass
class CourseLeg:
    sequence: int
    original: str
    mark_id: str
    rounding: str
    is_gate: bool
    mark: Optional[Mark]
    alert: str = ""


def ddm_to_decimal(value: str, hemisphere: str) -> Optional[float]:
    """Convert degrees and decimal minutes to decimal degrees."""
    value = (value or "").strip()
    if not value or value.lower() == "n/a":
        return None

    parts = value.split()
    if len(parts) < 2:
        return None

    deg = float(parts[0])
    minutes = float(parts[1])
    decimal = deg + minutes / 60.0

    if hemisphere.upper() in ("S", "W"):
        decimal *= -1.0

    return decimal


def load_marks() -> Dict[str, Mark]:
    marks: Dict[str, Mark] = {}
    reader = csv.DictReader(MARK_ROWS.strip().splitlines())

    for row in reader:
        mark_id = row["id"].strip().upper()
        lat = ddm_to_decimal(row.get("lat_n", ""), "N")
        lon = ddm_to_decimal(row.get("lon_w", ""), "W")
        marks[mark_id] = Mark(
            id=mark_id,
            name=row["name"].strip(),
            lat=lat,
            lon=lon,
            type=row.get("type", "mark").strip().lower(),
        )

    return marks


def export_mark_database(marks: Dict[str, Mark], output_file: str) -> None:
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "name", "lat", "lon", "type"])
        writer.writeheader()
        for mark_id in sorted(marks):
            m = marks[mark_id]
            writer.writerow({
                "id": m.id,
                "name": m.name,
                "lat": "" if m.lat is None else f"{m.lat:.8f}",
                "lon": "" if m.lon is None else f"{m.lon:.8f}",
                "type": m.type,
            })


def safe_filename(value: str) -> str:
    value = value.strip() or "Cowes_Week_Course"
    value = re.sub(r"[^A-Za-z0-9._ -]+", "_", value)
    value = re.sub(r"\s+", "_", value)
    return value


def normalise_course_text(text: str) -> List[str]:
    cleaned_lines = []
    for line in text.splitlines():
        cleaned_lines.append(line.split("#", 1)[0])

    text = "\n".join(cleaned_lines)
    text = text.replace("→", ",").replace("->", ",")
    text = text.replace(";", ",").replace("/", ",")
    text = re.sub(r"\s+", ",", text)

    tokens = []
    for token in text.split(","):
        token = re.sub(r"[^A-Za-z0-9]", "", token).upper().strip()
        if token:
            tokens.append(token)

    return tokens


def parse_course_token(token: str, marks: Dict[str, Mark], sequence: int) -> CourseLeg:
    """Parse tokens such as 3WS, 4JP, 3WSG, 8Z."""
    if len(token) < 2:
        return CourseLeg(sequence, token, token, "", False, None, "Invalid token")

    mark_id = token[:2].upper()
    suffix = token[2:].upper()

    p_count = suffix.count("P")
    s_count = suffix.count("S")
    is_gate = "G" in suffix

    if p_count and s_count:
        rounding = "ERROR: both P and S supplied"
    elif p_count:
        rounding = "Port"
    elif s_count:
        rounding = "Starboard"
    else:
        rounding = ""

    mark = marks.get(mark_id)
    alerts = []

    if mark is None:
        alerts.append("Mark ID not found in database")
    else:
        if mark.type == "gate":
            is_gate = True
        if mark.type == "line":
            alerts.append("Line/finish item, not a physical waypoint")
        if mark.lat is None or mark.lon is None:
            alerts.append("No single coordinate available, not written to GPX")
        if is_gate:
            alerts.append("GATE: add/handle manually in Expedition")

    if rounding.startswith("ERROR"):
        alerts.append(rounding)

    return CourseLeg(
        sequence=sequence,
        original=token,
        mark_id=mark_id,
        rounding=rounding,
        is_gate=is_gate,
        mark=mark,
        alert="; ".join(alerts),
    )

def load_course_from_args_or_file(marks: Dict[str, Mark]) -> List[CourseLeg]:

    if len(sys.argv) > 1:
        
        course_text = sys.argv[1]
        
        print("\nCourse supplied on command line:")
        print(course_text)
        
        tokens = normalise_course_text(course_text)
        
        return [
            parse_course_token(token, marks, i + 1)
            for i, token in enumerate(tokens)        
        ]

    return load_course(COURSE_FILE, marks)

def load_course(course_file: str, marks: Dict[str, Mark]) -> List[CourseLeg]:
    path = Path(course_file)
    if not path.exists():
        path.write_text("3WS,3RP,4JP,4QS,8AP,81\n", encoding="utf-8")
        raise RuntimeError(
            f"ERROR: NO COURSE FILE. UPLOAD AND RE-RUN"
        )

    tokens = normalise_course_text(path.read_text(encoding="utf-8"))
    if not tokens:
        raise RuntimeError("No course tokens were found in course.txt")

    return [parse_course_token(token, marks, i + 1) for i, token in enumerate(tokens)]


def gpx_description(leg: CourseLeg) -> str:
    mark = leg.mark
    if mark is None:
        return "Unknown mark"

    parts = [mark.name]

    if leg.rounding and not leg.rounding.startswith("ERROR"):
        parts.append(f"{leg.rounding} rounding")

    if leg.is_gate:
        parts.append("GATE - handle manually in Expedition")

    if leg.alert:
        parts.append(leg.alert)

    return " - ".join(parts)


def create_gpx(course: List[CourseLeg], output_file: str, route_name: str) -> int:
    ET.register_namespace("", GPX_NS)

    gpx = ET.Element(
        f"{{{GPX_NS}}}gpx",
        attrib={
            "version": "1.1",
            "creator": "Cowes Week Course Builder",
        },
    )

    metadata = ET.SubElement(gpx, f"{{{GPX_NS}}}metadata")
    ET.SubElement(metadata, f"{{{GPX_NS}}}name").text = route_name
    ET.SubElement(metadata, f"{{{GPX_NS}}}time").text = datetime.now().replace(microsecond=0).isoformat() + "Z"

    route = ET.SubElement(gpx, f"{{{GPX_NS}}}rte")
    ET.SubElement(route, f"{{{GPX_NS}}}name").text = route_name

    written = 0
    for leg in course:
        mark = leg.mark
        if mark is None or mark.lat is None or mark.lon is None:
            continue
        if leg.is_gate:
            # A gate is deliberately not written as a normal route waypoint.
            # The alert sheet tells you to handle it manually in Expedition.
            continue

        rtept = ET.SubElement(
            route,
            f"{{{GPX_NS}}}rtept",
            attrib={"lat": f"{mark.lat:.8f}", "lon": f"{mark.lon:.8f}"},
        )
        
        # Name of the mark for the gps file
        # ET.SubElement(rtept, f"{{{GPX_NS}}}name").text = mark.id # Original, just showed the name.
        waypoint_name = mark.id
        
        if leg.is_gate:
            waypoint_name += " GATE"
        
        elif mark.id in ("81", "88", "89"):
            waypoint_name += " FINISH"
        
        elif leg.rounding == "Port":
           waypoint_name += " PORT"
        
        elif leg.rounding == "Starboard":
            waypoint_name += " STARBOARD"
        
        ET.SubElement(
        rtept,
        f"{{{GPX_NS}}}name"
        ).text = waypoint_name
        
        
        # GPS Description of the mark:
        ET.SubElement(rtept, f"{{{GPX_NS}}}desc").text = gpx_description(leg)
        written += 1

    tree = ET.ElementTree(gpx)
    try:
        ET.indent(tree, space="  ")
    except AttributeError:
        pass

    tree.write(output_file, encoding="utf-8", xml_declaration=True)
    return written


def create_course_sheet_txt(course: List[CourseLeg], output_file: str, route_name: str) -> None:
    lines = []
    lines.append(f"Cowes Week course sheet: {route_name}")
    lines.append(f"Created: {datetime.now().strftime('%d %b %Y %H:%M')}")
    lines.append("")
    lines.append(f"{'Seq':>3}  {'Input':<8} {'Mark':<4} {'Rounding':<10} {'Type':<6} {'Name':<38} {'Alert'}")
    lines.append("-" * 110)

    for leg in course:
        mark = leg.mark
        name = mark.name if mark else "UNKNOWN"
        mark_type = mark.type if mark else "unknown"
        rounding = leg.rounding or "-"
        alert = leg.alert or ""
        lines.append(
            f"{leg.sequence:>3}  {leg.original:<8} {leg.mark_id:<4} {rounding:<10} "
            f"{mark_type:<6} {name:<38} {alert}"
        )

    lines.append("")
    gate_alerts = [leg for leg in course if leg.is_gate]
    manual_alerts = [leg for leg in course if leg.alert]

    if gate_alerts:
        lines.append("GATE ALERTS")
        lines.append("-----------")
        lines.append("The following course items are gates. Check these manually and add/handle them in Expedition:")
        for leg in gate_alerts:
            name = leg.mark.name if leg.mark else "UNKNOWN"
            lines.append(f"  Seq {leg.sequence}: {leg.original} / {leg.mark_id} / {name}")
        lines.append("")

    if manual_alerts:
        lines.append("OTHER MANUAL CHECKS")
        lines.append("-------------------")
        for leg in manual_alerts:
            lines.append(f"  Seq {leg.sequence}: {leg.original} - {leg.alert}")
        lines.append("")

    Path(output_file).write_text("\n".join(lines), encoding="utf-8")


def create_course_sheet_csv(course: List[CourseLeg], output_file: str) -> None:
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sequence", "input", "mark_id", "name", "rounding", "is_gate",
                "type", "lat", "lon", "written_to_gpx", "alert",
            ],
        )
        writer.writeheader()

        for leg in course:
            mark = leg.mark
            written_to_gpx = bool(mark and mark.lat is not None and mark.lon is not None and not leg.is_gate)
            writer.writerow({
                "sequence": leg.sequence,
                "input": leg.original,
                "mark_id": leg.mark_id,
                "name": mark.name if mark else "UNKNOWN",
                "rounding": leg.rounding,
                "is_gate": "yes" if leg.is_gate else "no",
                "type": mark.type if mark else "unknown",
                "lat": "" if not mark or mark.lat is None else f"{mark.lat:.8f}",
                "lon": "" if not mark or mark.lon is None else f"{mark.lon:.8f}",
                "written_to_gpx": "yes" if written_to_gpx else "no",
                "alert": leg.alert,
            })


def print_summary(course: List[CourseLeg], gpx_file: str, txt_file: str, csv_file: str, written_count: int) -> None:
    print("\nCourse summary")
    print("--------------")
    print(f"Course items read: {len(course)}")
    print(f"Route points written to GPX: {written_count}")

    gates = [leg for leg in course if leg.is_gate]
    alerts = [leg for leg in course if leg.alert]

    if gates:
        print("\nGATE ALERT")
        print("----------")
        print("These are gates and have NOT been written as normal GPX route points:")
        for leg in gates:
            name = leg.mark.name if leg.mark else "UNKNOWN"
            print(f"  Seq {leg.sequence}: {leg.original} / {leg.mark_id} / {name}")
        print("Add/handle these manually in Expedition.")

    if alerts:
        print("\nManual checks")
        print("-------------")
        for leg in alerts:
            print(f"  Seq {leg.sequence}: {leg.original} - {leg.alert}")

    print("\nFiles created")
    print("-------------")
    print(f"GPX route:        {gpx_file}")
    print(f"Course sheet TXT: {txt_file}")
    print(f"Course sheet CSV: {csv_file}")
    if EXPORT_MARK_DATABASE_CSV:
        print(f"Mark database:    {MARK_DATABASE_OUTPUT}")


def main() -> None:
    print("Cowes Week 2026 course to Expedition GPX converter")
    print("=" * 55)

    try:
        marks = load_marks()

        if EXPORT_MARK_DATABASE_CSV:
            export_mark_database(marks, MARK_DATABASE_OUTPUT)

        # course = load_course(COURSE_FILE, marks) # For CSV file input of course
        course = load_course_from_args_or_file(marks) # For loading from command line.  

        default_route_name = "IRC5_" + datetime.now().strftime("%Y-%m-%d") #If the input batch file has a route name in it'll use that instead. 
        if len(sys.argv) > 2:
            default_route_name = sys.argv[2]
        
        # route_name = input(f"Route name [{default_route_name}]: ").strip() or default_route_name 'This allowed it to be changed. not required
        route_name = default_route_name
        
        base = safe_filename(route_name)

        gpx_file = str(Path(OUTPUT_FOLDER) / f"{base}.gpx")
        txt_file = str(Path(OUTPUT_FOLDER) / f"{base}_course_sheet.txt")
        csv_file = str(Path(OUTPUT_FOLDER) / f"{base}_course_sheet.csv")

        written_count = create_gpx(course, gpx_file, route_name)
        create_course_sheet_txt(course, txt_file, route_name)
        # create_course_sheet_csv(course, csv_file)
        print_summary(course, gpx_file, txt_file, csv_file, written_count)


    except Exception as exc:
        print("\nERROR")
        print("-----")
        print(exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
