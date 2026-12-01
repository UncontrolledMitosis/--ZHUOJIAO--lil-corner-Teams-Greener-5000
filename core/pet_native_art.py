"""Windows GDI+ PNG renderer; no pip, Pillow, CLR or network required."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from functools import lru_cache

P = c.c_void_p
I = c.c_int
U = c.c_uint
F = c.c_float
gd = c.WinDLL('gdiplus')

class Startup(c.Structure):
    _fields_ = [('version', U), ('callback', P), ('thread', w.BOOL), ('codecs', w.BOOL)]

class Rect(c.Structure):
    _fields_ = [('x', I), ('y', I), ('width', I), ('height', I)]

class RectF(c.Structure):
    _fields_ = [('x', F), ('y', F), ('width', F), ('height', F)]

class BitmapData(c.Structure):
    _fields_ = [('width', U), ('height', U), ('stride', I), ('format', I), ('scan', P), ('reserved', c.c_size_t)]

def api(name, args):
    fn = getattr(gd, name)
    fn.argtypes = args
    fn.restype = I
    return fn

def ok(status):
    if status:
        raise RuntimeError('GDI+ rendering failed: ' + str(status))

start = api('GdiplusStartup', [c.POINTER(c.c_size_t), c.POINTER(Startup), P])
load = api('GdipLoadImageFromFile', [w.LPCWSTR, c.POINTER(P)])
dispose = api('GdipDisposeImage', [P])
create = api('GdipCreateBitmapFromScan0', [I,I,I,I,P,c.POINTER(P)])
graphics = api('GdipGetImageGraphicsContext', [P,c.POINTER(P)])
delete_graphics = api('GdipDeleteGraphics', [P])
clear = api('GdipGraphicsClear', [P,U])
width_of = api('GdipGetImageWidth', [P,c.POINTER(U)])
height_of = api('GdipGetImageHeight', [P,c.POINTER(U)])
draw = api('GdipDrawImageRectI', [P,P,I,I,I,I])
draw_region = api('GdipDrawImageRectRectI', [P,P,I,I,I,I,I,I,I,I,I,P,P,P])
interpolation = api('GdipSetInterpolationMode', [P,I])
lock = api('GdipBitmapLockBits', [P,c.POINTER(Rect),U,I,c.POINTER(BitmapData)])
unlock = api('GdipBitmapUnlockBits', [P,c.POINTER(BitmapData)])
brush = api('GdipCreateSolidFill', [U,c.POINTER(P)])
delete_brush = api('GdipDeleteBrush', [P])
fill = api('GdipFillRectangle', [P,P,F,F,F,F])
family = api('GdipCreateFontFamilyFromName', [w.LPCWSTR,P,c.POINTER(P)])
font = api('GdipCreateFont', [P,F,I,I,c.POINTER(P)])
delete_font = api('GdipDeleteFont', [P])
delete_family = api('GdipDeleteFontFamily', [P])
text = api('GdipDrawString', [P,w.LPCWSTR,I,P,c.POINTER(RectF),P,P])
token = c.c_size_t()
ok(start(c.byref(token), c.byref(Startup(1,None,False,False)),None))

@lru_cache(maxsize=12)
def render(path: Path, width=240, height=250, message='', happy=False, source_rect=None, display_width=168):
    """Return premultiplied BGRA for UpdateLayeredWindow."""
    bitmap, image, g = P(), P(), P()
    resources = []
    fmt = 0xE200B  # PixelFormat32bppPARGB
    try:
        ok(create(width,height,0,fmt,None,c.byref(bitmap)))
        ok(graphics(bitmap,c.byref(g)))
        ok(clear(g,0))
        ok(load(str(path),c.byref(image)))
        iw,ih=U(),U()
        ok(width_of(image,c.byref(iw)));ok(height_of(image,c.byref(ih)))
        source_w,source_h = source_rect[2:] if source_rect else (iw.value,ih.value)
        scale=min(display_width/source_w,170/source_h)
        sw,sh=max(1,round(source_w*scale)),max(1,round(source_h*scale))
        ok(interpolation(g,7))
        x,y=(width-sw)//2,height-sh-4-(4 if happy else 0)
        if source_rect:
            ok(draw_region(g,image,x,y,sw,sh,*source_rect,2,None,None,None))
        else:
            ok(draw(g,image,x,y,sw,sh))
        if message:
            bg,fg,fam,ft=P(),P(),P(),P()
            ok(brush(0xF6FDFAF4,c.byref(bg)));resources.append((delete_brush,bg))
            ok(brush(0xFF3A2C22,c.byref(fg)));resources.append((delete_brush,fg))
            ok(fill(g,bg,8,4,width-16,72))
            ok(family('Microsoft YaHei',None,c.byref(fam)));resources.append((delete_family,fam))
            ok(font(fam,14,0,2,c.byref(ft)));resources.append((delete_font,ft))
            lines='\n'.join(message[i:i+14] for i in range(0,min(len(message),42),14))
            rect=RectF(16,10,width-32,62)
            ok(text(g,lines,len(lines),ft,c.byref(rect),None,fg))
        delete_graphics(g);g=P()
        rect=Rect(0,0,width,height);data=BitmapData()
        ok(lock(bitmap,c.byref(rect),1,fmt,c.byref(data)))
        try:
            return b''.join(c.string_at(data.scan+y*data.stride,width*4) for y in range(height))
        finally:
            unlock(bitmap,c.byref(data))
    finally:
        for fn,handle in reversed(resources):fn(handle)
        if g:delete_graphics(g)
        if image:dispose(image)
        if bitmap:dispose(bitmap)
