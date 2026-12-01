"""M3: staged, non-destructive disc mastering and independent burner handoff (GPL-3.0).
No physical drive calls. No transcoding of main A/V. Checks are scoped, not BDA certification.
"""
from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy
import hashlib, json, os, re, shutil, tempfile, uuid, stat, struct, subprocess, sys
from modules.iso_tools import sanitize_volume_label, create_udf_iso
from modules.burn.iso_info import BD25_BYTES, BD50_BYTES

CAPACITIES = {'CD-700': 700*1024**2, 'DVD-5': 4_700_000_000, 'DVD-9': 8_500_000_000,
              'BD-25': BD25_BYTES, 'BD-50': BD50_BYTES, 'BDXL-100': 100_000_000_000,
              'BDXL-128': 128_000_000_000, 'Custom / no limit': None}
FORMATS = ('iso', 'folder', 'package')
LIMITS = ['Not a BDA certification; no full bitstream or decoder conformance test.',
          'Open Burning Suite import and physical playback/write have not been verified.',
          'Main media uses the existing mux engine; no full elementary-stream identity test.',
          'Project snapshot references source media; original media is not included.',
          'UDF readback compares listed files, not every filesystem descriptor, extra directory or playback behavior.',
          'For ISO9660/Joliet and MVC ISO, only scoped header checks are performed; full readback is not implemented.']

