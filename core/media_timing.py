"""Read container presentation timestamps before destructive timeline demuxing. GPL-3.0."""
from fractions import Fraction
from pathlib import Path
import subprocess


def check_container_cadence(path, video, ffprobe):
    """Require a uniform presentation grid, allowing one container tick of rounding.

    r_frame_rate/avg_frame_rate are summaries, not proof of CFR. Inspect every
    packet, sorting PTS to account for B-frame decode reordering. No frame is
    decoded, retimed or encoded here.
    """
    name=Path(path).name
    try:
        rate=Fraction(video.get('r_frame_rate') or '0')
        if rate <= 0: rate=Fraction(video.get('avg_frame_rate') or '0')
        time_base=Fraction(video.get('time_base') or '0')
        if rate <= 0 or time_base <= 0: raise ValueError()
        period=1/(rate*time_base)
        if period < 2: raise ValueError()
    except (ValueError,TypeError,ZeroDivisionError):
        raise ValueError(f'{name}: video timing cannot be verified; prepare a constant-frame-rate master externally.') from None
    try:
        result=subprocess.run([ffprobe,'-v','error','-select_streams',str(video['index']),
            '-show_packets','-show_entries','packet=pts','-of','compact=p=0:nk=0',str(path)],
            check=True,capture_output=True,text=True,timeout=180)
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as error:
        raise ValueError(f'{name}: full video timestamp inspection failed; no streams were imported.') from error
    timestamps=[]
    for line in result.stdout.splitlines():
        if not line.strip(): continue
        fields=dict(field.split('=',1) for field in line.split('|') if '=' in field)
        try: timestamps.append(int(fields['pts']))
        except (KeyError,ValueError):
            raise ValueError(f'{name}: missing video presentation timestamps; prepare aligned CFR streams externally.') from None
    if len(timestamps)<2:
        raise ValueError(f'{name}: too few timestamps to verify constant frame rate.')
    timestamps.sort()
    first=timestamps[0]
    for index,pts in enumerate(timestamps):
        # Integer arithmetic avoids accumulating floating point timing error.
        if abs((pts-first)*period.denominator-index*period.numerator)>period.denominator:
            problem='duplicate' if index and pts==timestamps[index-1] else 'irregular'
            raise ValueError(f'{name}: {problem} video presentation timestamps at frame {index+1}; '
                f'expected a constant {float(rate):.6f} fps timeline. Stream copy would discard this timing; '
                'prepare a CFR master externally. No transcoding performed.')
    return len(timestamps)
