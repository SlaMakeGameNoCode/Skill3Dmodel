"""Plan a frame holdout and compare contour residuals in source pixels."""

import argparse
import csv
import json
import math
from pathlib import Path


def positive(value, label):
    digits = str(value).strip()
    if not digits.isdecimal() or int(digits) < 1:
        raise ValueError(f"{label} must be a positive integer")
    return int(digits)


def number(text, label):
    try:
        x = float(text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {label}") from exc
    if not math.isfinite(x):
        raise ValueError(f"Non-finite {label}")
    return x


def partition(frames, ranges, guard=0, loop=False):
    """Inclusive, one-based intervals. Frames in a guard never enter the fit."""
    frames = positive(frames, "frames")
    if type(guard) is not int or guard < 0 or guard >= frames:
        raise ValueError("guard must be an integer from zero to frames minus one")
    if type(loop) is not bool:
        raise ValueError("loop must be a boolean")
    if not isinstance(ranges, (list, tuple)) or not all(isinstance(r, str) for r in ranges):
        raise ValueError("ranges must be a sequence of intervals")
    held = set()
    for spec in ranges:
        lo, sep, hi = spec.partition(":")
        start = positive(lo, "interval start")
        end = positive(hi, "interval end") if sep else start
        if not start <= end <= frames:
            raise ValueError(f"Invalid interval {spec} for frames 1–{frames}")
        held.update(range(start, end + 1))
    if not held:
        raise ValueError("Reserve at least one frame")
    # Difference array keeps long intervals and overlapping guard bands inexpensive.
    changes = [0] * (frames + 2)

    def cover(lo, hi):
        changes[lo] += 1
        changes[hi + 1] -= 1

    for frame in held:
        lo, hi = frame - guard, frame + guard
        cover(max(1, lo), min(frames, hi))
        if loop and lo < 1:
            cover(frames + lo, frames)
        if loop and hi > frames:
            cover(1, hi - frames)
    fit, buffer = [], []
    active = 0
    for f in range(1, frames + 1):
        active += changes[f]
        if f not in held:
            (buffer if active else fit).append(f)
    if not fit:
        raise ValueError("Holdout and guard leave no fitting frames")
    return {
        "frames": frames,
        "ranges": list(ranges),
        "guard": guard,
        "loop": loop,
        "fit": fit,
        "buffer": buffer,
        "holdout": sorted(held),
    }


def read_plan(path):
    with Path(path).open(encoding="utf-8-sig") as fp:
        obj = json.load(fp)
    try:
        computed = partition(obj["frames"], obj["ranges"], obj["guard"], obj["loop"])
    except (KeyError, AttributeError, TypeError) as exc:
        raise ValueError("Invalid frame plan") from exc
    if computed != obj:
        raise ValueError("Frame plan is inconsistent. Regenerate it with split.")
    return computed


RAW = {"frame", "point", "reference_y", "baseline_y", "candidate_y"}
MEANS = {"frame", "count", "baseline_mae", "candidate_mae"}


def observations(stream):
    rows = csv.DictReader(stream)
    names = rows.fieldnames or []
    if len(names) != len(set(names)) or set(names) not in (RAW, MEANS):
        raise ValueError("Expected the exact point or frame-mean CSV columns in the tool guide")
    raw = set(names) == RAW
    groups = {}
    seen = set()
    for row in rows:
        if None in row or None in row.values():
            raise ValueError(f"Missing or extra columns at line {rows.line_num}")
        f = positive(row["frame"], "frame")
        point = row["point"].strip() if raw else None
        if raw and not point:
            raise ValueError(f"Missing point ID at line {rows.line_num}")
        if (f, point) in seen:
            raise ValueError(f"Duplicate observation for frame {f}, point {point}")
        seen.add((f, point))
        if raw:
            ref = number(row["reference_y"], "reference_y")
            a = abs(number(row["baseline_y"], "baseline_y") - ref)
            b = abs(number(row["candidate_y"], "candidate_y") - ref)
            n = 1
        else:
            n = positive(row["count"], "count")
            a = number(row["baseline_mae"], "baseline_mae")
            b = number(row["candidate_mae"], "candidate_mae")
            if min(a, b) < 0:
                raise ValueError("Mean absolute error cannot be negative")
        g = groups.setdefault(f, [0, 0.0, 0.0])
        g[0] += n
        g[1] += n * a
        g[2] += n * b
        if not all(math.isfinite(total) for total in g[1:]):
            raise ValueError("Residual overflow")
    if not groups:
        raise ValueError("No observations")
    return groups


def score(stream, plan=None):
    groups = observations(stream)
    if plan is not None:
        if max(groups) > plan["frames"]:
            raise ValueError("CSV contains frames outside the plan")
        frames = plan["holdout"]
        missing = sorted(set(frames) - groups.keys())
        if missing:
            raise ValueError(f"Missing {len(missing)} holdout frames, starting at {missing[0]}")
    else:
        frames = sorted(groups)
    rows = []
    for frame in frames:
        n, a, b = groups[frame]
        rows.append(
            {
                "frame": frame,
                "count": n,
                "baseline_mae": a / n,
                "candidate_mae": b / n,
                "delta": (b - a) / n,
            }
        )
    points = sum(r["count"] for r in rows)
    mean_a = math.fsum(groups[f][1] for f in frames) / points
    mean_b = math.fsum(groups[f][2] for f in frames) / points
    return {
        "scope": "planned holdout" if plan else "all supplied observations",
        "units": "source pixels",
        "frames": len(rows),
        "points": points,
        "baseline_mae": mean_a,
        "candidate_mae": mean_b,
        "reduction_percent": 100 * (1 - mean_b / mean_a) if mean_a else None,
        "improved_frames": sum(r["delta"] < 0 for r in rows),
        "regressed_frames": [r["frame"] for r in rows if r["delta"] > 0],
        "worst_candidate": max(rows, key=lambda r: r["candidate_mae"]),
        "per_frame": rows,
        "limit": "A 2D comparison. The caller must verify camera alignment and fitting exclusions.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    split = commands.add_parser("split", help="Separate fitting, buffer and holdout frames")
    split.add_argument("--frames", required=True, type=int)
    split.add_argument("--holdout", required=True, action="append", metavar="START:END")
    split.add_argument("--guard", type=int, default=0)
    split.add_argument("--loop", action="store_true")
    compare = commands.add_parser("score", help="Score matched samples or per-frame means")
    compare.add_argument("csv", type=Path)
    compare.add_argument("--plan", type=Path)
    for sub in (split, compare):
        sub.add_argument("--output", type=Path, help="New JSON file, otherwise stdout")
    opts = parser.parse_args()
    try:
        if opts.command == "split":
            result = partition(opts.frames, opts.holdout, opts.guard, opts.loop)
        else:
            plan = read_plan(opts.plan) if opts.plan else None
            with opts.csv.open(encoding="utf-8-sig", newline="") as stream:
                result = score(stream, plan)
        payload = json.dumps(result, indent=2, allow_nan=False)
        if opts.output:
            with opts.output.open("x", encoding="utf-8") as fp:
                print(payload, file=fp)
        else:
            print(payload)
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
