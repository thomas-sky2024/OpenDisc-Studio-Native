"""M4 CD-DA mastering. PCM-only, no encoder or burner. GPL-3.0.
CUE BINARY is signed 16-bit little endian stereo. All offsets are CD sectors
(588 stereo sample frames, 2352 bytes), except source trim positions (samples).
"""
from dataclasses import dataclass, asdict, field
from pathlib import Path
from datetime import datetime, timezone
import array, hashlib, json, os, re, shutil, struct, sys, tempfile, uuid, wave
from core.atomic_json import write_json_atomic

RATE=44100
SAMPLES=588
SECTOR=2352
FPS=75
CAPACITY={74:333000,80:360000}
MIN_PROGRAM=300
CHUNK=SECTOR*512
RECOMMENDATION='Prepare externally: uncompressed PCM WAV, signed 16-bit, 44100 Hz, 2 channels (stereo). Do not upsample a lossy master expecting restored quality.'
class AudioCDError(ValueError): pass

@dataclass
class Track:
    source: str
    title: str=''
    performer: str=''
    isrc: str=''
    start: int=0
    end: int|None=None
    silence_sectors: int=0
    index00_sectors: int=0
    pad: bool=False

@dataclass
class CDProject:
    title: str='Audio CD'
    performer: str=''
    catalog: str=''
    minutes: int=80
    tracks: list[Track]=field(default_factory=list)

@dataclass(frozen=True)
class PCMInfo:
    path: Path
    offset: int
    samples: int
    signature: tuple

