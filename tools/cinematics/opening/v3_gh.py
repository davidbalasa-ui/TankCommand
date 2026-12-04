"""Scene 'gh' (Fun cut): the hero tank's own fight, the v2 shot 09d (global 0:44-0:47) on its own clock.
Low beside our tank as it fires down the valley: its neighbour is flipped end over end by a gold hit, our
tank kills an Arcadian at close range, then the camera tips down to the ground splitting under it."""
import ground as GR
import v3_wrap as W


def build(draft=True):
    G = GR.Ground(draft=draft)
    w = W.Wrapped(44.0, 47.0, 7.0)
    w.shot('09d', 44.0, 47.0, G.camera_for('09d'))
    return w
