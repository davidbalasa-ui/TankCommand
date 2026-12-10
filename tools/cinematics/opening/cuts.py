"""Renders and encodes the six campaign cutscenes (see cut_scenes.py).

    python3 cuts.py --scene=t1 --out=DIR [--quality=draft|ship] [--frames=A-B] [--pick=N] [--step=N]
    python3 cuts.py --encode=t1 --out=DIR --quality=ship --dest=FILE.mp4

TC_EDITION=fun renders the Fun edition (Xylos in place of the Terrans; set TC_MODELS to the Fun model
folder made by fun.models_dir). Frames: DIR/<quality>/cut-<edition>/<scene>_<shot>/f_NNNN.png, resumable.
"""
import glob
import os
import shutil
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import film_v3 as FV  # noqa: E402

FPS = 24
EDITION = 'fun' if FV.FUNMOD.FUN else 'classic'
VER = 'cut-' + EDITION
LEN = {'t1': 13.0, 'a1': 13.0, 't2': 12.0, 'a2': 12.0, 't3': 16.0, 'a3': 16.0}


def setup(scene):
    FV.VER = VER
    FV.SCENES = [(scene, LEN[scene])]
    FV.ORIG = {scene: LEN[scene]}
    FV.RETIME = {}
    FV.REUSE = {}
    FV.FADES = {}

    def build(draft=True):
        import cut_scenes
        return cut_scenes.SCENES[scene][0](draft=draft)
    sys.modules['v3_' + scene] = types.SimpleNamespace(build=build)


def encode(scene, out, quality, dest, crf=25):
    nf = int(round(LEN[scene] * FPS))
    have = {}
    for d in sorted(glob.glob(os.path.join(out, quality, VER, f'{scene}_*'))):
        for p in glob.glob(os.path.join(d, 'f_*.png')):
            have[int(os.path.basename(p)[2:6])] = p
    missing = [f for f in range(1, nf + 1) if f not in have]
    if missing and quality != 'draft':
        raise SystemExit(f'{scene}: {len(missing)} frames missing, first {missing[:5]}')
    tmp = os.path.join(out, quality, VER, f'_enc_{scene}')
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    last = None
    for f in range(1, nf + 1):
        last = have.get(f, last)
        if last:
            os.symlink(last, os.path.join(tmp, f'f_{f:04d}.png'))
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    total = nf / FPS
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-start_number', '1',
                           '-i', os.path.join(tmp, 'f_%04d.png'),
                           '-vf', f'fade=t=in:st=0:d=0.5,fade=t=out:st={total - 0.9:.2f}:d=0.9',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', str(crf), '-preset', 'slow',
                           '-movflags', '+faststart', dest])
    print('WROTE', dest, total)


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    args = dict(a.lstrip('-').split('=', 1) if '=' in a else (a.lstrip('-'), '1') for a in argv)
    out = args.get('out', '/home/user/scratch/cuts')
    q = args.get('quality', 'draft')
    if 'encode' in args:
        encode(args['encode'], out, q, args['dest'], int(args.get('crf', 25)))
    else:
        sc = args['scene']
        setup(sc)
        fr_ = tuple(int(x) for x in args['frames'].split('-')) if 'frames' in args else None
        only = set(args['shot'].split(',')) if 'shot' in args else None
        FV.render_scene(sc, out, q, int(args.get('step', 1)), fr_, only, int(args.get('pick', 0)))
