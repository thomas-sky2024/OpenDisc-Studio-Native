#!/usr/bin/env python3
"""Isolated local CLI job, signal-safe cleanup through existing Python finally blocks.

The native bridge sends cancellation to this job's private process group, including
FFmpeg/Chromium children. No shell, network protocol or MCP server is involved.
"""
import errno
import os
from pathlib import Path
import runpy
import signal
import sys


class JobCancelled(BaseException):
    pass


def main():
    argv = sys.argv[1:]
    # Frozen backend implements this one trusted Python entry point rather than
    # exposing a general interpreter. Engine retains the source CLI argv shape.
    if getattr(sys, 'frozen', False) and argv and Path(argv[0]).name == 'native_job.py':
        argv = argv[1:]
    if len(argv) < 2:
        raise ValueError('Expected readiness file and local tool script')
    readiness, script, *arguments = argv
    root = Path(os.environ.get('OPENDISC_BACKEND') or (Path(sys.executable).resolve().parents[1] if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1])).resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    tool = Path(script).resolve(strict=True)
    allowed = {'native_bridge.py', 'runtime_diagnostics.py', 'inspect_media.py', 'script_menu.py', 'master_disc.py', 'audio_cd_master.py'}
    if tool.parent != root / 'tools' or tool.name not in allowed:
        raise ValueError('Unsupported native job tool')
    try:
        os.setsid()
    except OSError as error:
        if error.errno != errno.EPERM or os.getpgrp() != os.getpid():
            raise

    def cancel(_signum, _frame):
        # Repeated TERM must not interrupt cleanup already in progress.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        raise JobCancelled()

    signal.signal(signal.SIGTERM, cancel); signal.signal(signal.SIGINT, cancel)
    Path(readiness).write_text(str(os.getpid()), encoding='ascii')
    sys.argv = [str(tool), *arguments]
    try:
        runpy.run_path(str(tool), run_name='__main__')
    except JobCancelled:
        print('Job cancelled; active staging cleanup attempted.', file=sys.stderr)
        return 130
    return 0


if __name__ == '__main__':
    sys.exit(main())