def signature(p):
    s=p.stat(); return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def inspect_wav(path):
    """Strict RIFF WAV parser including WAVE_FORMAT_EXTENSIBLE PCM. No decode."""
    p=Path(path).expanduser().resolve(strict=True)
    if not p.is_file(): raise AudioCDError('Not a regular file')
    sig=signature(p); fmt=None; data=None
    with p.open('rb') as f:
        h=f.read(12)
        if len(h)!=12 or h[:4]!=b'RIFF' or h[8:]!=b'WAVE':
            raise AudioCDError('Expected RIFF/WAVE PCM. '+RECOMMENDATION)
        limit=struct.unpack_from('<I',h,4)[0]+8
        if limit!=sig[2]: raise AudioCDError('RIFF length does not match file size')
        while f.tell()<limit:
            h=f.read(8)
            if len(h)!=8: raise AudioCDError('Truncated RIFF chunk header')
            kind,n=struct.unpack('<4sI',h); pos=f.tell(); nxt=pos+n+(n&1)
            if nxt>limit: raise AudioCDError('Truncated RIFF chunk')
            if kind==b'fmt ':
                if fmt is not None or n<16 or n>65536: raise AudioCDError('Invalid/duplicate WAV fmt chunk')
                fmt=f.read(n)
            elif kind==b'data':
                if data is not None: raise AudioCDError('Multiple WAV data chunks not supported')
                data=(pos,n)
            f.seek(nxt)
    if fmt is None or data is None: raise AudioCDError('Missing WAV format or PCM data')
    tag,ch,rate,byte_rate,align,bits=struct.unpack_from('<HHIIHH',fmt)
    if tag==0xfffe:
        if len(fmt)<40 or struct.unpack_from('<H',fmt,16)[0]<22 or 18+struct.unpack_from('<H',fmt,16)[0]>len(fmt): raise AudioCDError('Invalid extensible WAV format')
        valid,mask=struct.unpack_from('<HI',fmt,18)
        if fmt[24:40]!=bytes.fromhex('0100000000001000800000aa00389b71') or valid!=16 or mask not in (0,3):
            raise AudioCDError('Unsupported extensible PCM format/channel layout. '+RECOMMENDATION)
        tag=1
    if (tag,ch,rate,bits,align,byte_rate)!=(1,2,RATE,16,4,RATE*4):
        raise AudioCDError(f'Found format={tag}, {rate} Hz, {bits}-bit, {ch} channels. '+RECOMMENDATION)
    if not data[1] or data[1]%4: raise AudioCDError('PCM data is empty or not stereo sample-aligned')
    if signature(p)!=sig: raise AudioCDError('Source changed while inspecting')
    return PCMInfo(p,data[0],data[1]//4,sig)

def integer(v,name):
    if type(v) is not int or v<0: raise AudioCDError(f'{name} must be a nonnegative integer')
    return v

def text_value(s,name):
    if not isinstance(s,str) or len(s)>160 or any(ord(c)<32 or ord(c)==127 or c=='"' for c in s):
        raise AudioCDError(f'{name}: maximum 160 characters; no quotation marks or control characters')
    return s

def project_dict(p): return {'schema':'opendisc-cdda-1',**asdict(p)}

def save_project(p,path):
    d=project_dict(p)
    for t in d['tracks']: t['source']=str(Path(t['source']).expanduser().resolve())
    write_json_atomic(path,d)

def load_project(path):
    path=Path(path)
    if path.stat().st_size>2*1024*1024: raise AudioCDError('Project JSON too large')
    d=json.loads(path.read_text(encoding='utf-8'))
    if d.pop('schema',None)!='opendisc-cdda-1': raise AudioCDError('Not an M4 Audio CD project')
    tracks=d.pop('tracks')
    if not isinstance(tracks,list) or len(tracks)>99: raise AudioCDError('Invalid track list')
    for t in tracks:
        src=Path(t['source']).expanduser(); t['source']=str((path.resolve().parent/src).resolve())
    return CDProject(**d,tracks=[Track(**t) for t in tracks])

def cdtime(n):
    return f'{n//4500:02d}:{n//75%60:02d}:{n%75:02d}'

def parse_cdtime(s):
    if not re.fullmatch(r'\d{2}:\d{2}:\d{2}',s): raise AudioCDError('Expected MM:SS:FF')
    m,sec,f=map(int,s.split(':'))
    if sec>=60 or f>=75: raise AudioCDError('Invalid CD frame time')
    return m*4500+sec*75+f

def plan(project):
    text_value(project.title,'Album title'); text_value(project.performer,'Album performer')
    if project.catalog and not re.fullmatch(r'[0-9]{13}',project.catalog): raise AudioCDError('CATALOG must contain 13 digits')
    if type(project.minutes) is not int or project.minutes not in CAPACITY: raise AudioCDError('Choose 74 or 80 minute media')
    if not 1<=len(project.tracks)<=99: raise AudioCDError('Audio CD requires 1–99 tracks')
    layout=[]; cursor=0; cache={}; warnings=[]
    for i,t in enumerate(project.tracks,1):
        try:
            text_value(t.title,'Title'); text_value(t.performer,'Performer')
            if t.isrc and not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{3}[0-9]{7}',t.isrc): raise AudioCDError('ISRC must be uppercase CCXXXYYNNNNN (12 characters)')
            if type(t.pad) is not bool: raise AudioCDError('Pad flag must be boolean')
            start=integer(t.start,'Start sample'); gap=integer(t.silence_sectors,'Silence pregap'); index00=integer(t.index00_sectors,'Source INDEX 00')
            if i==1 and (gap or index00): raise AudioCDError('Track 1 uses the recorder’s standard initial pregap; HTOA is not supported')
            if gap and index00: raise AudioCDError('Choose either silent pregap or source INDEX 00, not both')
            key=str(Path(t.source).expanduser().resolve())
            if key not in cache: cache[key]=inspect_wav(key)
            info=cache[key]; end=info.samples if t.end is None else integer(t.end,'End sample')
            if not start<end<=info.samples: raise AudioCDError('Invalid source sample range')
            n=end-start; pad=(-n)%SAMPLES
            if pad and not t.pad: raise AudioCDError(f'{n} samples is not CD-sector aligned (588 sample frames). Adjust range externally or explicitly allow {pad} zero samples at the end.')
            sectors=(n+pad)//SAMPLES
            if n-index00*SAMPLES<MIN_PROGRAM*SAMPLES: raise AudioCDError('At least 4 seconds of real source audio after INDEX 01 required by this profile')
            if pad: warnings.append(f'Track {i:02}: explicit zero padding: {pad} stereo sample frames.')
            row=dict(number=i,source=str(info.path),source_start=start,source_end=end,pad_samples=pad,silence_sectors=gap,index00_sectors=index00,offset=cursor,index00=cursor if gap or index00 else None,index01=cursor+gap+index00,sectors=gap+sectors,info=info)
            cursor+=row['sectors']; layout.append(row)
        except (AudioCDError,OSError,TypeError,ValueError) as e: raise AudioCDError(f'Track {i:02}: {e}') from e
    if cursor>CAPACITY[project.minutes]: raise AudioCDError(f'Program {cdtime(cursor)} exceeds {project.minutes} minute nominal capacity')
    if any(any(ord(c)>127 for c in s) for s in [project.title,project.performer]+[x for t in project.tracks for x in (t.title,t.performer)]): warnings.append('UTF-8 CUE text may not be supported by the burner or physical CD-Text character set; check metadata before burning.')
    return layout,cursor,warnings

def chunks(info,start,end):
    if signature(info.path)!=info.signature: raise AudioCDError(f'Source changed: {info.path}')
    with info.path.open('rb') as f:
        f.seek(info.offset+start*4); remain=(end-start)*4
        while remain:
            b=f.read(min(CHUNK,remain))
            if not b: raise AudioCDError('Truncated source PCM')
            remain-=len(b); yield b
    if signature(info.path)!=info.signature: raise AudioCDError(f'Source changed: {info.path}')

def waveform(path,start=0,end=None,bins=256):
    info=inspect_wav(path); end=info.samples if end is None else end
    if not 0<=start<end<=info.samples or not 1<=bins<=4096: raise AudioCDError('Invalid waveform range')
    # Bound processing per bin; sample all PCM, no signal modification.
    bins=min(bins,end-start); out=[]
    for i in range(bins):
        a=start+(end-start)*i//bins; b=start+(end-start)*(i+1)//bins
        lo=[32767,32767]; hi=[-32768,-32768]
        for raw in chunks(info,a,b):
            data=array.array('h'); data.frombytes(raw)
            if sys.byteorder!='little': data.byteswap()
            for ch in (0,1):
                v=data[ch::2]; lo[ch]=min(lo[ch],min(v)); hi[ch]=max(hi[ch],max(v))
        out.append([lo[0],hi[0],lo[1],hi[1]])
    return out

def cue_text(project,layout,kind):
    lines=[]
    def text(key,value,prefix=''):
        if value: lines.append(f'{prefix}{key} "{value}"')
    if project.catalog: lines.append('CATALOG '+project.catalog)
    text('TITLE',project.title); text('PERFORMER',project.performer)
    lines.append('FILE "Album.'+('bin" BINARY' if kind=='bin' else 'wav" WAVE'))
    for t,r in zip(project.tracks,layout):
        lines.append(f'  TRACK {r["number"]:02} AUDIO'); text('TITLE',t.title,'    '); text('PERFORMER',t.performer,'    ')
        if t.isrc: lines.append('    ISRC '+t.isrc)
        if r['index00'] is not None: lines.append('    INDEX 00 '+cdtime(r['index00']))
        lines.append('    INDEX 01 '+cdtime(r['index01']))
    return '\n'.join(lines)+'\n'

def check_cue(path,kind,rows,total):
    """Parse generated single-file CUE independently; validate ordered offsets."""
    file=[]; tracks=[]; current=None
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if line.startswith('FILE '): file.append(line)
        elif line.startswith('TRACK '):
            m=re.fullmatch(r'TRACK (\d{2}) AUDIO',line)
            if not m: raise AudioCDError('Invalid CUE track')
            current={'number':int(m[1]),'index00':None,'index01':None}; tracks.append(current)
        elif line.startswith('INDEX '):
            m=re.fullmatch(r'INDEX (00|01) (\d{2}:\d{2}:\d{2})',line)
            if not m or current is None or current['index'+m[1]] is not None: raise AudioCDError('Invalid CUE index')
            current['index'+m[1]]=parse_cdtime(m[2])
        elif line.startswith(('TITLE "','PERFORMER "','ISRC ','CATALOG ')): pass
        else: raise AudioCDError('Unexpected CUE instruction')
    expected='FILE "Album.'+('bin" BINARY' if kind=='bin' else 'wav" WAVE')
    if file!=[expected] or tracks!=[{k:r[k] for k in ('number','index00','index01')} for r in rows]: raise AudioCDError('CUE layout mismatch')
    if not tracks or tracks[0]['index01']!=0 or tracks[-1]['index01']>=total: raise AudioCDError('CUE extent mismatch')

def digest_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(CHUNK),b''):h.update(b)
    return h.hexdigest()

