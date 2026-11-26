# Modified 2026-11-25 for local Milestone 1 (GPL-3.0).
"""Save project JSON without truncating the last successful save."""

import json
import os
import stat
import tempfile


def write_json_atomic(filepath, data):
    """Write and flush a sibling temporary file before replacing the target.

    Follow an existing symlink as ordinary open() did. Keep the existing mode
    when replacing a file. The temporary file is removed on ordinary failures.
    This protects against partial writes; it is not an autosave or a guarantee
    against storage failure or power loss.
    """
    target = os.path.realpath(os.fspath(filepath))
    directory = os.path.dirname(target)
    try:
        mode = stat.S_IMODE(os.stat(target).st_mode)
    except FileNotFoundError:
        mode = None
    fd, temporary = tempfile.mkstemp(prefix=".openbdauth-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.flush()
            if mode is not None:
                os.chmod(temporary, mode)
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
