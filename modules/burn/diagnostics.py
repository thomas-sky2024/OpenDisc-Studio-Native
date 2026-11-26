# Modified 2026-11-25 for local Milestone 1E (GPL-3.0).
"""Read-only hardware facts and streaming checksums; no media mutation."""
import hashlib
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def hardware_report(drive, media):
    result = {'drive': asdict(drive) if drive else None, 'media': asdict(media) if media else None}
    if media is not None:
        result['media']['usable_bytes'] = media.capacity_bytes if media.is_bd and media.present and not media.busy else None
        result['media']['capacity_note'] = 'BD data sectors reported by backend; not proof of physical layer count or BDXL support.'
    return result


def sha256_file(path):
    """Hash an ordinary file, not a device; reject a file changed during hashing."""
    import os
    import stat
    path = Path(path)
    if not path.is_file():
        raise ValueError('Expected an ordinary file, not a device or directory')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError('Expected an ordinary file')
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
        after = os.fstat(stream.fileno())
    current = path.stat()
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if signature(before) != signature(after) or signature(after) != signature(current):
        raise ValueError('File changed while hashing')
    return digest.hexdigest()
