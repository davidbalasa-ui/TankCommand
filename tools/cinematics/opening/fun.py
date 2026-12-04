"""Fun edition restyle for the opening film (David 2026-12-04).

In the Fun edition the Xylos replace the Terrans: near-black hulls covered in thick, glowing purple veins.
The Arcadians stay gold. Rather than rewrite the scene scripts, every scene is built exactly as for
Classic and then restyled here:

  * fleet hulls: the neon strips (terran_fleet.neon_lines) become dense pulsing vein networks on a
    darkened, violet-black hull (veins()),
  * every Terran blue (engines, shields, bolts, comets, beacons, lights) is turned Xylos purple
    (restyle(), run on the finished scene),
  * the ground armies load the Fun edition game models (models_dir(): Classic file names mapped to
    the Fun models the game itself swaps in, from public/assets/manifest.json).

Set TC_EDITION=fun to switch it on. Classic renders are untouched.
"""
import colorsys
import json
import os

FUN = os.environ.get('TC_EDITION', 'classic') == 'fun'

# Xylos purple: the magenta-violet of the Fun edition unit glows
PURPLE_HUE = 0.80
VEIN = (0.62, 0.08, 1.0)
XYL_GLOW = (1.0, 0.06, 0.8)
HULL_TINT = (0.16, 0.08, 0.22)        # multiplies the old hull colour: dark, violet-black

# materials that are scenery, not Terran: never recoloured
KEEP = ('Vesper', 'Atmosphere', 'Planet', 'Clouds', 'CloudDeck', 'Star', 'Sky', 'Ground', 'Terrain', 'Dust',
        'Crystal', 'Shard', 'Violet', 'Sun')


def shift(c):
    """Blue/cyan -> Xylos purple; anything else (gold, white, grey, violet) unchanged."""
    r, g, b = c[0], c[1], c[2]
    h, s, v = colorsys.rgb_to_hsv(max(r, 0.0), max(g, 0.0), max(b, 0.0))
    if s < 0.2 or not 0.42 <= h <= 0.70:
        return None
    r2, g2, b2 = colorsys.hsv_to_rgb(PURPLE_HUE, min(1.0, s * 1.1 + 0.08), v)
    return (r2, g2, b2) + tuple(c[3:])


def _tree(nt, seen):
    if nt is None or nt.as_pointer() in seen:
        return
    seen.add(nt.as_pointer())
    for n in nt.nodes:
        if n.type == 'GROUP':
            _tree(n.node_tree, seen)
        if n.type == 'VALTORGB':
            for e in n.color_ramp.elements:
                c = shift(tuple(e.color))
                if c:
                    e.color = c
        if n.type == 'RGB':
            c = shift(tuple(n.outputs[0].default_value))
            if c:
                n.outputs[0].default_value = c
        if n.type in ('BSDF_PRINCIPLED', 'EMISSION'):
            sk = n.inputs['Emission Color' if n.type == 'BSDF_PRINCIPLED' else 'Color']
            if sk.is_linked and sk.links[0].from_node.type == 'TEX_IMAGE':
                _shift_linked(nt, sk)
        for s in n.inputs:
            if s.type == 'RGBA' and not s.is_linked:
                c = shift(tuple(s.default_value))
                if c:
                    s.default_value = c
    ad = nt.animation_data
    if ad and ad.action:
        _fcurves(ad.action)


def _film_atlas(m, xylos):
    """Fun game models under the film's hard sun: the game's palette atlas lets whole hulls glow dull
    purple, which reads flat lavender here. Square the glow (only the bright veins stay lit), push it,
    and darken the hull so the veins read as in the game's bloom."""
    if m.get('film_atlas'):
        return
    m['film_atlas'] = 1
    nt = m.node_tree
    for n in nt.nodes:
        if n.type != 'BSDF_PRINCIPLED':
            continue
        ek = n.inputs['Emission Color']
        if ek.is_linked and xylos:
            # glow cells only (the atlas is black elsewhere), one fixed Xylos magenta: under the film's
            # AgX view the atlas violet drifts to pale blue, so the hue is set here, not taken from it
            tex = ek.links[0].from_node
            while tex.type != 'TEX_IMAGE':
                tex = next(i.links[0].from_node for i in tex.inputs if i.is_linked)
            sp = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(tex.outputs['Color'], sp.inputs[0])
            k = nt.nodes.new('ShaderNodeMath')
            k.operation = 'MULTIPLY'
            k.inputs[1].default_value = 2.2
            nt.links.new(sp.outputs[0], k.inputs[0])
            vm = nt.nodes.new('ShaderNodeVectorMath')
            vm.operation = 'SCALE'
            vm.inputs[0].default_value = XYL_GLOW
            nt.links.new(k.outputs[0], vm.inputs['Scale'])
            nt.links.new(vm.outputs[0], ek)
            n.inputs['Specular IOR Level'].default_value = 0.2
        elif ek.is_linked:
            n.inputs['Emission Strength'].default_value = 2.5
        bc = n.inputs['Base Color']
        if xylos and bc.is_linked:
            src = bc.links[0].from_socket
            dk = nt.nodes.new('ShaderNodeMix')
            dk.data_type = 'RGBA'
            dk.blend_type = 'MULTIPLY'
            dk.inputs['Factor'].default_value = 1.0
            nt.links.new(src, dk.inputs['A'])
            dk.inputs['B'].default_value = (0.16, 0.08, 0.16, 1)
            nt.links.new(dk.outputs['Result'], bc)


