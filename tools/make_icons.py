"""Rasterize our code-defined sprout icon into PNGs without extra dependencies."""
import math
import struct
import zlib
from pathlib import Path


def make_icon(size):
    pixels = [bytearray(bytes((36, 77, 62, 255)) * size) for _ in range(size)]
    def dot(x, y, radius):
        for row in range(max(0, int(y-radius)), min(size, int(y+radius)+1)):
            for col in range(max(0, int(x-radius)), min(size, int(x+radius)+1)):
                if math.hypot(col-x, row-y) <= radius:
                    pixels[row][col*4:col*4+4] = bytes((229, 236, 209, 255))
    def curve(points):
        for step in range(size*2):
            t=step/(size*2-1); u=1-t
            x=u**3*points[0][0]+3*u*u*t*points[1][0]+3*u*t*t*points[2][0]+t**3*points[3][0]
            y=u**3*points[0][1]+3*u*u*t*points[1][1]+3*u*t*t*points[2][1]+t**3*points[3][1]
            dot(x*size/192, y*size/192, 4.5*size/192)
    for points in [((96,142),(96,120),(96,100),(96,80)),
                   ((96,111),(58,110),(45,88),(49,61)), ((49,61),(78,59),(96,79),(96,111)),
                   ((96,95),(97,59),(117,42),(144,44)), ((144,44),(147,72),(129,93),(96,95))]:
        curve(points)
    def chunk(name, content):
        return struct.pack('!I',len(content))+name+content+struct.pack('!I',zlib.crc32(name+content)&0xffffffff)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',size,size,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(b''.join(b'\0'+row for row in pixels)))+chunk(b'IEND',b''))


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]/'frontend/public'
    for size, name in [(180,'apple-touch-icon.png'), (192,'icon-192.png'), (512,'icon-512.png')]:
        (root/name).write_bytes(make_icon(size))
