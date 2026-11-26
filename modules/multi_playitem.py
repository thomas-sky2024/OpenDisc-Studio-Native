"""Research builder for a non-seamless multi-PlayItem MPLS; not attached to disc index.
Strict identical primary STN tables, single-item 2D AVC 1080p24 sources only.
"""
from modules.popup_author import plain_playlist, pack, unpack
import struct


def build_sequence(playlists):
    raws=list(playlists)
    if not 2<=len(raws)<=120: raise ValueError('Select 2–120 playlists')
    sources=[plain_playlist(r) for r in raws]
    if any(s[3]!=sources[0][3] for s in sources[1:]): raise ValueError('Stream tables differ; do not concatenate')
    pl=sources[0][0]; items=[]; marks=[]
    for i,(_,_,item,_,start,end,_,mark) in enumerate(sources):
        item=bytearray(item); flags=unpack('>H',item,9)[0]; struct.pack_into('>H',item,9,(flags&~15)|1)
        items.append(pack('>H',len(item))+item)
        for j in range(unpack('>H',mark,4)[0]):
            m=bytearray(mark[6+j*14:20+j*14]); struct.pack_into('>H',m,2,i); marks.append(m)
    if len(marks)>999: raise ValueError('Too many marks')
    body=pack('>HHH',0,len(items),0)+b''.join(items); mbody=pack('>H',len(marks))+b''.join(marks)
    header=bytearray(raws[0][:pl]); struct.pack_into('>I',header,12,pl+4+len(body))
    return bytes(header)+pack('>I',len(body))+body+pack('>I',len(mbody))+mbody