def verify_payload(path,kind,rows,total,pcm_hash):
    h=hashlib.sha256()
    if kind=='wav':
        info=inspect_wav(path)
        if info.samples!=total*SAMPLES: raise AudioCDError('WAV sector count mismatch')
        offset=info.offset
    else:
        if path.stat().st_size!=total*SECTOR: raise AudioCDError('BIN sector count mismatch')
        offset=0
    with path.open('rb') as f:
        f.seek(offset)
        for r in rows:
            gap=f.read(r['silence_sectors']*SECTOR) if r['silence_sectors']<=512 else None
            if gap is None:
                for _ in range(r['silence_sectors']):
                    b=f.read(SECTOR)
                    if b!=bytes(SECTOR): raise AudioCDError('Pregap is not silence')
                    h.update(b)
            else:
                if gap!=bytes(r['silence_sectors']*SECTOR): raise AudioCDError('Pregap is not silence')
                h.update(gap)
            remaining=(r['source_end']-r['source_start'])*4; track=hashlib.sha256()
            while remaining:
                b=f.read(min(CHUNK,remaining))
                if not b: raise AudioCDError('Truncated output PCM')
                remaining-=len(b); track.update(b); h.update(b)
            if track.hexdigest()!=r['source_pcm_sha256']: raise AudioCDError('Source PCM checksum mismatch')
            b=f.read(r['pad_samples']*4)
            if b!=bytes(r['pad_samples']*4): raise AudioCDError('Padding mismatch')
            h.update(b)
    if h.hexdigest()!=pcm_hash: raise AudioCDError('Master PCM checksum mismatch')

