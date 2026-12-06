"""Bounded persistent font/fit measurements; optional cache failure is harmless."""

import atexit, hashlib, json, math
from pathlib import Path
from artifact_io import digest, sha, atomic_json
from functools import lru_cache

_location = None
_bank = None
_dirty = False
_hits = 0
_misses = 0
_enabled = False


def enable():
    global _enabled
    _load()
    _enabled = True


@lru_cache(maxsize=64)
def font_sha(path, stamp, size):
    return sha(path)


@lru_cache(maxsize=1)
def engine_sha():
    root = Path(__file__).parent
    return hashlib.sha256(
        (root / "typefit.py").read_bytes() + (root / "textmetrics.py").read_bytes()
    ).hexdigest()


def _path():
    from state_paths import state_path

    return state_path("font-metrics-v1.json")


def key(kind, values, path, face_index):
    if not path:
        return None
    stat = Path(path).stat()
    identity = [kind, values, font_sha(path, stat.st_mtime_ns, stat.st_size), face_index, engine_sha()]
    return digest(identity)


def _load():
    """Never read or flush a previous workspace's measurements into this one."""
    global _location, _bank, _hits, _misses, _dirty, _enabled
    path = _path()
    if path == _location and _bank is not None:
        return
    flush()
    _location = path
    _hits = _misses = 0
    _enabled = _dirty = False
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError):
        data = {}
    _bank = data if isinstance(data, dict) else {}


def get(k, *, decode=None):
    global _hits, _misses
    _load()
    record = _bank.get(k)
    if record is not None:
        try:
            if decode is not None:
                result = decode(record)
            elif type(record) in (float, int) and math.isfinite(record):
                result = record
            else:
                raise ValueError("invalid text advance")
        except (KeyError, ValueError, TypeError, OverflowError):
            _bank.pop(k, None)
        else:
            _hits += 1
            return result
    _misses += 1
    return None


def put(k, value):
    global _dirty
    if not k:
        return
    _load()
    _bank[k] = value
    _dirty = True
    while len(_bank) > 4096:
        _bank.pop(next(iter(_bank)))


def stats():
    _load()
    return dict(hits=_hits, misses=_misses, entries=len(_bank))


@atexit.register
def flush():
    global _dirty
    if _enabled and _dirty:
        try:
            atomic_json(_location, _bank, ensure_ascii=False, separators=(",", ":"))
            _dirty = False
        except OSError:
            pass
