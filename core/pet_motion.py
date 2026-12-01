"""Localized, cached sprite deformation. Standard library only; BGRA stays premultiplied."""
import math
from functools import lru_cache

def animate(frame, width, height, now):
    tail = round(math.sin(now * math.tau / 6.5) * 10) / 2
    phase = now % 8
    ear = round(math.sin(phase * math.tau / 1.2) * 5) / 2 if phase < 1.2 else 0
    return deform(frame, width, height, tail, ear)

@lru_cache(maxsize=48)
def deform(frame, width, height, tail, ear):
    # Coordinates refer to the 168px-wide cat within a 240x250 canvas.
    # Roots taper to zero; paws, belly, face and the speech bubble stay identical.
    out = bytearray(frame)
    regions = [(172, 205, 161, 220, tail), (57, 99, 103, 137, ear), (123, 165, 103, 137, -ear)]
    for left, right, top, bottom, amount in regions:
        for y in range(top, min(bottom, height)):
            dy = amount * min(1, (bottom-y)/20)
            if not dy: continue
            for x in range(left, min(right, width)):
                edge = min(1, (x-left)/4, (right-1-x)/4)
                source = x-dy*max(0,edge)
                x0 = int(source); mix = source-x0
                dest = (y*width+x)*4
                a = (y*width+x0)*4; b=a+4
                for channel in range(4):
                    out[dest+channel] = round(frame[a+channel]*(1-mix)+frame[b+channel]*mix)
    return bytes(out)

def animate_sleep(frame, width, height, now):
    tail = round(math.sin(now * math.tau / 9) * 3) / 2
    breath = round((1+math.sin(now * math.tau / 5.5))*2)/4
    return sleeping_frame(frame,width,height,tail,breath)

@lru_cache(maxsize=32)
def sleeping_frame(frame,width,height,tail,breath):
    out=bytearray(frame)
    # New cropped sleep sprite is 180x99 at (30,147). Face and paws are fixed.
    for left,right,top,bottom,dx,dy in [(143,214,198,241,tail,0),(143,202,145,204,0,-breath)]:
        for y in range(top,bottom):
            fy=max(0,min(1,(y-top)/10,(bottom-1-y)/10))
            for x in range(left,right):
                fx=max(0,min(1,(x-left)/10,(right-1-x)/10))
                sx=x-dx*fx*fy;sy=y-dy*fx*fy
                ix,iy=int(sx),int(sy);tx,ty=sx-ix,sy-iy
                dest=(y*width+x)*4
                for ch in range(4):
                    a=frame[(iy*width+ix)*4+ch]*(1-tx)+frame[(iy*width+ix+1)*4+ch]*tx
                    b=frame[((iy+1)*width+ix)*4+ch]*(1-tx)+frame[((iy+1)*width+ix+1)*4+ch]*tx
                    out[dest+ch]=round(a*(1-ty)+b*ty)
    return bytes(out)