LIMITS=['No physical burn, CD player or Open Burning Suite import test performed.', 'CD-Text TITLE/PERFORMER, ISRC and CATALOG are CUE instructions; physical subchannel/lead-in writing and encoding depend on burner.', 'No CDTEXTFILE binary packs, HTOA, mixed-mode, pre-emphasis or subchannel images.', 'Nominal program capacity excludes recorder-managed first pregap/lead-in/lead-out; confirm actual media in burner.', 'BINARY audio is little endian; confirm burner interpretation before physical use.', 'Project references original WAV files; does not archive unselected source audio.']

def export(project,output,mode='both',progress=lambda x:None):
    if mode not in ('bin','wav','both'): raise AudioCDError('Choose BIN, WAV or both')
    rows,total,warnings=plan(project); output=Path(output).expanduser().resolve(); output.mkdir(parents=True,exist_ok=True)
    need=total*SECTOR*(2 if mode=='both' else 1)+1024*1024
    if shutil.disk_usage(output).free<need: raise AudioCDError(f'Insufficient storage; need at least {need} bytes')
    stage=Path(tempfile.mkdtemp(prefix='.m4-stage-',dir=output)); final=output/('AudioCD_Master_'+uuid.uuid4().hex)
    kinds=['bin','wav'] if mode=='both' else [mode]
    try:
        # Write one PCM image, then copy it into a WAV container if both requested.
        primary=kinds[0]; payload=stage/('Album.'+primary); whole=hashlib.sha256(); done=0
        with (payload.open('wb') if primary=='bin' else wave.open(str(payload),'wb')) as out:
            if primary=='wav': out.setparams((2,2,RATE,total*SAMPLES,'NONE','not compressed'))
            def write(b):
                nonlocal done
                (out.write if primary=='bin' else out.writeframesraw)(b); whole.update(b); done+=len(b); progress(.55*done/(total*SECTOR))
            for r in rows:
                remain=r['silence_sectors']*SECTOR
                while remain:
                    n=min(CHUNK,remain); write(bytes(n)); remain-=n
                source=hashlib.sha256(); low=32767; high=-32768; full_scale=0
                for b in chunks(r['info'],r['source_start'],r['source_end']):
                    source.update(b); write(b)
                    samples=array.array('h'); samples.frombytes(b)
                    if sys.byteorder!='little': samples.byteswap()
                    low=min(low,min(samples)); high=max(high,max(samples)); full_scale+=samples.count(-32768)+samples.count(32767)
                r['source_pcm_sha256']=source.hexdigest();r['sample_min']=low;r['sample_max']=high;r['full_scale_samples']=full_scale
                if full_scale: warnings.append(f'Track {r["number"]:02}: {full_scale} full-scale individual samples (possible clipping, not proof). No gain change applied.')
                write(bytes(r['pad_samples']*4))
        if mode=='both':
            with wave.open(str(stage/'Album.wav'),'wb') as out,payload.open('rb') as src:
                out.setparams((2,2,RATE,total*SAMPLES,'NONE','not compressed'))
                for b in iter(lambda:src.read(CHUNK),b''): out.writeframesraw(b)
        pcm_hash=whole.hexdigest()
        for i,kind in enumerate(kinds):
            cue=stage/('Album-'+kind+'.cue'); cue.write_text(cue_text(project,rows,kind),encoding='utf-8')
            check_cue(cue,kind,rows,total); verify_payload(stage/('Album.'+kind),kind,rows,total,pcm_hash); progress(.65+.25*(i+1)/len(kinds))
        for r in rows:
            if signature(r['info'].path)!=r['info'].signature: raise AudioCDError('Source changed during mastering')
        reports=stage/'Reports'; reports.mkdir(); save_project(project,reports/'project.cdproj')
        serial=[{k:v for k,v in r.items() if k!='info'} for r in rows]
        instructions='Open Burning Suite: Write / Burn Disc → select Album-bin.cue (preferred if available) and keep Album.bin beside it. Select DAO/SAO, no extra gaps, verify audio tracks and inspect track order, durations, INDEX 00/01, CD-Text and ISRC before burning. WAV/CUE is an alternate interchange master; direct WAV/CUE burning is not verified. Never burn the entire package as a Data CD.\n'
        (reports/'burn-instructions.txt').write_text(instructions,encoding='utf-8')
        report='Audio CD master (scoped checks, not Red Book certification)\n'+f'{len(rows)} tracks; {total} sectors; {cdtime(total)} MM:SS:FF; {total*SECTOR} PCM bytes\nPCM SHA-256: {pcm_hash}\n'
        report+='\n'.join(f'Track {r["number"]:02}: INDEX 01 {cdtime(r["index01"])}; source samples {r["source_start"]}..{r["source_end"]}; pad {r["pad_samples"]}; min/max {r["sample_min"]}/{r["sample_max"]}; full-scale {r["full_scale_samples"]}' for r in rows)+'\nWarnings:\n'+'\n'.join(warnings)+'\nLimits:\n'+'\n'.join(LIMITS)+'\n'
        (reports/'mastering-report.txt').write_text(report,encoding='utf-8')
        files={p.relative_to(stage).as_posix():digest_file(p) for p in sorted(stage.rglob('*')) if p.is_file()}
        manifest={'schema':'opendisc-cdda-master-1','created_utc':datetime.now(timezone.utc).isoformat(),'minutes':project.minutes,'sectors':total,'pcm_sha256':pcm_hash,'kinds':kinds,'tracks':serial,'obs_input':'Album-bin.cue' if 'bin' in kinds else 'Album-wav.cue','warnings':warnings,'limits':LIMITS,'files':files}
        write_json_atomic(reports/'manifest.json',manifest)
        files['Reports/manifest.json']=digest_file(reports/'manifest.json')
        (stage/'SHA256SUMS.txt').write_text(''.join(f'{h}  {name}\n' for name,h in files.items()),encoding='utf-8')
        stage.rename(final); progress(1.0); return final
    finally:
        if stage.exists(): shutil.rmtree(stage)

