import sys
from PIL import Image
out = sys.argv[1]; us = sys.argv[2:]
W, Hh = 480, 360
S = Image.new('RGB', (W * 2, Hh * len(us)))
for i, u in enumerate(us):
    for j, v in enumerate(('34', 'top')):
        try:
            S.paste(Image.open(f'ST_{u}/{u}_still_{v}.png').resize((W, Hh)), (j * W, i * Hh))
        except Exception as e:
            print(u, e)
S.save(out)