def _shift_linked(nt, sk):
    """Texture-driven glow (game models, e.g. Terran pads): shift only its blue/cyan texels to purple."""
    src = sk.links[0].from_socket
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    sep.mode = 'HSV'
    nt.links.new(src, sep.inputs[0])

    def m(op, a, b):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    h, sat = sep.outputs[0], sep.outputs[1]
    mask = m('MULTIPLY', m('MULTIPLY', m('GREATER_THAN', h, 0.42), m('LESS_THAN', h, 0.70)), m('GREATER_THAN', sat, 0.2))
    h2 = m('ADD', h, m('MULTIPLY', mask, m('SUBTRACT', PURPLE_HUE, h)))
    comb = nt.nodes.new('ShaderNodeCombineColor')
    comb.mode = 'HSV'
    nt.links.new(h2, comb.inputs[0])
    nt.links.new(sat, comb.inputs[1])
    nt.links.new(sep.outputs[2], comb.inputs[2])
    nt.links.new(comb.outputs[0], sk)


def _channels(action):
    try:
        return list(action.fcurves)
    except AttributeError:
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    cb = strip.channelbag(slot)
                    if cb:
                        out += list(cb.fcurves)
        return out


def _fcurves(action):
    """Keyed colours (e.g. a light or emission flashing blue): recolour key by key."""
    by = {}
    for fc in _channels(action):
        if fc.data_path.endswith(('default_value', 'color')) and fc.array_index < 3:
            by.setdefault(fc.data_path, {})[fc.array_index] = fc
    for path, d in by.items():
        if len(d) != 3:
            continue
        n = min(len(d[i].keyframe_points) for i in range(3))
        for k in range(n):
            c = shift(tuple(d[i].keyframe_points[k].co[1] for i in range(3)))
            if c:
                for i in range(3):
                    d[i].keyframe_points[k].co[1] = c[i]
                    d[i].keyframe_points[k].handle_left[1] = c[i]
                    d[i].keyframe_points[k].handle_right[1] = c[i]


def restyle():
    """Run on a finished scene: every Terran blue becomes Xylos purple."""
    import bpy
    if not FUN:
        return
    seen = set()
    for m in bpy.data.materials:
        if m.node_tree is None or m.name.startswith(KEEP):
            continue
        _tree(m.node_tree, seen)
    for m in bpy.data.materials:
        if m.node_tree is not None and m.name.startswith(('atlas_xylos', 'atlas_arcadian')):
            _film_atlas(m, m.name.startswith('atlas_xylos'))
    for L in bpy.data.lights:
        c = shift(tuple(L.color))
        if c:
            L.color = c[:3]
        if L.animation_data and L.animation_data.action:
            _fcurves(L.animation_data.action)


