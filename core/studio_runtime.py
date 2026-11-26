"""M5 runtime diagnostics and bounded, non-authoritative preview cache."""
from collections import OrderedDict
from copy import deepcopy
from pathlib import Path
import os, platform, struct, sys, threading


def file_identity(path):
    p = Path(path).resolve(strict=True)
    s = p.stat()
    if not p.is_file():
        raise ValueError('Preview source is not a regular file')
    return (str(p), s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


class PreviewCache:
    """Session-only LRU, keyed by source identity and preview parameters.

    Never use this for export or compliance decisions. No disk writes.
    """
    def __init__(self, max_entries=16):
        self.max_entries = max(0, min(64, int(max_entries)))
        self._data = OrderedDict()
        self._lock = threading.RLock()
        self._generation = 0

    def clear(self):
        with self._lock:
            self._generation += 1
            self._data.clear()

    def get_or_compute(self, path, params, compute):
        before = file_identity(path)
        key = (before, tuple(params))
        with self._lock:
            generation = self._generation
            if key in self._data:
                self._data.move_to_end(key)
                return deepcopy(self._data[key])
        result = compute()
        if file_identity(path) != before:
            raise ValueError('Preview source changed while reading; retry.')
        with self._lock:
            if self.max_entries and generation == self._generation:
                self._data[key] = deepcopy(result)
                self._data.move_to_end(key)
                while len(self._data) > self.max_entries:
                    self._data.popitem(last=False)
        return result


PREVIEWS = PreviewCache()


def binary_architectures(path):
    """Inspect Mach-O headers, without running the binary. Not a signature check."""
    names = {0x0100000c: 'arm64', 0x01000007: 'x86_64', 7: 'i386', 12: 'arm'}
    with open(path, 'rb') as f:
        header = f.read(8)
        if len(header) != 8:
            return []
        magic = header[:4]
        thin = {b'\xce\xfa\xed\xfe':'<', b'\xcf\xfa\xed\xfe':'<', b'\xfe\xed\xfa\xce':'>', b'\xfe\xed\xfa\xcf':'>'}
        fat = {b'\xca\xfe\xba\xbe':('>',20),b'\xbe\xba\xfe\xca':('<',20),b'\xca\xfe\xba\xbf':('>',32),b'\xbf\xba\xfe\xca':('<',32)}
        if magic in thin:
            cpu = struct.unpack(thin[magic]+'I',header[4:])[0]
            return [names.get(cpu, hex(cpu))]
        if magic not in fat:
            return []
        endian, size = fat[magic]
        count = struct.unpack(endian+'I',header[4:])[0]
        if not 1 <= count <= 64:
            return []
        result = []
        for _ in range(count):
            entry = f.read(size)
            if len(entry) != size:
                return []
            cpu = struct.unpack(endian+'I',entry[:4])[0]
            result.append(names.get(cpu, hex(cpu)))
        return sorted(set(result))


def runtime_report():
    from modules.external_tools import REQUIRED, find_tool
    lines = [f'OS: {platform.platform()}', f'Process architecture: {platform.machine()}',
             f'Python: {sys.version.split()[0]}', f'Interpreter: {sys.executable}',
             f'Logical CPU count: {os.cpu_count()}', 'Architecture is the running process, not necessarily physical CPU.']
    for tool in REQUIRED:
        path = find_tool(tool)
        if not path:
            lines.append(f'{tool}: MISSING'); continue
        try:
            arch = binary_architectures(path) if sys.platform == 'darwin' else []
            status = ('native slice present' if platform.machine() in arch else 'native slice not detected') if arch else 'architecture unverified'
            lines.append(f'{tool}: {path} | {", ".join(arch) or "unknown"} | {status}')
        except OSError as e:
            lines.append(f'{tool}: {path} | {e}')
    return '\n'.join(lines)


def preview_waveform(path, start, end, bins, *, enabled=True):
    from modules.audio_cd import waveform
    compute = lambda: waveform(path, start, end, bins)
    if not enabled:
        return compute()
    return PREVIEWS.get_or_compute(path, ('waveform-v1',start,end,bins), compute)
