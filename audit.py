"""Offline review of one logger stream per shipment."""
import argparse
import csv
import re
import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def records(path, columns):
    with open(path, encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != columns.split():
            raise ValueError(f"{path}: expected {columns}")
        for row in reader:
            if None in row or any(not v or v.strip() != v for v in row.values()):
                raise ValueError(f"{path}:{reader.line_num}: malformed record")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", row["shipment"]):
                raise ValueError("Invalid shipment identifier")
            yield row


def instant(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None or t.microsecond:
        raise ValueError("Use timestamps with offsets and whole seconds")
    return int(t.timestamp())


def temperature(value):
    if not re.fullmatch(r"-?\d{1,4}(?:\.\d{1,3})?", value):
        raise ValueError(f"Invalid Celsius reading: {value}")
    return Decimal(value)


def audit(manifest, readings):
    routes = {}
    for row in records(manifest, "shipment start end low_c high_c max_gap_s"):
        key = row["shipment"]
        start, end = instant(row["start"]), instant(row["end"])
        low, high = temperature(row["low_c"]), temperature(row["high_c"])
        gap = int(row["max_gap_s"])
        if key in routes or start >= end or low >= high or gap <= 0:
            raise ValueError(f"Invalid or duplicate policy: {key}")
        routes[key] = (start, end, low, high, gap, {})
    if not routes:
        raise ValueError("Empty manifest")
    for row in records(readings, "shipment time temp_c"):
        key = row["shipment"]
        if key not in routes:
            raise ValueError(f"Unknown shipment: {key}")
        start, end, _, _, _, samples = routes[key]
        t = instant(row["time"])
        if not start <= t <= end or t in samples:
            raise ValueError(f"Duplicate or out-of-window sample: {key} {t}")
        samples[t] = temperature(row["temp_c"])

    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE points(shipment TEXT, t INTEGER, c TEXT, state TEXT, gap INTEGER)")
        for key, (start, end, low, high, gap, samples) in routes.items():
            for t in sorted(set(samples) | {start, end}):
                c = samples.get(t)
                if c is None:
                    state = "MISSING"
                elif c < low:
                    state = "LOW"
                elif c > high:
                    state = "HIGH"
                else:
                    state = "IN_RANGE"
                db.execute("INSERT INTO points VALUES (?,?,?,?,?)",
                           (key, t, str(c) if c is not None else None, state, gap))
        sql = Path(__file__).with_name("intervals.sql").read_text(encoding="utf-8")
        intervals = db.execute(sql).fetchall()
    finally:
        db.close()
    totals = {key: dict.fromkeys(("GAP", "CHANGE", "HIGH", "LOW", "IN_RANGE"), 0)
              for key in routes}
    for key, _, _, _, _, kind, length in intervals:
        totals[key][kind] += length
    summary = []
    for key, (start, end, low, high, gap, samples) in sorted(routes.items()):
        seconds = totals[key]
        assert sum(seconds.values()) == end - start
        outside = sum(not low <= c <= high for c in samples.values())
        summary.append((key, len(samples), outside, *seconds.values()))
    return summary, intervals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("readings", type=Path)
    parser.add_argument("--out", default=Path("out"), type=Path)
    args = parser.parse_args()
    summary, intervals = audit(args.manifest, args.readings)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, header, rows in [
        ("summary", "shipment samples outside_points gap_s change_s high_pair_s low_pair_s in_range_pair_s", summary),
        ("intervals", "shipment start_utc end_utc from_c to_c classification seconds", intervals),
    ]:
        path = args.out / (name + ".csv")
        if path.resolve() in {args.manifest.resolve(), args.readings.resolve()}:
            raise ValueError("Output would overwrite an input")
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header.split())
            writer.writerows(rows)
        print(path)


if __name__ == "__main__":
    main()
