import sys
from PIL import Image
d, out = sys.argv[1], sys.argv[2]; names = sys.argv[3:]
ims=[Image.open(f'{d}/frames/{n}.png').resize((480,270)) for n in names]
S=Image.new('RGB',(960,270*((len(ims)+1)//2)))
for i,im in enumerate(ims): S.paste(im,((i%2)*480,(i//2)*270))
S.save(out)
