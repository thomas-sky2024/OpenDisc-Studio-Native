"""Experimental 2D HDMV pop-up authoring, using an out-of-mux IG subpath.
Only plain single-item AVC 1080p24/23.976 or 1080i29.97 playlists are accepted. Never modifies A/V.
Not hardware-certified. Call on a newly generated BDMV, not an original disc.
"""
import struct
from pathlib import Path
from modules.mpls.mpls_generator import build_menu_mpls, _stream_entry, _stream_attributes
from modules.igs.layout import MenuButtonSpec
from modules.igs.segments import build_set_stream_cmd, build_set_button_page_cmd
from modules.bdmv.movie_object_generator import make_hdmv_cmd, cmd_jump_title

POPUP_VIDEO_RATES = {0x61: 23.976, 0x62: 24.0, 0x44: 29.97}


def unpack(fmt, data, offset): return struct.unpack_from(fmt,data,offset)
def pack(fmt,*args): return struct.pack(fmt,*args)


def plain_playlist(raw):
    if raw[:8] not in (b'MPLS0200',b'MPLS0100') or len(raw)<60:
        raise ValueError('Unsupported MPLS version')
    pl,mark,ext=unpack('>III',raw,8)
    if ext or not 40<=pl<mark<len(raw) or pl+4+unpack('>I',raw,pl)[0]!=mark:
        raise ValueError('Pop-up pilot requires MPLS without extensions or padding')
    if unpack('>HH',raw,pl+6)!=(1,0): raise ValueError('Requires exactly one PlayItem and no SubPaths')
    if unpack('>I',raw,mark)[0]+mark+4!=len(raw): raise ValueError('Unexpected mark data length')
    n=unpack('>H',raw,pl+10)[0]; item=raw[pl+12:mark]
    if len(item)!=n or len(item)<48 or item[5:9]!=b'M2TS' or unpack('>H',item,9)[0]&16:
        raise ValueError('Unsupported PlayItem or multi-angle')
    if item[11]!=0: raise ValueError('Only STC ID 0 supported')
    stn=item[34:]; count=unpack('>H',item,32)[0]
    if count!=len(stn) or stn[2]!=1 or any(stn[5:10]): raise ValueError('Unsupported STN (IG/secondary streams present)')
    # Validate the entire STN, preserving all original entry/attribute bytes.
    p=14; attrs=[]
    for _ in range(sum(stn[2:5])):
        if p>=len(stn) or stn[p]<3 or stn[p+1]!=1: raise ValueError('Expected in-mux primary stream')
        p+=1+stn[p]
        if p>=len(stn) or stn[p]<1 or p+1+stn[p]>len(stn): raise ValueError('Invalid stream attributes')
        attrs.append(stn[p+1:p+1+stn[p]]); p+=1+stn[p]
    if p!=len(stn) or len(attrs[0])<2 or attrs[0][0]!=0x1b or attrs[0][1] not in POPUP_VIDEO_RATES:
        raise ValueError('Pilot supports only AVC 1080p23.976/24 or 1080i29.97')
    start,end=unpack('>II',item,12)
    if end<=start: raise ValueError('Invalid clip duration')
    marks=raw[mark:]; nmarks=unpack('>H',marks,4)[0]
    if len(marks)!=6+14*nmarks: raise ValueError('Invalid marks')
    for i in range(nmarks):
        ref,ts=unpack('>HI',marks,8+14*i)
        if ref or not start<=ts<=end: raise ValueError('Invalid mark reference')
    return pl,mark,item,stn,start,end,attrs[0][1],marks


def attach_popup(raw, clip_id, lang='eng'):
    if len(clip_id)!=5 or not clip_id.isascii() or not clip_id.isdigit(): raise ValueError('Invalid clip ID')
    pl,mark,item,stn,start,end,attr,marks=plain_playlist(raw)
    fps=POPUP_VIDEO_RATES[attr]
    reference=build_menu_mpls(bg_clip_id=item[:5].decode('ascii'),igs_clip_id=clip_id,
        duration_sec=(end-start)/45000,fps=fps,pts_in=start,lang=lang)
    a,b,_=unpack('>III',reference,8); end_item=a+12+unpack('>H',reference,a+10)[0]
    subpath=reference[end_item:b]
    table=bytearray(stn); table[5]=1
    table+=_stream_entry(b'\x02\x00\x00\x14\x00')+_stream_attributes(b'\x91'+lang.encode('ascii')[:3].ljust(3,b'\x00'))
    new_item=item[:32]+pack('>H',len(table))+table
    body=raw[pl+4:pl+8]+pack('>H',1)+pack('>H',len(new_item))+new_item+subpath
    header=bytearray(raw[:pl]); struct.pack_into('>I',header,12,pl+4+len(body))
    return bytes(header)+pack('>I',len(body))+body+marks


def close_command(): return make_hdmv_cmd(op_cnt=0,grp=2,sub_grp=1,imm_op1=0,set_opt=7)
def mark_command(index): return make_hdmv_cmd(branch_opt=5,dst=index)


