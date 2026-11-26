#!/usr/bin/env python3
"""Compare empty native/Qt workspace launch and peak RSS, and waveform task latency.

Readiness is a workspace callback, not a measured display scanout/first paint.
Native initial RSS excludes the on-demand Python backend. No physical drives.
"""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path); parser.add_argument('--report', type=Path, required=True); parser.add_argument('--runs', type=int, default=3)
    args = parser.parse_args(); app = args.app.resolve()
    env = dict(os.environ, OPENBDAUTH_FAKE_BURNER='1', PYTHONPATH=str(ROOT))
    env.pop('QT_QPA_PLATFORM', None)
    env.pop('OPENDISC_BACKEND', None); env.pop('OPENDISC_PYTHON', None)
    records = {'native': [], 'qt_reference': [], 'waveform_native': [], 'waveform_s': []}
    with tempfile.TemporaryDirectory(prefix='opendisc-benchmark-') as folder:
        temp = Path(folder)
        for kind in ('native', 'qt_reference'):
            for index in range(args.runs):
                report = temp / f'{kind}-{index}.json'
                if kind == 'native':
                    command = [str(app / 'Contents/MacOS/OpenDiscNative')]
                    runenv = dict(env, OPENDISC_BENCHMARK_REPORT=str(report), OPENDISC_BENCHMARK_QUIT='1')
                else:
                    code = '''import json,os,resource,sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from gui.studio.main_window import StudioWindow
app=QApplication([]); window=StudioWindow(persist_layout=False); window.show()
def ready():
 open(sys.argv[1],'x').write(json.dumps({'phase':'workspace appeared','peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
 app.quit()
QTimer.singleShot(0,ready); app.exec()
'''
                    command = [sys.executable, '-c', code, str(report)]; runenv = env
                started = time.perf_counter()
                with (temp / f'{kind}-{index}.log').open('w') as log:
                    process = subprocess.Popen(command, cwd=ROOT, env=runenv, stdout=log, stderr=subprocess.STDOUT)
                    while not report.exists() and process.poll() is None and time.perf_counter()-started < 20: time.sleep(0.01)
                    elapsed = time.perf_counter()-started
                    if not report.exists():
                        process.terminate(); process.wait(timeout=10)
                        raise RuntimeError((temp / f'{kind}-{index}.log').read_text())
                    process.wait(timeout=10)
                result = json.loads(report.read_text()); result['startup_seconds'] = elapsed; records[kind].append(result)
        source = temp / 'waveform.wav'
        with wave.open(str(source), 'wb') as out:
            out.setparams((2,2,44100,3000*588,'NONE','not compressed')); out.writeframes(b'\x01\x00\xff\xff' * 3000*588)
        for kind, command in [('waveform_native', [str(app / 'Contents/MacOS/StudioNativeCLI'), 'pcm-info', str(source)]),
                              ('waveform_s', [sys.executable, '-c', 'from modules.audio_cd import waveform;import sys;waveform(sys.argv[1],bins=512)', str(source)])]:
            for _ in range(args.runs):
                begin = time.perf_counter(); subprocess.run(command, cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL)
                records[kind].append(time.perf_counter()-begin)
    summary = {k: dict(median_startup_seconds=statistics.median(x['startup_seconds'] for x in records[k]), median_peak_rss_mib=statistics.median(x['peak_rss_bytes'] for x in records[k])/1024**2) for k in ('native','qt_reference')}
    summary.update({k: dict(median_task_seconds=statistics.median(records[k])) for k in ('waveform_native','waveform_s')})
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(dict(method=__doc__, runs=args.runs, summary=summary, records=records), indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__': main()
