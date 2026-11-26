# Modified 2026-11-25 for local Milestone 1B (GPL-3.0).
"""Independent, atomic project recovery snapshots; no Qt or optical drive required."""
import errno
import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from core.atomic_json import write_json_atomic
from core.disc_model import DiscProject, is_disc_graph_data
from core.media_paths import resolve_project_paths


@dataclass(frozen=True)
class RecoveryRecord:
    path: Path
    source: str | None
    saved_at: str
    project: DiscProject


def read_record(path: Path) -> RecoveryRecord:
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or data.get("recovery_schema") != 1:
        raise ValueError("Unsupported recovery format")
    source, base, timestamp = data.get("source"), data["base"], data["saved_at"]
    if source is not None and not isinstance(source, str):
        raise ValueError("Invalid source path")
    if not isinstance(base, str) or not os.path.isabs(base):
        raise ValueError("Invalid recovery base path")
    datetime.fromisoformat(timestamp)
    payload = data["project"]
    if not isinstance(payload, dict) or not is_disc_graph_data(payload):
        raise ValueError("Invalid project format")
    project = DiscProject.from_dict(payload)
    resolve_project_paths(project, base)
    return RecoveryRecord(path, source, timestamp, project)


class RecoverySession:
    """One snapshot per session, with an OS-held lock released even on process death.

    Locks are separate from atomically replaced JSON files. Empty lock files may
    remain; never unlink them while another process might be opening them.
    """
    def __init__(self, directory, path=None):
        self.directory = Path(directory)
        self.path = Path(path) if path is not None else self.directory / (uuid.uuid4().hex + ".json")
        self._lock = None

    def acquire(self) -> bool:
        if self._lock is not None:
            return True
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        stream = self.path.with_suffix(".lock").open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                # Windows byte-range locks may cover a byte beyond EOF.
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            stream.close()
            if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                return False
            raise
        self._lock = stream
        return True

    def release(self):
        if self._lock is not None:
            self._lock.close()
            self._lock = None

    def save(self, project: DiscProject, source=None):
        if not self.acquire():
            raise OSError("Recovery session is already in use")
        source = os.path.abspath(source) if source else None
        # In-memory media paths are normally absolute. If a relative path exists,
        # use its original project directory (or the working directory), not recovery/.
        base = source or os.path.abspath("untitled.bdproj")
        write_json_atomic(self.path, {
            "recovery_schema": 1,
            "source": source,
            "base": base,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "project": project.to_dict(),
        })

    def clear(self):
        """Remove only this session's snapshot; never remove the original project."""
        if self._lock is not None:
            self.path.unlink(missing_ok=True)

    def finish(self):
        """Clean close/save/discard; release lock even if deletion fails."""
        try:
            self.clear()
        finally:
            self.release()


def scan_recoveries(directory):
    """Return (available snapshots newest first, unreadable snapshot paths).

    Active sessions are skipped. Re-acquire and re-read before restoring, as a
    different process may claim a record after this scan.
    """
    directory = Path(directory)
    available, unreadable = [], []
    for path in directory.glob("*.json"):
        session = RecoverySession(directory, path)
        try:
            if not session.acquire():
                continue
            if path.exists():
                available.append(read_record(path))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            unreadable.append(path)
        finally:
            session.release()
    return sorted(available, key=lambda record: record.saved_at, reverse=True), unreadable