def verify_master(root):
    root=Path(root).resolve(); manifest=root/'Reports/manifest.json'; m=json.loads(manifest.read_text(encoding='utf-8'))
    if m.get('schema')!='opendisc-cdda-master-1': raise AudioCDError('Not an M4 master')
    total=m['sectors']; rows=m['tracks']; cursor=0
    if type(total) is not int or not 0<total<=360000 or not 1<=len(rows)<=99 or m['kinds'] not in (['bin'],['wav'],['bin','wav']): raise AudioCDError('Invalid master geometry')
    for i,r in enumerate(rows,1):
        n=integer(r['source_end'],'source end')-integer(r['source_start'],'source start'); pad=integer(r['pad_samples'],'pad'); gap=integer(r['silence_sectors'],'gap'); idx=integer(r['index00_sectors'],'index00')
        if n<=0 or pad!=(-n)%SAMPLES or gap and idx or i==1 and (gap or idx) or n-idx*SAMPLES<MIN_PROGRAM*SAMPLES: raise AudioCDError('Invalid track geometry')
        count=gap+(n+pad)//SAMPLES
        if r['number']!=i or r['offset']!=cursor or r['index01']!=cursor+gap+idx or r['index00']!=(cursor if gap or idx else None) or r['sectors']!=count: raise AudioCDError('Invalid track indexes')
        cursor+=count
    if cursor!=total: raise AudioCDError('Track lengths do not match image')
    expected=dict(m['files']); expected['Reports/manifest.json']=digest_file(manifest)
    sums=(root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    if sums!=[f'{h}  {n}' for n,h in expected.items()]: raise AudioCDError('Checksum inventory mismatch')
    for name,h in expected.items():
        p=root/name
        if not p.resolve().is_relative_to(root) or p.is_symlink() or not p.is_file() or digest_file(p)!=h: raise AudioCDError(f'Checksum failed: {name}')
    for kind in m['kinds']:
        if kind not in ('bin','wav'): raise AudioCDError('Unknown master type')
        check_cue(root/('Album-'+kind+'.cue'),kind,m['tracks'],m['sectors']); verify_payload(root/('Album.'+kind),kind,m['tracks'],m['sectors'],m['pcm_sha256'])
    return m