class MasterError(RuntimeError): pass

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(4*1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def tree_files(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir(): raise MasterError(f'Not a regular directory: {root}')
    def fail(e): raise e
    for base, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        for name in sorted(dirs + files):
            p = Path(base)/name
            if p.is_symlink() or not (p.is_file() or p.is_dir()): raise MasterError(f'Symlink or special file: {p}')
        dirs.sort()
        for name in sorted(files): yield Path(base)/name

def inventory(root):
    root = Path(root)
    return {p.relative_to(root).as_posix(): {'bytes':p.stat().st_size, 'sha256':sha256(p)} for p in tree_files(root)}

def validate_capacity(size, limit):
    if limit is not None and size > limit: raise MasterError(f'Output {size:,} bytes exceeds selected capacity {limit:,} bytes.')

def require_space(root, minimum):
    if shutil.disk_usage(root).free < minimum: raise MasterError(f'Insufficient free storage: need at least {minimum:,} bytes (estimate).')

def check_bdmv(root, navigation=True):
    from modules.bdsim.disc import load_disc
    root = Path(root); b = root/'BDMV'
    for name, magic in [('index.bdmv',b'INDX'),('MovieObject.bdmv',b'MOBJ')]:
        p=b/name
        if not p.is_file() or p.stat().st_size < 8 or p.read_bytes()[:4]!=magic: raise MasterError(f'Missing/invalid {name}')
    disc=load_disc(str(root))
    if disc.read_problems: raise MasterError('; '.join(disc.read_problems))
    if not disc.playlists: raise MasterError('No readable playlists')
    clips=set()
    for pl in disc.playlists.values():
        if not pl.items: raise MasterError('Empty playlist')
        for it in pl.items:
            if it.out_time <= it.in_time: raise MasterError('Invalid PlayItem time range')
            clips.add(it.clip)
        for sp in pl.subpaths: clips.update(sp.clips)
        for mark in pl.marks:
            if not 0 <= mark.item_ref < len(pl.items): raise MasterError('Invalid chapter PlayItem reference')
    for clip in clips:
        if not re.fullmatch(r'\d{5}',clip): raise MasterError(f'Invalid clip ID: {clip}')
        clpi=b/'CLIPINF'/f'{clip}.clpi'; stream=b/'STREAM'/f'{clip}.m2ts'
        if not clpi.is_file() or clpi.stat().st_size < 8 or clpi.read_bytes()[:4]!=b'HDMV': raise MasterError(f'Missing/invalid CLPI: {clip}')
        if not stream.is_file() or stream.stat().st_size < 192 or stream.stat().st_size % 192: raise MasterError(f'Missing/unaligned M2TS: {clip}')
        with stream.open('rb') as f: sample=f.read(192*8)
        if any(sample[i+4]!=0x47 for i in range(0,len(sample),192)): raise MasterError(f'Invalid M2TS sync: {clip}')
    findings=[]
    if navigation:
        from modules.bdsim.explore import explore
        report=explore(disc,tv_3d=False)
        findings=[{'level':x.level,'text':x.text} for x in report.findings]
        if report.truncated: findings.append({'level':'warnung','text':'Navigation exploration truncated.'})
    return {'playlists':len(disc.playlists),'referenced_clips':len(clips),'navigation':findings,
            'navigation_errors':sum(x['level']=='fehler' for x in findings)}

def inspect_udf(path, require_bdmv=False):
    from modules.udf250_writer import crc16
    from modules.burn.iso_info import read_iso_info
    path=Path(path); size=path.stat().st_size
    if size < 257*2048 or size%2048: raise MasterError('ISO is empty, too short or not sector-aligned')
    def descriptor(f, sector, expected=None):
        if sector<0 or (sector+1)*2048>size: raise MasterError('UDF descriptor outside image')
        f.seek(sector*2048); d=f.read(2048)
        tag,ver,checksum,res,serial,crc,length,location=struct.unpack_from('<HHBBHHHI',d)
        if expected is not None and tag!=expected: raise MasterError('Unexpected UDF descriptor')
        if location!=sector or (sum(d[:4])+sum(d[5:16]))%256!=checksum or length>2032 or crc16(d[16:16+length])!=crc: raise MasterError('Invalid UDF descriptor checksum/CRC/location')
        return tag,d
    with path.open('rb') as f:
        _,a=descriptor(f,256,2); length,start=struct.unpack_from('<II',a,16)
        if length<2048 or length%2048 or length//2048>64: raise MasterError('Invalid UDF descriptor extent')
        revision=None
        for s in range(start,start+length//2048):
            tag,d=descriptor(f,s)
            if tag==6:
                if d[217:236]!=b'*OSTA UDF Compliant': raise MasterError('Unknown UDF domain')
                revision=struct.unpack_from('<H',d,240)[0]; break
            if tag==8: break
        if revision!=0x0250: raise MasterError(f'Expected UDF 2.50, found revision {revision!r}')
    info=read_iso_info(str(path))
    if require_bdmv and not info.has_bdmv: raise MasterError('BDMV directory not detected in ISO metadata')
    return {'filesystem':'UDF 2.50 (LVD domain revision)','bytes':size,'label':info.label,'bdmv_detected':info.has_bdmv,'ssif_detected':info.is_3d}

def _copy_tree(src,dest):
    src=Path(src); dest=Path(dest)
    # Enumerate before copying, reject links and special files even in empty dirs.
    list(tree_files(src)); shutil.copytree(src,dest)

def _source_state(paths):
    result={}
    for p in paths:
        p=Path(p).resolve(); s=p.stat()
        if not stat.S_ISREG(s.st_mode): raise MasterError(f'Not a regular file: {p}')
        result[str(p)]=(s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev)
    return result

def iso9660_data(root, path, label, log):
    """Data CD/DVD ISO9660 + Joliet, not DVD-Video. External filesystem tool only."""
    if sys.platform == 'darwin':
        cmd=['hdiutil','makehybrid','-iso','-joliet','-default-volume-name',label,'-o',str(path),str(root)]
    elif shutil.which('xorriso'):
        cmd=['xorriso','-as','mkisofs','-J','-R','-V',label,'-o',str(path),str(root)]
    else: raise MasterError('ISO9660 tool unavailable: use a Data Folder or install xorriso; macOS uses hdiutil.')
    r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
    log(r.stdout)
    if r.returncode or not Path(path).is_file(): raise MasterError('ISO9660 creation failed')

def inspect_iso9660(path):
    size=Path(path).stat().st_size
    if size%2048 or size<18*2048: raise MasterError('Invalid ISO9660 image size')
    pvd=False; joliet=False
    with open(path,'rb') as f:
        for n in range(16,min(80,size//2048)):
            f.seek(n*2048); d=f.read(2048)
            if d[1:6]!=b'CD001': raise MasterError('Invalid ISO9660 volume descriptor')
            if d[0]==1:
                count=int.from_bytes(d[80:84],'little'); other=int.from_bytes(d[84:88],'big')
                if not count or count!=other or count*2048>size: raise MasterError('Invalid ISO9660 volume extent')
                pvd=True
            if d[0]==2 and d[88:91] in (b'%/@',b'%/C',b'%/E'): joliet=True
            if d[0]==255: break
        else: raise MasterError('ISO9660 volume descriptor terminator missing')
    if not pvd or not joliet: raise MasterError('Expected ISO9660 primary and Joliet descriptors')
    return {'filesystem':'ISO9660/Joliet (volume descriptors)','bytes':size}

def data_iso(root, path, label, log):
    from modules.udf250_writer import UDF250Writer
    writer=UDF250Writer(str(path),volume_label=label)
    for p in sorted(Path(root).rglob('*')):
        rel=p.relative_to(root).as_posix()
        if '\\' in rel or any(ord(c)>255 for c in rel): raise MasterError('Native UDF writer requires Latin-1 filenames and no backslashes; export a data folder instead.')
        if p.is_dir(): writer.get_or_create_dir(rel)
        else: writer.add_file(rel,src_path=str(p))
    writer.build_iso(progress_callback=log)

def master(output, label, mode, capacity=None, *, project=None, data_source=None, bdmv_source=None,
           log=lambda s:None, progress=lambda n:None, allow_warnings=False, data_filesystem="udf250"):
    """One immutable output directory per job. Exactly one source. Never overwrite an existing master."""
    if mode not in FORMATS or sum(x is not None for x in (project,data_source,bdmv_source))!=1: raise MasterError('Invalid source or output format')
    if data_filesystem not in ("udf250","iso9660"): raise MasterError("Unknown data filesystem")
    if capacity is not None and capacity<=0: raise MasterError('Capacity must be positive')
    out=Path(output).expanduser().resolve()
    label=sanitize_volume_label(label); data=data_source is not None
    if data and mode!="folder" and capacity is not None and capacity<=CAPACITIES["DVD-9"] and data_filesystem=="udf250": raise MasterError("For Data CD/DVD choose ISO9660/Joliet or a folder.")
    source=Path(data_source or bdmv_source).resolve() if (data_source or bdmv_source) else None
    if source and (source==out or source in out.parents): raise MasterError('Output must not be inside the source tree')
    out.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='.m3-staging-',dir=out)); final=out/f'{label}_Master_{uuid.uuid4().hex[:12]}'
    reports=stage/'Reports'; reports.mkdir(); messages=[]; media_reports=[]; checks={}; is3d=False
    def emit(s):
        s=str(s); messages.append(s); log(s)
    try:
        tree=stage/'Disc-Structure'; image=stage/f'{label}.iso'
        if project is not None:
            from core.media_paths import media_refs
            from core.preflight import run_preflight
            from core.disc_adapter import build_export_plan
            from core.professional_media import project_reports
            from core.media_preflight import export_gate
            from modules.disc_export import export_disc
            project=deepcopy(project)
            original_project=project.to_dict()
            if project.authoring_profile not in ('bd-hd','bd-3d'): raise MasterError('This project profile is not implemented for authoring. Use Data folder/ISO for data files.')
            is3d=any(f.video_mvc for f in project.films)
            if is3d and mode!='iso': raise MasterError('MVC: ISO-only export preserves existing SSIF interleaving; folder/package rebuild is disabled.')
            snapshot=_source_state(r.path for r in media_refs(project)); size=sum(s[0] for s in snapshot.values())
            require_space(out,size*(2 if mode!='folder' else 1)+32*1024**2)
            tree.mkdir(); project.settings.output_path=str(tree); project.settings.project_name=label
            project.settings.export_format='iso' if is3d else 'folder'; project.settings.clean_iso_temp=False
            issues=run_preflight(project)
            for issue in issues: emit(f'[{issue.level}] {issue.message}')
            if any(i.level=='error' for i in issues): raise MasterError('Project preflight failed')
            if any(i.level=='warning' for i in issues) and not allow_warnings: raise MasterError('Review project warnings; explicitly allow warnings to proceed.')
            for report in project_reports(project):
                media_reports.append(report.text()); emit(report.text())
                if report.blocked: raise MasterError('Media profile validation blocked export')
            if not export_gate(project,emit,project.settings.app_lang): raise MasterError('Media preflight blocked export')
            plan=build_export_plan(project)
            ok,message=export_disc(plan.project_state,emit,lambda p:progress(p*.65),plan.pages_specs)
            if not ok: raise MasterError(message)
            if _source_state(snapshot)!=snapshot: raise MasterError('Source media changed during export')
            if is3d:
                p=tree/f'{label}.iso'
                if not p.is_file(): raise MasterError('MVC exporter did not produce expected ISO')
                p.rename(image); shutil.rmtree(tree)
                checks['structure']='MVC ISO-only; full readback and navigation unverified'
            # snapshot original media paths, not temporary output destination
            (reports/'project.bdproj').write_text(json.dumps(original_project,ensure_ascii=False,indent=2),encoding='utf-8')
        else:
            if not data and any(p.name not in ("BDMV","CERTIFICATE") for p in source.iterdir()): raise MasterError("Select a clean disc root containing only BDMV and CERTIFICATE.")
            before=inventory(source); require_space(out,sum(v['bytes'] for v in before.values())*(2 if mode!='folder' else 1)+8*1024**2)
            if not before: raise MasterError('Source folder is empty')
            _copy_tree(source,tree)
            if inventory(tree)!=before or inventory(source)!=before: raise MasterError('Source copy mismatch or source changed')
            if not data and ((tree/'BDMV'/'STREAM'/'SSIF').exists() or any(p.suffix.lower()=='.ssif' for p in tree.rglob('*'))): raise MasterError('Cannot safely rebuild MVC ISO from folder; use original authored ISO.')
        if not is3d:
            if not data:
                (tree/"CERTIFICATE").mkdir(exist_ok=True)
                if any(p.name not in ("BDMV","CERTIFICATE") for p in tree.iterdir()): raise MasterError("Unexpected files in authored disc root; export stopped.")
                checks['structure']=check_bdmv(tree)
                if checks['structure']['navigation_errors']:
                    details = '; '.join(x['text'] for x in checks['structure']['navigation'] if x.get('level') == 'fehler')[:500]
                    raise MasterError(f"Navigation simulator found errors: {details}" if details else 'Navigation simulator found errors')
                if checks['structure']['navigation'] and not allow_warnings and any(x['level']=='warnung' for x in checks['structure']['navigation']): raise MasterError('Review navigation warnings; explicitly allow warnings to proceed.')
            else: checks['structure']='Data folder; no video-disc conformance claimed'
            payload=sum(p.stat().st_size for p in tree_files(tree)); validate_capacity(payload,capacity)
            if mode!='folder':
                require_space(out,payload+8*1024**2)
                if data:
                    if data_filesystem=="iso9660": iso9660_data(tree,image,label,emit)
                    else: data_iso(tree,image,label,emit)
                elif not create_udf_iso(str(tree),str(image),label,log_callback=emit): raise MasterError('UDF image generation failed')
        if mode=='folder': checks['capacity_note']='Folder payload only; final image overhead and actual blank capacity must be checked by burning application.'
        if image.exists():
            checks['image']=inspect_iso9660(image) if data and data_filesystem=='iso9660' else inspect_udf(image,require_bdmv=not data)
            validate_capacity(image.stat().st_size,capacity)
            if not is3d:
                inside=inventory(tree)
                (reports/'disc-files.json').write_text(json.dumps(inside,ensure_ascii=False,indent=2),encoding='utf-8')
            if not is3d and not (data and data_filesystem=='iso9660'):
                from modules.master_readback import readback_udf
                emit('Independent UDF readback (when library is available)…')
                checks['readback']=readback_udf(image,inside)
            else: checks['readback']={'status':'NOT_RUN','reason':'Full readback not implemented for this path.'}
            if is3d and not checks['image']['ssif_detected']: raise MasterError('MVC ISO has no detected SSIF directory')
        if mode=='iso' and tree.exists(): shutil.rmtree(tree)
        progress(.85); emit('Hashing published payloads (SHA-256)…')
        payloads={}
        for p in tree_files(stage):
            if reports in p.parents: continue
            rel=p.relative_to(stage).as_posix()
            if '\n' in rel or '\r' in rel: raise MasterError('Newline in filename is not supported in checksum list')
            payloads[rel]={'bytes':p.stat().st_size,'sha256':sha256(p)}
        if not payloads: raise MasterError('No payload produced')
        manifest={'schema':1,'created_utc':datetime.now(timezone.utc).isoformat(),'profile':'data' if data else ('bd-3d' if is3d else 'bd-hd'),
                  'format':mode,'data_filesystem':data_filesystem if data else None,'capacity_bytes':capacity,'files':payloads,'checks':checks,'limits':LIMITS,
                  'status':'MASTER_CREATED_WITH_SCOPED_CHECKS','obs_input':image.name if image.exists() else 'Disc-Structure/'}
        (reports/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
        (stage/'SHA256SUMS.txt').write_text(''.join(f'{v["sha256"]}  {k}\n' for k,v in payloads.items()),encoding='utf-8')
        (reports/'media-compliance.txt').write_text('\n\n'.join(media_reports) or 'No project media metadata check (existing folder input).',encoding='utf-8')
        (reports/'mastering-report.txt').write_text(json.dumps(checks,indent=2,ensure_ascii=False)+'\n\n'+'\n'.join(LIMITS),encoding='utf-8')
        (reports/'export-log.txt').write_text('\n'.join(messages),encoding='utf-8')
        (reports/'burn-instructions.txt').write_text('Open Burning Suite: select '+manifest['obs_input']+' only, not the entire master package. For Blu-ray folders preserve BDMV + CERTIFICATE at disc root; select UDF 2.50. For data folder choose an appropriate filesystem. Verify after writing. No physical operation was performed.\n',encoding='utf-8')
        # Random unique destination; never intentionally replace an existing master.
        if final.exists(): raise MasterError('Destination collision')
        stage.rename(final); progress(1); return final
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True); raise

def verify_package(root):
    """Explicit integrity recheck, not automatic cached project reuse."""
    root=Path(root).resolve(); manifest=json.loads((root/'Reports'/'manifest.json').read_text(encoding='utf-8'))
    expected=manifest['files']; actual={}
    for p in tree_files(root):
        rel=p.relative_to(root).as_posix()
        if rel.startswith('Reports/') or rel=='SHA256SUMS.txt': continue
        actual[rel]={'bytes':p.stat().st_size,'sha256':sha256(p)}
    if actual!=expected: raise MasterError('Master payload differs from manifest (missing, changed or extra files)')
    return len(actual)