def veins(obj, strength=4.0, seed=3.0):
    """Xylos hull: a dense network of thick glowing veins over a violet-black hull, pulsing slowly.
    Works on copies of the panel zone materials (game assets untouched), like neon_lines."""
    import terran_fleet as T
    dims = obj.dimensions
    size = max(max(dims), 1e-3)
    done = {}
    for slot in obj.material_slots:
        m = slot.material
        if m is None or not m.name.startswith(T.NEON_ZONES):
            continue
        if m.name not in done:
            c = m.copy()
            c.name = m.name + '_xyl'
            nt = c.node_tree
            out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
            # darken the hull toward violet-black
            for n in nt.nodes:
                if n.type == 'BSDF_PRINCIPLED':
                    bc = n.inputs['Base Color']
                    mul = nt.nodes.new('ShaderNodeMix')
                    mul.data_type = 'RGBA'
                    mul.blend_type = 'MULTIPLY'
                    mul.inputs['Factor'].default_value = 1.0
                    if bc.is_linked:
                        nt.links.new(bc.links[0].from_socket, mul.inputs['A'])
                    else:
                        mul.inputs['A'].default_value = bc.default_value
                    mul.inputs['B'].default_value = (*HULL_TINT, 1)
                    nt.links.new(mul.outputs['Result'], bc)
                    n.inputs['Metallic'].default_value = 0.6
            surf = out.inputs['Surface'].links[0].from_socket
            tc = nt.nodes.new('ShaderNodeTexCoord')
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = (1.0 / size,) * 3
            nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
            # warp the cells so the veins wander like living tissue, not a grid
            wn = nt.nodes.new('ShaderNodeTexNoise')
            wn.inputs['Scale'].default_value = 3.0
            wn.inputs['Detail'].default_value = 2.0
            nt.links.new(mp.outputs[0], wn.inputs['Vector'])
            wm = nt.nodes.new('ShaderNodeMix')
            wm.data_type = 'VECTOR'
            wm.inputs['Factor'].default_value = 0.22
            nt.links.new(mp.outputs[0], wm.inputs['A'])
            nt.links.new(wn.outputs['Color'], wm.inputs['B'])

            def vor(scale, width, w_out):
                v = nt.nodes.new('ShaderNodeTexVoronoi')
                v.feature = 'DISTANCE_TO_EDGE'
                v.inputs['Scale'].default_value = scale
                v.voronoi_dimensions = '3D'
                nt.links.new(wm.outputs['Result'], v.inputs['Vector'])
                lt = nt.nodes.new('ShaderNodeMapRange')
                lt.inputs['From Min'].default_value = 0.0
                lt.inputs['From Max'].default_value = width
                lt.inputs['To Min'].default_value = w_out
                lt.inputs['To Max'].default_value = 0.0
                nt.links.new(v.outputs['Distance'], lt.inputs['Value'])
                return lt.outputs[0]
            big = vor(4.0, 0.026, 1.0)          # the massive trunk veins
            small = vor(11.0, 0.012, 0.4)       # finer capillaries between them
            add = nt.nodes.new('ShaderNodeMath')
            add.operation = 'MAXIMUM'
            nt.links.new(big, add.inputs[0])
            nt.links.new(small, add.inputs[1])
            # slow pulse travelling along the hull
            sx = nt.nodes.new('ShaderNodeSeparateXYZ')
            nt.links.new(mp.outputs[0], sx.inputs[0])
            ph = nt.nodes.new('ShaderNodeMath')
            ph.operation = 'MULTIPLY_ADD'
            ph.inputs[1].default_value = 9.0
            nt.links.new(sx.outputs[0], ph.inputs[0])
            fd = ph.inputs[2].driver_add('default_value')
            fd.driver.expression = '-frame / 7.0'
            sn = nt.nodes.new('ShaderNodeMath')
            sn.operation = 'SINE'
            nt.links.new(ph.outputs[0], sn.inputs[0])
            pul = nt.nodes.new('ShaderNodeMath')
            pul.operation = 'MULTIPLY_ADD'
            pul.inputs[1].default_value = 0.35
            pul.inputs[2].default_value = 1.0
            nt.links.new(sn.outputs[0], pul.inputs[0])
            k = nt.nodes.new('ShaderNodeMath')
            k.operation = 'MULTIPLY'
            nt.links.new(add.outputs[0], k.inputs[0])
            nt.links.new(pul.outputs[0], k.inputs[1])
            k2 = nt.nodes.new('ShaderNodeMath')
            k2.operation = 'MULTIPLY'
            k2.inputs[1].default_value = strength
            nt.links.new(k.outputs[0], k2.inputs[0])
            em = nt.nodes.new('ShaderNodeEmission')
            em.inputs['Color'].default_value = (*VEIN, 1)
            nt.links.new(k2.outputs[0], em.inputs['Strength'])
            sh = nt.nodes.new('ShaderNodeAddShader')
            nt.links.new(surf, sh.inputs[0])
            nt.links.new(em.outputs[0], sh.inputs[1])
            nt.links.new(sh.outputs[0], out.inputs['Surface'])
            done[m.name] = c
        slot.material = done[m.name]


def models_dir(repo, out='/home/user/scratch/fun-models'):
    """A model folder laid out like Classic's (human/lancer.glb, alien/stinger_lod.glb, ...) where every
    unit the Fun edition swaps points at its Fun model, exactly as the game's manifest maps them."""
    src = os.path.join(repo, 'public', 'assets')
    man = json.load(open(os.path.join(src, 'manifest.json')))
    paths = {a['id']: a['path'] for a in man['assets']}
    base = os.path.join(src, 'models')
    for fac in os.listdir(base):
        d = os.path.join(out, fac)
        os.makedirs(d, exist_ok=True)
        for fn in os.listdir(os.path.join(base, fac)):
            p = os.path.join(d, fn)
            if not os.path.lexists(p):
                os.symlink(os.path.join(base, fac, fn), p)
    for aid, path in paths.items():
        if not aid.endswith('.fun'):
            continue
        orig = paths.get(aid[:-4])
        if not orig:
            continue
        rel = os.path.relpath(os.path.join(src, '..', orig), base)       # e.g. human/lancer.glb
        tgt = os.path.abspath(os.path.join(src, '..', path))
        for fn in (rel, rel[:-4] + '_lod.glb'):
            p = os.path.join(out, fn)
            if os.path.lexists(p):
                os.remove(p)
            os.symlink(tgt, p)
    return out
