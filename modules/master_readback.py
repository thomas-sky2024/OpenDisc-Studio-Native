"""Optional independent UDF file readback through libudfread; no physical-drive or mount calls."""
import ctypes as C
from ctypes.util import find_library
import hashlib, os

def readback_udf(image, expected):
    """Return a scoped status. Missing optional library is not a successful readback."""
    name=os.environ.get('OPENDISC_UDFREAD') or find_library('udfread')
    # Finder and Python launched outside a login shell do not search Homebrew's
    # library directory. Prefer the selected system library, then local installs.
    if not name and __import__('sys').platform == 'darwin':
        name=next((p for p in ('/opt/homebrew/lib/libudfread.dylib','/usr/local/lib/libudfread.dylib') if os.path.isfile(p)),None)
    if not name: return {'status':'NOT_RUN','reason':'Optional libudfread not available; verify mounted ISO separately.'}
    try: lib=C.CDLL(name)
    except OSError as e: return {'status':'NOT_RUN','reason':str(e)}
    sig={'udfread_init':([],C.c_void_p),'udfread_open':([C.c_void_p,C.c_char_p],C.c_int),
         'udfread_close':([C.c_void_p],None),'udfread_file_open':([C.c_void_p,C.c_char_p],C.c_void_p),
         'udfread_file_size':([C.c_void_p],C.c_int64),'udfread_file_read':([C.c_void_p,C.c_void_p,C.c_size_t],C.c_ssize_t),
         'udfread_file_close':([C.c_void_p],None)}
    try:
        for key,(args,restype) in sig.items():
            f=getattr(lib,key); f.argtypes=args; f.restype=restype
    except AttributeError as e: return {'status':'NOT_RUN','reason':str(e)}
    ctx=lib.udfread_init()
    if not ctx: raise RuntimeError('libudfread initialization failed')
    try:
        if lib.udfread_open(ctx,os.fsencode(image))<0: raise RuntimeError('Independent UDF reader cannot open ISO')
        buf=C.create_string_buffer(2*1024*1024)
        for path,meta in expected.items():
            fp=lib.udfread_file_open(ctx,('/'+path).encode('utf-8'))
            if not fp: raise RuntimeError(f'Independent UDF reader cannot open {path}')
            try:
                if lib.udfread_file_size(fp)!=meta['bytes']: raise RuntimeError(f'ISO size mismatch: {path}')
                h=hashlib.sha256(); remaining=meta['bytes']
                while remaining:
                    n=lib.udfread_file_read(fp,buf,min(len(buf),remaining))
                    if n<=0: raise RuntimeError(f'ISO short read: {path}')
                    h.update(buf.raw[:n]); remaining-=n
                if h.hexdigest()!=meta['sha256']: raise RuntimeError(f'ISO data mismatch: {path}')
            finally: lib.udfread_file_close(fp)
    finally: lib.udfread_close(ctx)
    return {'status':'PASS','reader':'libudfread','files_compared':len(expected)}
