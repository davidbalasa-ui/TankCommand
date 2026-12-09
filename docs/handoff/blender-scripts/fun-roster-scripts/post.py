"""Bloom + label helpers. post.py sheet <dir> <out.jpg> | post.py frames <framedir> <label> <out.mp4>"""
import sys, os, glob, subprocess
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def bloom(im):
    a = np.asarray(im.convert('RGB')).astype(np.float32) / 255
    lum = a.max(axis=2, keepdims=True)
    hi = np.clip((lum - 0.72) / 0.28, 0, 1) * a
    h = Image.fromarray((hi * 255).astype(np.uint8))
    w = im.size[0]
    b1 = np.asarray(h.filter(ImageFilter.GaussianBlur(w / 160))).astype(np.float32) / 255
    b2 = np.asarray(h.filter(ImageFilter.GaussianBlur(w / 45))).astype(np.float32) / 255
    out = 1 - (1 - a) * (1 - np.clip(b1 * 0.9 + b2 * 0.8, 0, 1))
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
def label(im, text, size=22):
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, size)
    x, y = 18, im.size[1] - size - 14
    d.text((x + 1, y + 1), text, font=f, fill=(0, 0, 0))
    d.text((x, y), text, font=f, fill=(225, 200, 255) if os.environ.get('XYL') else (255, 222, 170))
    return im
if sys.argv[1] == 'sheet':
    import json
    d, out = sys.argv[2], sys.argv[3]
    units = sys.argv[4].split(',')
    mode = sys.argv[5]
    rows = []
    for u in units:
        info = json.load(open(f'{d}/{u}_{mode}.json'))
        a = label(bloom(Image.open(f'{d}/{u}_{mode}_34.png')), f"{info['label']} · {info['tris']:,} tris")
        b = label(bloom(Image.open(f'{d}/{u}_{mode}_top.png')), 'gameplay view')
        r = Image.new('RGB', (1920, 720)); r.paste(a, (0, 0)); r.paste(b, (960, 0)); rows.append(r)
    s = Image.new('RGB', (1920, 720 * len(rows)))
    for i, r in enumerate(rows): s.paste(r, (0, 720 * i))
    s.save(out, quality=88)
elif sys.argv[1] == 'frames':
    fd, text, out = sys.argv[2], sys.argv[3], sys.argv[4]
    tmp = fd + '_post'; os.makedirs(tmp, exist_ok=True)
    cs = sorted(glob.glob(fd + '/c*.png'))
    for i, c in enumerate(cs):
        g = c.replace('/c', '/g')
        r = Image.new('RGB', (1920, 540))
        r.paste(label(bloom(Image.open(c)), text), (0, 0))
        r.paste(label(bloom(Image.open(g)), text + ' · gameplay view'), (960, 0))
        r.save(f'{tmp}/{i:04d}.jpg', quality=92)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '24', '-i', f'{tmp}/%04d.jpg', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', out], check=True)
