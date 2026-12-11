#!/usr/bin/env python3
"""Shared standard-library types, strict JSON, immutable outputs and verified paths."""
import csv
import hashlib
import io
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(obj, fields):
    fields = fields.split() if isinstance(fields, str) else fields
    require(isinstance(obj, dict) and set(obj) == set(fields), "unexpected or missing object fields")
    return obj


def loads(raw):
    def pairs(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate JSON key")
            obj[key] = value
        return obj

    def finite(value):
        number = float(value)
        require(math.isfinite(number), "nonfinite JSON value")
        return number

    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite, parse_constant=finite)


def load(path):
    return loads(Path(path).read_bytes())


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def inside(base, relative):
    base = Path(base).resolve()
    relative = Path(relative)
    require(not relative.is_absolute() and relative.parts and ".." not in relative.parts, "invalid relative artifact path")
    result = (base / relative).resolve()
    require(base in result.parents, "artifact escapes root")
    return result


def exclusive(path, data):
    """Atomically install a complete new file without overwriting a concurrent writer."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(name, path)
        finally:
            name.unlink(missing_ok=True)


def write_json(path, obj):
    exclusive(path, canon(obj) + b"\n")


def write_csv(path, rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    exclusive(path, stream.getvalue().encode("utf-8"))


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)), "invalid CSV headers")
        rows = list(reader)
        require(all(None not in row and None not in row.values() for row in rows), "invalid CSV width")
        return rows


def wilson(k, n):
    require(type(k) is int and type(n) is int and 0 <= k <= n, "invalid binomial counts")
    if not n:
        return None, None
    p = k / n
    z = 1.96
    denom = 1 + z*z/n
    center = (p + z*z/(2*n))/denom
    radius = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/denom
    return (0.0 if k == 0 else max(0.0, center-radius),
            1.0 if k == n else min(1.0, center+radius))