def popup_pages(playlist, title_names, style='bottom', enabled=None):
    """Build real IG commands for current playlist. Page 0 is a root navigation bar."""
    if style not in ('bottom','side','floating'): raise ValueError('Unknown popup layout')
    if len(title_names)>120: raise ValueError('Too many titles for popup pilot')
    sections=[]
    if len(title_names)>1: sections.append(('Songs',[(f'{i:02d} {name}',[cmd_jump_title(i)]) for i,name in enumerate(title_names,1)]))
    if len(playlist.chapter_marks)>1: sections.append(('Chapters',[(f'Chapter {j+1:02d}',[close_command(),mark_command(i)]) for j,i in enumerate(playlist.chapter_marks)]))
    audio=[s for s in playlist.items[0].streams if s.kind=='audio']; subs=[s for s in playlist.items[0].streams if s.kind=='pg']
    if len(audio)>1: sections.append(('Audio',[(f'Audio {i+1} ({s.lang or "und"})',[build_set_stream_cmd(audio_id=i+1)]) for i,s in enumerate(audio)]))
    if subs: sections.append(('Subtitles',[('Off',[build_set_stream_cmd(subtitle_id=1,subtitle_on=False)])]+[(f'Subtitle {i+1} ({s.lang or "und"})',[build_set_stream_cmd(subtitle_id=i+1,subtitle_on=True)]) for i,s in enumerate(subs)]))
    if enabled is not None:
        from core.visual_menu import validate_sections
        validate_sections(enabled)
        sections=[(name,rows) for name,rows in sections if name in enabled]
    pages=[None]; root=[('Close / Resume',[close_command()])]
    for name,rows in sections:
        first=len(pages); root.append((name,[build_set_button_page_cmd(first)]))
        for k in range(0,len(rows),4):
            idx=len(pages); buttons=list(rows[k:k+4]); buttons.append(('Back',[build_set_button_page_cmd(0)]))
            if k: buttons.append(('Previous',[build_set_button_page_cmd(idx-1)]))
            if k+4<len(rows): buttons.append(('Next',[build_set_button_page_cmd(idx+1)]))
            pages.append(buttons)
    pages[0]=root
    if len(pages)>24: raise ValueError('Popup pilot supports at most 24 pages; reduce chapter/title counts')
    result=[]
    for pid,rows in enumerate(pages):
        specs=[]; count=len(rows)
        for i,(label,commands) in enumerate(rows):
            if style=='side': x,y,w,h=96,150+i*100,600,80
            elif style=='floating': x,y,w,h=610,140+i*108,700,86
            else:
                cols=min(4,count); w,h=410,76; x=96+(i%cols)*438; y=1020-((count+cols-1)//cols)*94+(i//cols)*94
            # Geometry + simple cyclic D-pad: every button can be reached.
            b=MenuButtonSpec(i+1,label[:80],action_type='custom',nav_commands=commands,x=x,y=y,width=w,height=h,
                upper_id=(i-1)%count+1,lower_id=(i+1)%count+1,left_id=(i-1)%count+1,right_id=(i+1)%count+1,is_default=(i==0))
            specs.append(b)
        result.append((pid,specs))
    return result


def install_popups(bdmv_dir, title_names, style, lang='eng', enabled=None, script_popups=None):
    """Generate all patches in a temporary directory, then publish in generated BDMV.
    Caller must abort export on any exception. No physical I/O.
    """
    import tempfile, shutil
    from modules.menu_author import _free_clip_ids, generate_menu_subclip
    from modules.bdsim.disc import read_playlist, read_composition
    root=Path(bdmv_dir); ids=_free_clip_ids(str(root),len(title_names))
    if not ids or max(ids)>99999: raise ValueError('No free clip IDs')
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        temp=Path(tmp); files=[]
        for n,(name,clip) in enumerate(zip(title_names,ids),1):
            src=root/'PLAYLIST'/f'{n:05d}.mpls'; raw=src.read_bytes()
            _,_,_,_,start,end,attr,_=plain_playlist(raw); cid=f'{clip:05d}'
            pl=read_playlist(str(src),n)
            if style == 'script':
                from core.script_menu import popup_specs
                specs=popup_specs(script_popups[n-1], pl, len(title_names))
            else:
                specs=popup_pages(pl,title_names,style,enabled)
            stream=temp/f'{cid}.m2ts'; clpi=temp/f'{cid}.clpi'; playlist=temp/src.name
            generate_menu_subclip(output_m2ts_path=str(stream),output_clpi_path=str(clpi),pages_specs=specs,
                duration_sec=(end-start)/45000,fps=POPUP_VIDEO_RATES[attr],lang=lang,pts_start_45k=start,popup=True)
            playlist.write_bytes(attach_popup(raw,cid,lang)); parsed=read_playlist(str(playlist),n)
            if parsed.items[0].streams[:-1]!=pl.items[0].streams or parsed.marks!=pl.marks or parsed.subpaths[0].clips!=[cid]: raise ValueError('Popup patch verification failed')
            if read_composition(str(stream),0x1400).ui_model!=1: raise ValueError('Not a popup IG stream')
            files.extend([(stream,root/'STREAM'/stream.name),(clpi,root/'CLIPINF'/clpi.name),(playlist,src)])
        for source,dest in files:
            shutil.copy2(source,dest)
            if dest.parent.name in ('PLAYLIST','CLIPINF'):
                backup=root/'BACKUP'/dest.parent.name; backup.mkdir(parents=True,exist_ok=True); shutil.copy2(source,backup/dest.name)
