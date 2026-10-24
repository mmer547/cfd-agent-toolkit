"""Preview or write a separate metre STL using only Python's standard library."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def bounds(vertices):
    low = [min(v[i] for v in vertices) for i in range(3)]
    high = [max(v[i] for v in vertices) for i in range(3)]
    return {"min": low, "max": high, "extents": [b-a for a, b in zip(low, high)]}


def transform(data, factor):
    before, after = [], []

    def scaled(values):
        if not all(math.isfinite(v) for v in values):
            raise ValueError("non-finite STL coordinate")
        before.append(values)
        return tuple(v * factor for v in values)

    binary = len(data) >= 84 and 84 + 50 * struct.unpack_from("<I", data, 80)[0] == len(data)
    if binary:
        result = bytearray(data)
        for start in range(84, len(data), 50):
            for offset in (12, 24, 36):
                pos = start + offset
                struct.pack_into("<3f", result, pos, *scaled(struct.unpack_from("<3f", data, pos)))
                after.append(struct.unpack_from("<3f", result, pos))
        result = bytes(result)
    else:
        pattern = rb"(?im)^([ \t]*vertex[ \t]+)([^\r\n]*)(\r?\n|$)"

        def replace(match):
            fields = match[2].split()
            if len(fields) != 3:
                raise ValueError("ASCII vertex must contain three coordinates")
            values = scaled(tuple(float(v) for v in fields))
            encoded = [format(v, ".17g").encode("ascii") for v in values]
            after.append(tuple(float(v) for v in encoded))
            return match[1] + b" ".join(encoded) + match[3]

        result = re.sub(pattern, replace, data)
        facets = len(re.findall(rb"(?im)^[ \t]*facet[ \t]+normal\b", data))
        ends = len(re.findall(rb"(?im)^[ \t]*endfacet[ \t]*\r?$", data))
        if facets != ends or len(before) != facets * 3:
            raise ValueError("incomplete ASCII STL facets")
    if not before or len(before) % 3:
        raise ValueError("STL contains no complete triangles")
    return result, {"format": "binary" if binary else "ascii", "triangles": len(before)//3,
                    "source_bounds": bounds(before), "output_bounds": bounds(after)}


def normalize(workspace, source, destination, units, write=False):
    workspace = Path(workspace).resolve(strict=True)

    def inside(path):
        resolved = (workspace / Path(path)).resolve()
        if not resolved.is_relative_to(workspace):
            raise ValueError("all paths must remain inside the workspace")
        return resolved

    source, destination = inside(source), inside(destination)
    source_meta = inside(str(source) + ".units.json")
    destination_meta = inside(str(destination) + ".units.json")
    if units not in ("mm", "m"):
        raise ValueError("source units must be mm or m")
    if source == destination:
        raise ValueError("in-place conversion is forbidden")
    if source.suffix.lower() != ".stl" or destination.suffix.lower() != ".stl":
        raise ValueError("input and output must use .stl extensions")
    if destination.exists() or destination_meta.exists():
        raise ValueError("output or provenance already exists; choose a new destination")
    data = source.read_bytes()
    if source_meta.exists():
        previous = json.loads(source_meta.read_text(encoding="utf-8"))
        if not isinstance(previous, dict) or previous.get("output_sha256") != sha256(data):
            raise ValueError("source provenance does not match the STL")
        if previous.get("output_units") != units:
            raise ValueError("declared source units conflict with provenance; possible double scaling")
    factor = 0.001 if units == "mm" else 1.0
    converted, metrics = transform(data, factor)
    report = {"schema_version": 1, "source": str(source), "output": str(destination),
              "source_units": units, "output_units": "m", "factor": factor,
              "source_sha256": sha256(data), "output_sha256": sha256(converted),
              "provenance": str(destination_meta), **metrics}
    if write:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(converted)
        with destination_meta.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    return {**report, "written": write}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--source-units", choices=("mm", "m"), required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = normalize(args.workspace, args.input, args.output, args.source_units, args.write)
    except (OSError, ValueError, OverflowError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
