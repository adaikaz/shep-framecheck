"""Detect timestamp gaps in a local video with a known fixed frame rate."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys


def rate(value):
    try:
        fps = Fraction(value)
        if 0 < fps <= 1000:
            return fps
    except (ValueError, ZeroDivisionError):
        pass
    raise argparse.ArgumentTypeError("Expected fps in (0, 1000], e.g. 30000/1001")


def analyze(lines, fps):
    previous = None
    count = gaps = missing = resets = unknown = 0
    examples = []
    for line in lines:
        raw = line.split(",", 1)[0].strip()
        if not raw:
            continue
        if raw == "N/A":
            unknown += 1
            previous = None
            continue
        current = Fraction(raw)
        count += 1
        if previous is not None:
            delta = current - previous
            steps = delta * fps
            if delta <= 0:
                resets += 1
            elif steps >= Fraction(3, 2):
                skipped = int(steps + Fraction(1, 2)) - 1
                gaps += 1
                missing += skipped
                if len(examples) < 20:
                    examples.append(dict(after_s=float(previous),
                                         gap_s=float(delta), estimated_missing=skipped))
        previous = current
    if count < 2:
        raise ValueError("Need at least two timestamped frames")
    return dict(fps=str(fps), timestamped_frames=count, unknown_timestamps=unknown,
                non_increasing=resets, gaps=gaps, estimated_missing=missing,
                first_gaps=examples)


def scan(path, fps):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Expected a regular file")
    command = ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
               "-select_streams", "v:0", "-show_entries",
               "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(path)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as proc:
        try:
            result = analyze(proc.stdout, fps)
        except BaseException:
            proc.kill()
            raise
        if proc.wait():
            raise ValueError("ffprobe failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--fps", required=True, type=rate, help="Expected fixed frame rate")
    args = parser.parse_args()
    try:
        result = scan(args.video, args.fps)
    except (OSError, ValueError, ZeroDivisionError) as error:
        print(f"framecheck: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(any(result[k] for k in ("unknown_timestamps", "non_increasing", "gaps")))


if __name__ == "__main__":
    sys.exit(main())
