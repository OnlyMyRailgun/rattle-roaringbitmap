#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Check Portable Format by exchanging bytes and comparing every unsigned key."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


def fixtures():
    # Each case lists (high key, sorted lows) and the expected run flags
    # after optimization. Avoid ties in the choice of container encoding.
    sparse = (0, [0, 63, 64, 65535])
    dense = (0x8000, range(0, 8194, 2))
    run = (0xffff, range(65500, 65536))
    yield "empty", [], 0
    yield "array-4096", [(0, range(0, 65536, 16))], 0
    yield "bitmap-4097", [dense], 0
    yield "full", [(0xffff, range(65536))], 1
    # In the run format, offsets first appear at four containers.
    yield "mixed-3", [sparse, dense, run], 0b100
    two_runs = (1, [*range(0, 65), *range(127, 333)])
    yield "mixed-4", [sparse, two_runs, dense, run], 0b1010
    yield "flags-9", [(i, [i]) for i in range(8)] + [run], 0x100


def pack(values):
    return struct.pack(f"<{len(values)}I", *values)


def check_header(path, groups, flags):
    count = len(groups)
    if flags:
        prefix = struct.pack("<I", 12347 | ((count - 1) << 16))
        prefix += flags.to_bytes((count + 7) // 8, "little")
    else:
        prefix = struct.pack("<II", 12346, count)
    for key, lows in groups:
        prefix += struct.pack("<HH", key, len(lows) - 1)
    # Sequential readers can skip the offset table. Check every position
    # independently so a bad offset cannot hide behind a correct round trip.
    offsets = not flags or count >= 4
    size = len(prefix) + (count * 4 if offsets else 0)
    for i, (_, lows) in enumerate(groups):
        if offsets:
            prefix += struct.pack("<I", size)
        if flags & (1 << i):
            runs = 1 + sum(y != x + 1 for x, y in zip(lows, lows[1:]))
            size += 2 + 4 * runs
        else:
            size += min(len(lows) * 2, 8192)
    data = path.read_bytes()
    if not data.startswith(prefix) or len(data) != size:
        raise ValueError(f"{path.name}: unexpected Portable Format header or length")


def check(build, jar, executable, work):
    drivers = {
        "C": [build / "croaring"],
        "Rust": [build / "target/debug/roaring-rs"],
        "Java": ["java", "-cp", f"{build}:{jar}", "Portable"],
    }
    if executable != "--reference-only":
        drivers["Rattle"] = [executable]

    def decode(name, path, expected):
        decoded = work / f"{path.name}-to-{name}.u32"
        subprocess.run([*drivers[name], "decode", path, decoded], check=True)
        if decoded.read_bytes() != expected:
            raise ValueError(f"{path.name} -> {name}: decoded members differ")

    # Use the Java loops in RoaringFormatSpec/testdata/README.md. The second
    # loop inserts 3*k for k in [100000, 200000).
    expected = pack([*range(0, 100000, 1000), *range(300000, 600000, 3),
                     *range(700000, 800000)])
    source = work / "official.u32"
    source.write_bytes(expected)
    for mode, filename in (("encode", "bitmapwithoutruns.bin"), ("optimize", "bitmapwithruns.bin")):
        path = build / filename
        for reader in drivers:
            decode(reader, path, expected)
        if "Rattle" in drivers:
            generated = work / filename
            subprocess.run([*drivers["Rattle"], mode, source, generated], check=True)
            if generated.read_bytes() != path.read_bytes():
                raise ValueError(f"Rattle {mode} differs from the official Java fixture {filename}")
    print(f"Both RoaringFormatSpec fixtures passed in {', '.join(drivers)}", flush=True)

    exchanges = 0
    for label, groups, optimized in fixtures():
        expected = pack([(key << 16) | low for key, lows in groups for low in lows])
        raw = work / f"{label}.u32"
        raw.write_bytes(expected)
        for mode, flags in [("encode", 0), ("optimize", optimized)]:
            for writer, cmd in drivers.items():
                path = work / f"{label}-{mode}-{writer}.bin"
                subprocess.run([*cmd, mode, raw, path], check=True)
                check_header(path, groups, flags)
                for reader in drivers:
                    if reader == writer:
                        continue
                    if "Rattle" in drivers and "Rattle" not in (writer, reader):
                        continue
                    decode(reader, path, expected)
                    exchanges += 1
    print(f"{exchanges} cross-language Portable Format exchanges passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(directory))
