"""Builds the campaign and training maps and missions from the approved outline.

Writes src/data/maps.campaign.json, src/data/missions/campaign/*.json and the import list
src/data/missions/campaign.ts, and the training lessons src/data/missions/training_*.json with
their import list src/data/missions/training.ts. Edit this file, not the generated JSON.

    python3 tools/missions/build.py

Pacing (David, 2026-11-12): mission 1 is easy and short; every later mission adds at most one new
idea and a little more enemy pressure. Speakers and briefings are original text.
"""
import json
import math
import os

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
SEC = 20  # sim ticks per second

# ---------------------------------------------------------------- factions and roles

ROLE = {
    'human': {
        'light': 'unit.human.light_tank', 'scout': 'unit.human.scout', 'miner': 'unit.human.ore_miner',
        'tug': 'unit.human.tug', 'repair': 'unit.human.repair', 'radar': 'unit.human.radar',
        'hover': 'unit.human.hover_tank', 'heavy': 'unit.human.heavy_tank', 'missile': 'unit.human.missile_tank',
        'artillery': 'unit.human.artillery', 'fighter': 'unit.human.fighter', 'bomber': 'unit.human.bomber',
        'pad': 'structure.human.landing_pad', 'station': 'structure.human.metal_station',
        'turret': 'structure.human.turret', 'tower_radar': 'structure.human.radar', 'lab': 'structure.human.lab',
        'air_base': 'structure.human.air_base', 'battery': 'structure.human.missile_battery',
    },
    'alien': {
        'light': 'unit.alien.light_tank', 'scout': 'unit.alien.light_skimmer', 'miner': 'unit.alien.ore_miner',
        'tug': 'unit.alien.tug', 'repair': 'unit.alien.repair', 'radar': 'unit.alien.radar',
        'hover': 'unit.alien.glider', 'heavy': 'unit.alien.heavy_tank', 'missile': 'unit.alien.missile_tank',
        'artillery': 'unit.alien.artillery', 'fighter': 'unit.alien.fighter', 'saucer': 'unit.alien.saucer',
        'dragonfly': 'unit.alien.dragonfly',
        'pad': 'structure.alien.landing_pad', 'station': 'structure.alien.metal_station',
        'turret': 'structure.alien.turret', 'tower_radar': 'structure.alien.radar', 'lab': 'structure.alien.lab',
        'air_base': 'structure.alien.air_base', 'battery': 'structure.alien.missile_battery',
    },
}
OTHER = {'human': 'alien', 'alien': 'human'}
# The voices on the radio. Each campaign has its commander (who also speaks the briefing and the
# debrief), a voice from the front line and a watcher in the rear; UI coaching goes to a separate
# "Hint" speaker. The Terran commander is Col. Daska, the Arcadian one the Matriarch who leads the
# broods on Vesper and speaks to the player's young brood-mind. Each commander is the other
# campaign's mission-13 target (A13 calls Daska "the Iron Colonel"), and each may break into the
# other campaign's radio in the missions that lead up to it.
VOICES = {
    'human': {'cmd': 'Col. Daska', 'field': 'Sgt. Brann', 'ops': 'Ops'},
    'alien': {'cmd': 'Matriarch', 'field': 'Thorn', 'ops': 'Hive'},
}
SPEAKER = {f: v['cmd'] for f, v in VOICES.items()}
HINT = 'Hint'

# Research each step of the campaign hands the player for free, so new items arrive by mission.
# The basic gun tower needs no research. Fortifications brings the armour upgrade and Missiles the
# fire-rate upgrade, so each group keeps the upgrades it gave before the step-4 tree.
RESEARCH = {
    'towers': ['fortifications'],
    'sensors': ['missiles', 'sensors'],
    'heavy': ['fortifications', 'heavy_armor'],
    'artillery': ['missiles', 'heavy_ordnance'],
    'hover': ['hover_drive'],
    'repair': ['fortifications', 'field_repair'],
    'air': ['sensors', 'aviation'],
    'disc': ['sensors', 'aviation'],
}


def research(faction, *groups):
    names = []
    for group in groups:
        for name in RESEARCH[group]:
            if name not in names:
                names.append(name)
    return [f'research.{faction}.{name}' for name in names]


def avail(faction, *roles):
    return [ROLE[faction][role] for role in roles]


def heading_to(x0, z0, x1, z1):
    return round(math.atan2(z1 - z0, x1 - x0), 3)


# ---------------------------------------------------------------- maps

MAPS = []


def add_map(map_id, name, size, starts, deposits, terrain, water=None):
    features = {'waterLevel': None, 'lakes': [], 'rivers': [], 'terrain': terrain}
    if water:
        features.update(water)
    MAPS.append({
        'id': map_id, 'name': name, 'size': size, 'cellSize': 2,
        'starts': [{'player': i + 1, 'x': x, 'z': z} for i, (x, z) in enumerate(starts)],
        'deposits': [{'kind': k, 'x': x, 'z': z, 'amount': a} for k, x, z, a in deposits],
        'features': features, 'placeholder': False, 'campaignOnly': True,
    })


# Halden Outpost: landing field south-west, the colony outpost north-east, two ridges making a
# central lane. Missions 1-4 of both campaigns.
LAND = (-52, 48)
OUTPOST = (45, -45)
add_map('map.c_halden', 'Halden Outpost', 160, [LAND, OUTPOST], [
    ('ore', -68, 36, 600), ('ore', -40, 64, 600), ('ore', -68, 60, 500), ('metal', -36, 34, 250),
    ('ore', 60, -30, 500), ('ore', 30, -60, 500), ('metal', 62, -58, 250), ('ore', 6, 8, 400),
], {
    'seed': 101, 'roughness': 0.8, 'centreRidge': False, 'symmetric': False,
    'ridges': [
        {'x0': -32, 'z0': -76, 'x1': -12, 'z1': -18, 'height': 8, 'width': 7},
        {'x0': 8, 'z0': 18, 'x1': 72, 'z1': 36, 'height': 8, 'width': 7},
    ],
    'hills': [{'x': 2, 'z': -50, 'radius': 18, 'height': 4}, {'x': -48, 'z': -8, 'radius': 15, 'height': 3.5},
              {'x': 32, 'z': 58, 'radius': 16, 'height': 4}],
    'flats': [{'x': LAND[0], 'z': LAND[1], 'radius': 14}, {'x': OUTPOST[0], 'z': OUTPOST[1], 'radius': 14},
              {'x': 2, 'z': 6, 'radius': 9}],
})

# Blind Ridge: tall hills hide three small posts; the player has to scout to find them.
RIDGE_START = (-66, 62)
RIDGE_POSTS = [(-58, -58), (62, -50), (58, 52)]
add_map('map.c_blind_ridge', 'Blind Ridge', 180, [RIDGE_START, (60, -50)], [
    ('ore', -78, 50, 600), ('ore', -52, 78, 600), ('metal', -76, 76, 250), ('ore', 0, 0, 500),
    ('ore', -70, -40, 400), ('ore', 70, -70, 400), ('ore', 76, 40, 400),
], {
    'seed': 202, 'roughness': 0.9, 'centreRidge': False, 'symmetric': False,
    'hills': [
        {'x': -38, 'z': -30, 'radius': 24, 'height': 12}, {'x': 30, 'z': -28, 'radius': 22, 'height': 12},
        {'x': 30, 'z': 32, 'radius': 22, 'height': 12}, {'x': -20, 'z': 40, 'radius': 14, 'height': 7},
    ],
    'flats': [{'x': RIDGE_START[0], 'z': RIDGE_START[1], 'radius': 14}, {'x': 0, 'z': 0, 'radius': 10}]
             + [{'x': x, 'z': z, 'radius': 9} for x, z in RIDGE_POSTS],
})

# Relay Road: a long road between broken ridges to the relay station in the far corner.
ROAD_START = (-76, 72)
RELAY = (72, -72)
add_map('map.c_relay_road', 'Relay Road', 200, [ROAD_START, RELAY], [
    ('ore', -86, 58, 500), ('ore', -62, 86, 500), ('ore', 80, -60, 400), ('metal', 58, -86, 250),
], {
    'seed': 303, 'roughness': 0.7, 'centreRidge': False, 'symmetric': False,
    'ridges': [
        {'x0': -58, 'z0': 92, 'x1': -12, 'z1': 46, 'height': 9, 'width': 7},
        {'x0': 8, 'z0': 26, 'x1': 92, 'z1': -58, 'height': 9, 'width': 7},
        {'x0': -92, 'z0': 56, 'x1': -46, 'z1': 10, 'height': 9, 'width': 7},
        {'x0': -26, 'z0': -10, 'x1': 56, 'z1': -92, 'height': 9, 'width': 7},
    ],
    'flats': [{'x': ROAD_START[0], 'z': ROAD_START[1], 'radius': 12}, {'x': RELAY[0], 'z': RELAY[1], 'radius': 12},
              {'x': -2, 'z': 0, 'radius': 10}],
})

# Kessra Valley: the enemy base sits in a valley ringed by ridges with two ways in.
VALLEY_HOME = (-62, 62)
VALLEY_ENEMY = (56, -56)
add_map('map.c_kessra_valley', 'Kessra Valley', 200, [VALLEY_HOME, VALLEY_ENEMY], [
    ('ore', -80, 48, 600), ('ore', -48, 80, 600), ('ore', -82, 80, 500), ('metal', -44, 46, 250),
    ('ore', 72, -40, 600), ('ore', 40, -74, 600), ('metal', 76, -76, 250),
    ('ore', -6, 6, 500), ('ore', 30, 40, 400), ('ore', -40, -30, 400),
], {
    'seed': 404, 'roughness': 0.9, 'centreRidge': False, 'symmetric': False,
    'ridges': [
        {'x0': 10, 'z0': -96, 'x1': 14, 'z1': -40, 'height': 9, 'width': 8},
        {'x0': 14, 'z0': -22, 'x1': 30, 'z1': -14, 'height': 9, 'width': 8},
        {'x0': 48, 'z0': -10, 'x1': 96, 'z1': -14, 'height': 9, 'width': 8},
    ],
    'hills': [{'x': -20, 'z': 30, 'radius': 18, 'height': 4}, {'x': 10, 'z': 60, 'radius': 16, 'height': 5}],
    'flats': [{'x': VALLEY_HOME[0], 'z': VALLEY_HOME[1], 'radius': 15},
              {'x': VALLEY_ENEMY[0], 'z': VALLEY_ENEMY[1], 'radius': 15}],
})

# ---------------------------------------------------------------- act 2 maps

# Quiet Fields: a farming colony in rolling ground. Two metal seams by the colony, three more out
# east that both sides want. Missions 8, 11 and 12.
FIELDS_HOME = (-62, 58)
FIELDS_SITES = [(38, -6), (58, 46), (8, -58)]
add_map('map.c_quiet_fields', 'Quiet Fields', 180, [FIELDS_HOME, (66, -66)], [
    ('ore', -78, 44, 700), ('ore', -50, 78, 700), ('ore', -30, 44, 500), ('metal', -42, 72, 300),
    ('metal', -76, 30, 300), ('ore', 0, 10, 500), ('ore', 66, -40, 500), ('ore', 30, 70, 400),
] + [('metal', x, z, 300) for x, z in FIELDS_SITES] + [
    # The far corner, where the brood nests in the Arcadian act 2.
    ('ore', 42, -82, 600),
], {
    'seed': 505, 'roughness': 0.6, 'centreRidge': False, 'symmetric': False,
    'hills': [{'x': -10, 'z': 40, 'radius': 16, 'height': 3}, {'x': 30, 'z': 20, 'radius': 14, 'height': 3},
              {'x': -40, 'z': -30, 'radius': 20, 'height': 4}, {'x': 64, 'z': 0, 'radius': 12, 'height': 3}],
    'ridges': [{'x0': -88, 'z0': -10, 'x1': -50, 'z1': -6, 'height': 7, 'width': 6}],
    'flats': [{'x': FIELDS_HOME[0], 'z': FIELDS_HOME[1], 'radius': 16}, {'x': 66, 'z': -66, 'radius': 16}]
             + [{'x': x, 'z': z, 'radius': 8} for x, z in FIELDS_SITES],
})

# Long Reach: the enemy holds a broad hill in the middle of the map with towers that outrange
# tanks. Artillery can outrange the towers. Missions 9 and 13.
REACH_HOME = (-74, 74)
REACH_HILL = (14, -14)
REACH_CAMP = (66, -66)
REACH_GUNS = [(2, -2), (24, -2), (2, -26), (26, -24)]
add_map('map.c_long_reach', 'Long Reach', 200, [REACH_HOME, REACH_CAMP], [
    ('ore', -88, 58, 700), ('ore', -58, 88, 700), ('metal', -86, 86, 300), ('ore', -40, 50, 500),
    ('ore', 80, -48, 500), ('ore', 48, -82, 500), ('ore', -50, -50, 500), ('ore', 50, 50, 500),
], {
    'seed': 606, 'roughness': 0.7, 'centreRidge': False, 'symmetric': False,
    'hills': [{'x': REACH_HILL[0], 'z': REACH_HILL[1], 'radius': 30, 'height': 6},
              {'x': -40, 'z': 10, 'radius': 14, 'height': 4}, {'x': 10, 'z': 60, 'radius': 14, 'height': 4}],
    'ridges': [{'x0': -100, 'z0': -36, 'x1': -36, 'z1': -36, 'height': 8, 'width': 6},
               {'x0': 36, 'z0': 36, 'x1': 36, 'z1': 100, 'height': 8, 'width': 6}],
    'flats': [{'x': REACH_HOME[0], 'z': REACH_HOME[1], 'radius': 15}, {'x': REACH_CAMP[0], 'z': REACH_CAMP[1], 'radius': 14},
              {'x': REACH_HILL[0], 'z': REACH_HILL[1], 'radius': 16, 'height': 6}],
})

# Delta: two river channels split the map. Tracked units must go round by the southern ford;
# hover units cross anywhere. Mission 10.
DELTA_HOME = (-78, 10)
DELTA_CAMP = (72, -6)
add_map('map.c_delta', 'Sallow Delta', 200, [DELTA_HOME, DELTA_CAMP], [
    ('ore', -88, -10, 700), ('ore', -70, 34, 700), ('metal', -90, 30, 300), ('ore', -50, -40, 500),
    ('ore', 84, 20, 500), ('ore', 60, -40, 500), ('ore', 8, 0, 400),
], {
    'seed': 707, 'roughness': 0.5, 'centreRidge': False, 'symmetric': False,
    'hills': [{'x': -60, 'z': -70, 'radius': 18, 'height': 4}, {'x': 70, 'z': 60, 'radius': 18, 'height': 4}],
    'flats': [{'x': DELTA_HOME[0], 'z': DELTA_HOME[1], 'radius': 15}, {'x': DELTA_CAMP[0], 'z': DELTA_CAMP[1], 'radius': 15}],
}, water={
    'waterLevel': -0.5, 'lakes': [{'x': 6, 'z': -70, 'radius': 22, 'depth': 3}],
    'rivers': [
        {'x0': -22, 'z0': -100, 'x1': -16, 'z1': 100, 'width': 12, 'depth': 4, 'fords': [{'from': 0.88, 'to': 0.97}]},
        {'x0': 28, 'z0': -100, 'x1': 34, 'z1': 100, 'width': 10, 'depth': 4, 'fords': [{'from': 0.88, 'to': 0.97}]},
    ],
})

# Iron Gate: the enemy forward base behind a ring of ridges with three ways in. Mission 14.
GATE_HOME = (-84, 84)
GATE_ENEMY = (66, -66)
add_map('map.c_iron_gate', 'Iron Gate', 220, [GATE_HOME, GATE_ENEMY], [
    ('ore', -96, 66, 700), ('ore', -66, 96, 700), ('ore', -96, 96, 500), ('metal', -62, 66, 300),
    ('ore', 86, -48, 700), ('ore', 48, -86, 700), ('metal', 90, -90, 300),
    ('ore', 0, 0, 600), ('ore', -40, -40, 500), ('ore', 40, 40, 500), ('metal', -70, -10, 300),
], {
    'seed': 808, 'roughness': 0.9, 'centreRidge': False, 'symmetric': False,
    'ridges': [
        {'x0': 10, 'z0': -110, 'x1': 14, 'z1': -56, 'height': 9, 'width': 8},
        {'x0': 16, 'z0': -36, 'x1': 30, 'z1': -14, 'height': 9, 'width': 8},
        {'x0': 50, 'z0': -10, 'x1': 110, 'z1': -14, 'height': 9, 'width': 8},
    ],
    'hills': [{'x': -20, 'z': 30, 'radius': 20, 'height': 5}, {'x': 20, 'z': 70, 'radius': 18, 'height': 5},
              {'x': -60, 'z': 20, 'radius': 14, 'height': 4}],
    'flats': [{'x': GATE_HOME[0], 'z': GATE_HOME[1], 'radius': 16}, {'x': GATE_ENEMY[0], 'z': GATE_ENEMY[1], 'radius': 18}],
})

# ---------------------------------------------------------------- act 3 maps

# Highwater: a high open plain with a lake; room for air war. Missions 15-17.
HIGH_HOME = (-74, 74)
HIGH_ENEMY = (68, -68)
add_map('map.c_highwater', 'Highwater', 200, [HIGH_HOME, HIGH_ENEMY], [
    ('ore', -88, 58, 700), ('ore', -58, 88, 700), ('metal', -88, 88, 300), ('ore', -40, 40, 500),
    ('ore', 84, -50, 600), ('ore', 50, -84, 600), ('metal', 86, -86, 300), ('ore', 30, 30, 500),
], {
    'seed': 909, 'roughness': 0.6, 'centreRidge': False, 'symmetric': False,
    'hills': [{'x': -30, 'z': -40, 'radius': 20, 'height': 5}, {'x': 40, 'z': 50, 'radius': 18, 'height': 5},
              {'x': 10, 'z': -70, 'radius': 14, 'height': 4}],
    'flats': [{'x': HIGH_HOME[0], 'z': HIGH_HOME[1], 'radius': 16}, {'x': HIGH_ENEMY[0], 'z': HIGH_ENEMY[1], 'radius': 16}],
}, water={'waterLevel': -0.5, 'lakes': [{'x': 0, 'z': 4, 'radius': 18, 'depth': 3}], 'rivers': []})

# Twin Colonies: two friendly settlements far apart, the enemy comes from the far corner. Mission 18.
TWIN_A = (-86, -10)
TWIN_B = (-10, 86)
TWIN_ENEMY = (80, -80)
add_map('map.c_twin_colonies', 'Twin Colonies', 220, [TWIN_A, TWIN_ENEMY, TWIN_B], [
    ('ore', -98, -28, 700), ('ore', -98, 8, 600), ('metal', -70, -30, 300),
    ('ore', -28, 98, 700), ('ore', 8, 98, 600), ('metal', -30, 70, 300),
    ('ore', 96, -60, 600), ('ore', 60, -96, 600), ('ore', 0, 0, 500),
], {
    'seed': 1010, 'roughness': 0.8, 'centreRidge': False, 'symmetric': False,
    'ridges': [{'x0': -60, 'z0': 20, 'x1': -20, 'z1': 60, 'height': 8, 'width': 7}],
    'hills': [{'x': 30, 'z': -10, 'radius': 18, 'height': 4}, {'x': -10, 'z': 30, 'radius': 12, 'height': 3}],
    'flats': [{'x': TWIN_A[0], 'z': TWIN_A[1], 'radius': 15}, {'x': TWIN_B[0], 'z': TWIN_B[1], 'radius': 15},
              {'x': TWIN_ENEMY[0], 'z': TWIN_ENEMY[1], 'radius': 15}],
})

# Crystal Fields: the ground near the rift, studded with Shard spires that shoot at anything. 19, 21.
FIELD_HOME = (-90, 90)
FIELD_EDGE = (82, -82)
FIELD_SPIRES = [(-40, 30), (-10, -10), (20, 30), (30, -40), (60, -10)]
add_map('map.c_crystal_fields', 'Crystal Fields', 220, [FIELD_HOME, FIELD_EDGE], [
    ('ore', -100, 72, 700), ('ore', -72, 100, 700), ('metal', -100, 100, 300), ('ore', -60, 60, 500),
    ('ore', 96, -60, 600), ('ore', 60, -96, 600), ('metal', 96, -96, 300), ('ore', 0, 60, 500), ('ore', 60, 0, 500),
], {
    'seed': 1111, 'roughness': 1.0, 'centreRidge': False, 'symmetric': False,
    'hills': [{'x': -60, 'z': -30, 'radius': 22, 'height': 6}, {'x': 40, 'z': 70, 'radius': 20, 'height': 6},
              {'x': 10, 'z': 0, 'radius': 14, 'height': 3}],
    'flats': [{'x': FIELD_HOME[0], 'z': FIELD_HOME[1], 'radius': 16}, {'x': FIELD_EDGE[0], 'z': FIELD_EDGE[1], 'radius': 16}]
             + [{'x': x, 'z': z, 'radius': 6} for x, z in FIELD_SPIRES + [(100, -76), (76, -100)]],
})

# The Rift: the Shard sits in the middle; two enemy bases flank it. Missions 20 and 22.
RIFT_HOME = (-100, 100)
RIFT_SHARD = (10, -10)
RIFT_ENEMY_A = (96, -40)
RIFT_ENEMY_B = (40, -96)
add_map('map.c_rift', 'The Rift', 240, [RIFT_HOME, RIFT_ENEMY_A, RIFT_ENEMY_B], [
    ('ore', -110, 80, 800), ('ore', -80, 110, 800), ('metal', -110, 110, 300), ('ore', -60, 60, 600),
    # Two more home sites: the finale is long, and the home field must outlast it.
    ('ore', -116, 44, 700), ('ore', -44, 116, 700),
    ('ore', 108, -20, 600), ('ore', 108, -64, 600), ('metal', 80, -20, 300),
    ('ore', 20, -108, 600), ('ore', 64, -108, 600), ('metal', 20, -80, 300),
    ('ore', -40, -20, 500), ('ore', 20, 40, 500),
], {
    'seed': 1212, 'roughness': 0.9, 'centreRidge': False, 'symmetric': False,
    'ridges': [{'x0': -30, 'z0': -60, 'x1': -10, 'z1': -30, 'height': 8, 'width': 7},
               {'x0': 30, 'z0': 10, 'x1': 60, 'z1': 30, 'height': 8, 'width': 7}],
    'hills': [{'x': -50, 'z': 20, 'radius': 18, 'height': 4}, {'x': 60, 'z': 70, 'radius': 20, 'height': 5}],
    'flats': [{'x': RIFT_HOME[0], 'z': RIFT_HOME[1], 'radius': 16}, {'x': RIFT_SHARD[0], 'z': RIFT_SHARD[1], 'radius': 12},
              {'x': RIFT_ENEMY_A[0], 'z': RIFT_ENEMY_A[1], 'radius': 15}, {'x': RIFT_ENEMY_B[0], 'z': RIFT_ENEMY_B[1], 'radius': 15}],
})

# ---------------------------------------------------------------- mission helpers

MISSIONS = []


def T(id_, when, *do, repeat=False):
    t = {'id': id_, 'when': when, 'do': list(do)}
    if repeat:
        t['repeat'] = True
    return t


def at(sec):
    return {'t': 'time', 'tick': int(sec * SEC)}


def area(side, x, z, r, **kw):
    return {'t': 'areaEntered', 'side': side, 'x': x, 'z': z, 'radius': r, **kw}


def msg(text, faction, who='cmd'):
    """A radio line. who: 'cmd' (the commander), 'field' (front line), 'ops' (rear), or 'enemy'
    (the other campaign's commander, overheard)."""
    speaker = SPEAKER[OTHER[faction]] if who == 'enemy' else VOICES[faction][who]
    return {'t': 'message', 'speaker': speaker, 'text': text}


def hint(text):
    """UI coaching, kept apart from the story voices."""
    return {'t': 'message', 'speaker': HINT, 'text': text}


def say_at(sec, text, faction, who='cmd', id_=None):
    """A line at a fixed time."""
    return T(id_ or f'r{int(sec)}', at(sec), msg(text, faction, who))


def hint_at(sec, text, id_=None):
    return T(id_ or f'hint{int(sec)}', at(sec), hint(text))


def contact(faction, x, z, r, text, who='field', side=2, id_='rContact'):
    """A line when an enemy side first comes within r of (x, z). Uses the enemy's side, so the
    player's map shows no goal ring for it."""
    return T(id_, area(side, x, z, r), msg(text, faction, who))


def enemies_left(faction, side, count, text, who='field', id_='rHalf', unit_type=None):
    c = {'t': 'unitsAlive', 'side': side, 'op': '<=', 'count': count}
    if unit_type:
        c['unitType'] = unit_type
    return T(id_, c, msg(text, faction, who))


def standing(side, structure, count):
    """True while fewer than `count` of the side's `structure` stand (one of them has fallen)."""
    return {'t': 'not', 'cond': {'t': 'structureBuilt', 'side': side, 'structureType': structure, 'count': count}}


def reveal(x, z, radius=12, sec=90):
    return {'t': 'revealArea', 'x': x, 'z': z, 'radius': radius, 'forSec': sec}


def done(id_):
    return {'t': 'setObjective', 'id': id_, 'status': 'done'}


def failed(id_):
    return {'t': 'setObjective', 'id': id_, 'status': 'failed'}


def spawn(side, unit, count, x, z, tag=None, drop=False, launch=False):
    a = {'t': 'spawn', 'side': side, 'unitType': unit, 'count': count, 'x': x, 'z': z}
    if tag:
        a['tag'] = tag
    if drop:
        a['drop'] = True
    if launch:
        a['launch'] = True
    return a


def attack(tag, x, z):
    return {'t': 'aiOrder', 'tag': tag, 'mode': 'attack', 'x': x, 'z': z}


def U(side, unit, x, z, heading=0.0, tag=None):
    u = {'side': side, 'unitType': unit, 'x': x, 'z': z, 'heading': heading}
    if tag:
        u['tag'] = tag
    return u


def S(side, structure, x, z):
    return {'side': side, 'structureType': structure, 'x': x, 'z': z}


def player_side(faction, ore, metal=0, available=None, research_done=None):
    s = {'player': 1, 'faction': faction, 'controller': 'human', 'ore': ore, 'metal': metal}
    if available is not None:
        s['available'] = available
    if research_done:
        s['researchDone'] = research_done
    return s


def enemy_side(faction, controller='none', ore=0, metal=0, difficulty=None, player=2, team=None,
               ai_attack_scale=None, hard_difficulty=None):
    s = {'player': player, 'faction': faction, 'controller': controller, 'ore': ore, 'metal': metal}
    if difficulty:
        s['difficulty'] = difficulty
    if hard_difficulty:
        s['hardDifficulty'] = hard_difficulty
    if ai_attack_scale:
        s['aiAttackScale'] = list(ai_attack_scale)
    if team:
        s['team'] = team
    return s


def at_war(a, b):
    """Both directions of a hostile relation."""
    return [{'a': a, 'b': b, 'relation': 'hostile'}, {'a': b, 'b': a, 'relation': 'hostile'}]


# What the player could buy (and had researched) by the end of the campaign's previous mission.
# A campaign's buy list only ever grows: nothing the player has met vanishes in a later mission.
ROSTER = {}


def grow_roster(campaign, sides):
    seen = ROSTER.setdefault(campaign, {'available': [], 'researchDone': []})
    for side in sides:
        if side['controller'] != 'human':
            continue
        for key in ('available', 'researchDone'):
            if key not in side and key == 'available':
                continue
            merged = list(seen[key])
            for item in side.get(key, []):
                if item not in merged:
                    merged.append(item)
            if merged:
                side[key] = merged
            seen[key] = merged


WORKER_ROLES = ('miner', 'tug', 'radar', 'repair')


def mission(faction, order, slug, title, briefing, map_id, sides, units, structures, objectives, triggers,
            time_limit=None, relations=(), neutral=(), epilogue=None, debrief=None, first_loss=None):
    """first_loss: (text, who) for a line when the player's starting army loses its first unit.
    Untagged fighting units the player starts with are tagged 'army' for it."""
    campaign = 'human' if faction == 'human' else 'alien'
    grow_roster(campaign, sides)
    if first_loss:
        workers = {ROLE[faction][r] for r in WORKER_ROLES}
        army = [u for u in units if u['side'] == 1 and 'tag' not in u and u['unitType'] not in workers
                and not u['unitType'].endswith('_packed')]
        for u in army:
            u['tag'] = 'army'
        text, who = first_loss
        triggers = list(triggers) + [T('rFirstLoss', {'t': 'unitsAlive', 'tag': 'army', 'op': '<=', 'count': len(army) - 1},
                                       msg(text, faction, who))]
    m = {
        'id': f'mission.{campaign}.{order:02d}_{slug}', 'campaign': campaign, 'order': order, 'title': title,
        'briefing': briefing, 'mapId': map_id, 'sides': sides, 'units': units, 'structures': structures,
        'objectives': [{'id': i, 'text': t, 'kind': k} for i, t, k in objectives], 'triggers': triggers,
        'placeholder': False,
    }
    if time_limit:
        m['timeLimitSec'] = time_limit
    if epilogue:
        m['epilogue'] = epilogue
    if debrief:
        m['debrief'] = debrief
    # Sides without an AI default to neutral; every enemy side here fights the player from the start.
    # `neutral` sides start out of the fight (a trigger may turn them later); `relations` adds more.
    m['relations'] = [r for side in sides
                      if side['controller'] != 'human' and side.get('team', side['player']) != 1
                      and side['player'] not in neutral
                      for r in ({'a': 1, 'b': side['player'], 'relation': 'hostile'},
                                {'a': side['player'], 'b': 1, 'relation': 'hostile'})] + list(relations)
    MISSIONS.append(m)


def spread(cx, cz, n, gap=4.0):
    """n positions in a small block around a centre."""
    cols = max(1, math.ceil(math.sqrt(n)))
    out = []
    for i in range(n):
        out.append((round(cx + (i % cols - (cols - 1) / 2) * gap, 1), round(cz + (i // cols - (cols - 1) / 2) * gap, 1)))
    return out


# ---------------------------------------------------------------- act 1

def built(side, structure, count=1, x=None, z=None, radius=None):
    c = {'t': 'structureBuilt', 'side': side, 'structureType': structure, 'count': count}
    if radius is not None:
        c.update({'x': x, 'z': z, 'radius': radius})
    return c


def owns(unit, count=1, side=1):
    return {'t': 'unitsAlive', 'side': side, 'unitType': unit, 'op': '>=', 'count': count}


def all_of(*conds):
    return {'t': 'and', 'conds': list(conds)}


def any_of(*conds):
    return {'t': 'or', 'conds': list(conds)}


def obj_done(id_):
    return {'t': 'objectiveDone', 'id': id_}


def gone(tag):
    return {'t': 'unitDestroyed', 'tag': tag}


def pad_lost(f, objective=None, reason='padLost'):
    do = ([failed(objective)] if objective else []) + [{'t': 'lose', 'reason': reason}]
    return T('padLost', {'t': 'allDestroyed', 'side': 1, 'unitType': ROLE[f]['pad']}, *do)


PRESSURE_CALL = {
    'human': ('They are massing for a counter-attack. The longer we wait, the bigger it gets.', 'ops'),
    'alien': ('The Terrans gather to strike back. Every moment we wait, they grow.', 'ops'),
}


def pressure(f, frm, target, start=300, every=75, waves=8, cond=None, side=2, roles=None, text=None):
    """Counter-attacks that grow until a player who does nothing is overrun: no hidden clock, just an
    enemy that keeps coming. Wave i brings 2 + i of the first role, a heavy every third wave and a
    missile tank from the third wave on. `cond` (for example "their pad still stands") stops the
    waves once the player has dealt with their source. Each wave drives at `target`."""
    E = ROLE[OTHER[f]]
    roles = roles or ('light', 'heavy', 'missile')
    out = []
    for i in range(waves):
        tag = f'press{i + 1}'
        acts = []
        if i == 0:
            line, who = text or PRESSURE_CALL[f]
            acts.append(msg(line, f, who))
        x, z = frm
        acts.append(spawn(side, E[roles[0]], 2 + i, x, z, tag=tag))
        if i % 3 == 2 or i >= 6:
            acts.append(spawn(side, E[roles[1]], 1 + i // 4, x + 4, z + 4, tag=tag))
        if i >= 2 and len(roles) > 2:
            acts.append(spawn(side, E[roles[2]], 1, x - 4, z - 4, tag=tag))
        acts.append(attack(tag, *target))
        when = at(start + i * every)
        out.append(T(tag, all_of(when, cond) if cond else when, *acts))
    return out


def act1_human():
    f, e = 'human', 'alien'
    R, E = ROLE[f], ROLE[e]
    lx, lz = LAND
    ox, oz = OUTPOST
    face = heading_to(lx, lz, ox, oz)

    # 1: one objective, a handful of weak enemies, nothing to build. About five minutes.
    mission(f, 1, 'signal_lost', 'Signal Lost',
            'Last night a rift tore open in the sky over Vesper. An hour later Halden outpost went silent. '
            'Take four Lancers north-east and find out why.',
            'map.c_halden',
            [player_side(f, 0, available=[]), enemy_side(e)],
            [U(1, R['light'], x, z, face) for x, z in spread(lx, lz, 4)]
            + [U(2, E['scout'], x, z, -face) for x, z in [(ox - 6, oz + 4), (ox + 4, oz - 6), (ox + 2, oz + 6)]],
            [],
            [('reach', 'Reach Halden outpost', 'primary'), ('clear', 'Destroy the three machines at the outpost', 'primary')],
            [
                T('intro', at(0), msg('Halden is north-east. Stay together and keep your eyes open.', f)),
                hint_at(4, 'Tap All army, then tap the ground to move.'),
                *pressure(f, OUTPOST, LAND, start=240, every=60, waves=6, roles=('scout', 'light', 'light'),
                           text=('More machines are crawling out of Halden. We cannot just sit here.', 'field')),
                say_at(9, 'Still nothing from Halden. Not even a carrier tone.', f, 'ops'),
                T('reach', area(1, ox, oz, 16), done('reach'),
                  msg('Contact! Machines on the outpost, and they are shooting!', f, 'field')),
                hint_at(14, 'Tap an enemy to attack it. Tanks also fire on their own.'),
                enemies_left(f, 2, 1, 'One left. Finish it!'),
                T('clear', {'t': 'allDestroyed', 'side': 2},
                  msg('Outpost clear. No colonists, Colonel. Just wreckage.', f, 'field'), done('clear')),
            ],
            first_loss=('Lancer down! Keep together!', 'field'),
            debrief='Halden is ours again, and now we know the rift brought company. We need ore and '
                    'reinforcements before they come back.')

    # 2: the economy under pressure: raiders go for the miners, not the pad.
    fields = [(-70, 34), (-72, 62), (-38, 66)]
    mission(f, 2, 'ore_line', 'Ore Line',
            'The machines at Halden came through the rift. We are calling them Arcadians, and there are more. '
            'Their raiders hunt our miners: get two crews digging and beat back every raid.',
            'map.c_halden',
            [player_side(f, 150, available=avail(f, 'light', 'scout', 'miner', 'tug')), enemy_side(e)],
            [U(1, R['light'], lx + 6, lz - 4, face), U(1, R['light'], lx + 2, lz - 8, face),
             U(1, R['miner'], lx - 6, lz - 2, face), U(1, R['tug'], lx - 4, lz + 4, face)],
            [S(1, R['pad'], lx, lz)],
            [('crews', 'Get two mining crews working: two Prospectors and two Haulers', 'primary'),
             ('raids', 'Beat the three raids on the ore line', 'primary'),
             ('pad', 'Keep your landing pad', 'primary')],
            [
                T('intro', at(0), msg('Every fight costs ore. Get the Prospectors digging and guard the fields.', f)),
                hint_at(4, 'Tap the Prospector, then an ore field. Haulers carry the ore home by themselves.'),
                *pressure(f, OUTPOST, LAND, start=360, roles=('scout', 'light', 'light')),
                T('crews', all_of(owns(R['miner'], 2), owns(R['tug'], 2)), done('crews'),
                  msg('Both crews digging. Ore is coming in.', f, 'ops')),
                T('r1', at(70), msg('Darters inbound, going for the miners!', f, 'field'),
                  spawn(2, E['scout'], 2, ox - 10, oz + 10, tag='r1'), attack('r1', *fields[0])),
                T('r2', at(190), msg('More raiders from the west. They want our ore line.', f, 'ops'),
                  spawn(2, E['scout'], 3, -74, -20, tag='r2'), spawn(2, E['light'], 1, -70, -24, tag='r2'),
                  attack('r2', *fields[1])),
                T('r3', at(320), msg('Big group from the south-east. Here they come!', f, 'field'),
                  spawn(2, E['light'], 3, 20, 70, tag='r3'), spawn(2, E['scout'], 2, 26, 66, tag='r3'),
                  attack('r3', *fields[2])),
                T('raids', all_of(gone('r1'), gone('r2'), gone('r3')), done('raids')),
                pad_lost(f, 'pad'),
                T('padKept', all_of(obj_done('crews'), obj_done('raids')),
                  msg('That was the last of them. Halden can feed itself now.', f), done('pad')),
            ],
            first_loss=('Lancer down! Keep them off the miners!', 'field'),
            debrief='The ore line held, and the first reinforcements are on their way down. Next they will '
                    'come for Halden outpost itself.')

    # 3: hold out, with the first defence tower.
    tower = 'Bastion Gun'
    mission(f, 3, 'dig_in', 'Dig In',
            f'Arcadian raiders are probing Halden outpost. Hold it for six minutes. A {tower} is now in Build: '
            'place it where the raids come in.',
            'map.c_halden',
            [player_side(f, 450, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret'),
                         research_done=research(f, 'towers')), enemy_side(e)],
            [U(1, R['light'], ox - 8, oz + 8, -face), U(1, R['light'], ox - 2, oz + 10, -face),
             U(1, R['light'], ox - 10, oz + 2, -face), U(1, R['miner'], ox + 8, oz + 4), U(1, R['tug'], ox + 6, oz + 8)],
            [S(1, R['pad'], ox, oz)],
            [('hold', 'Hold the outpost for 6 minutes', 'primary')],
            [
                T('intro', at(0), msg('They want the outpost back. First raid in one minute.', f)),
                hint_at(4, f'Buy a {tower} in Build and place it facing south-west.'),
                T('w1', at(60), msg('Two Darters, south-west. Here they come.', f, 'field'),
                  spawn(2, E['scout'], 2, lx, lz, tag='w1'), attack('w1', ox, oz)),
                T('w2', at(140), msg('Second group, coming in from the west.', f, 'ops'),
                  spawn(2, E['scout'], 2, -70, -40, tag='w2'), spawn(2, E['light'], 1, -66, -44, tag='w2'),
                  attack('w2', ox, oz)),
                say_at(180, 'Three minutes down. Three to go.', f, 'ops'),
                T('w3', at(220), msg('Big group on the landing field road. Four Lumens!', f, 'field'),
                  spawn(2, E['light'], 4, lx + 6, lz - 6, tag='w3'), attack('w3', ox, oz)),
                T('w4', at(300), msg('From the south too! Turn the guns!', f, 'field'),
                  spawn(2, E['light'], 3, 20, 70, tag='w4'), spawn(2, E['scout'], 2, 26, 66, tag='w4'),
                  attack('w4', ox, oz)),
                pad_lost(f, 'hold'),
                T('held', at(360), msg('Six minutes. Halden holds. Well done, all of you.', f), done('hold')),
            ],
            first_loss=('Lost one! Keep them off the pad!', 'field'),
            debrief='Halden held. They will go round it next time, so we need to know where they are landing.')

    # 4: the first enemy base. Halden held, so they landed on the old field behind it.
    mission(f, 4, 'first_strike', 'First Strike',
            'Halden held, so they went round it: while we were busy at the outpost, the Arcadians dropped a '
            'Landing Ring on our old landing field. Burn it, and keep the supply Hauler alive.',
            'map.c_halden',
            [player_side(f, 900, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret'),
                         research_done=research(f, 'towers')),
             enemy_side(e, 'ai', ore=200, metal=50, difficulty='easy')],
            [U(1, R['light'], ox - 6, oz + 8, -face), U(1, R['light'], ox - 10, oz + 4, -face),
             U(1, R['light'], ox - 2, oz + 12, -face), U(1, R['tug'], ox + 8, oz - 2, -face, tag='vip'),
             U(1, R['miner'], ox + 10, oz + 4, -face),
             U(2, E['light'], lx + 4, lz - 2, face), U(2, E['light'], lx + 2, lz - 4, face)],
            [S(1, R['pad'], ox, oz), S(1, R['turret'], ox - 16, oz + 6), S(2, E['pad'], lx, lz)],
            [('base', 'Destroy the Arcadian Landing Ring on the old landing field', 'primary'),
             ('vip', 'Keep the supply Hauler alive', 'primary'),
             ('gun', 'Keep a Bastion Gun standing at the outpost', 'optional')],
            [
                T('intro', at(0), msg('They are sitting on our old landing field. Burn them off it.', f)),
                hint_at(4, 'Keep the supply Hauler back at the outpost, away from the fighting.'),
                contact(f, ox, oz, 30, 'Lumens at the wire!'),
                T('wave', at(180), msg('More of them landing on the old field, heading our way.', f, 'ops'),
                  spawn(2, E['light'], 3, lx, lz, tag='wave', drop=True), attack('wave', ox, oz)),
                T('vipLost', gone('vip'), failed('vip'), {'t': 'lose', 'reason': 'vipLost'}),
                T('gunLost', {'t': 'not', 'cond': built(1, R['turret'], 1, ox, oz, 30)}, failed('gun'),
                  msg('They took out the Bastion Gun!', f, 'field')),
                T('baseDown', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('Their Ring is down! The old field is ours again!', f, 'field'),
                  done('base'), done('vip'), done('gun')),
            ],
            first_loss=('Lancer down! They hit harder than they look.', 'field'),
            debrief='Both fields are ours and the supply line is open. Now we find the eyes that keep '
                    'spotting our convoys.')

    # 5: scouting with radar to find hidden posts.
    sx, sz = RIDGE_START
    post = E['tower_radar']
    mission(f, 5, 'blind_ridge', 'Blind Ridge',
            'Three hidden Arcadian posts in these hills are watching our supply roads, and each has a guard. A '
            'Watchman radar truck can spot them from far off. Find and destroy all three.',
            'map.c_blind_ridge',
            [player_side(f, 600, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret', 'radar', 'tower_radar'),
                         research_done=research(f, 'towers', 'sensors')), enemy_side(e)],
            [U(1, R['light'], x, z, -0.7) for x, z in spread(sx + 8, sz - 8, 4)]
            + [U(1, R['radar'], sx + 2, sz - 2, -0.7), U(1, R['miner'], sx - 6, sz + 2), U(1, R['tug'], sx - 2, sz + 6)]
            + [U(2, E['light'], px + 5, pz + 5) for px, pz in RIDGE_POSTS]
            + [U(2, E['scout'], px - 5, pz + 5) for px, pz in RIDGE_POSTS[1:]],
            [S(1, R['pad'], sx, sz)] + [S(2, post, px, pz) for px, pz in RIDGE_POSTS],
            [('posts', 'Destroy the three hidden posts', 'primary')],
            [
                T('intro', at(0), msg('Three posts hide in these hills. Find them before they find our convoys.', f)),
                hint_at(4, 'Move the Watchman ahead. It spots enemies far beyond your guns.'),
                *pressure(f, (60, -50), (sx, sz), start=300, cond=built(2, post)),
                T('post1', standing(2, post, 3), msg('One post off the air. Two left.', f, 'ops')),
                T('post2', standing(2, post, 2), msg('Second post gone. One left.', f, 'ops')),
                T('patrol', at(240), msg('Patrol coming down the middle. Two Lumens.', f, 'field'),
                  spawn(2, E['light'], 2, 0, 0, tag='patrol'), attack('patrol', sx, sz)),
                T('posts', {'t': 'allDestroyed', 'side': 2, 'unitType': post},
                  msg('Last post down. They are blind out here now.', f, 'field'), done('posts')),
            ],
            first_loss=('Lancer down! Watch the ridgelines!', 'field'),
            debrief='Without those posts they cannot see our roads. Time to send something big down one: '
                    'the relay needs guarding.')

    # 6: heavy tanks, an escort.
    rx, rz = ROAD_START
    vx, vz = RELAY
    mission(f, 6, 'heavy_metal', 'Heavy Metal',
            'The relay station at the end of the road links the colonies to orbit. Two Bulwark heavy tanks are '
            'going to guard it, but ambushes wait in the gaps between the ridges. Get both Bulwarks there.',
            'map.c_relay_road',
            [player_side(f, 700, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret', 'radar', 'heavy'),
                         research_done=research(f, 'heavy', 'sensors')), enemy_side(e)],
            [U(1, R['heavy'], rx + 6, rz - 6, -0.785, tag='convoy'), U(1, R['heavy'], rx + 2, rz - 10, -0.785, tag='convoy')]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(rx + 10, rz - 2, 3)]
            + [U(1, R['miner'], rx - 6, rz + 2), U(1, R['tug'], rx - 2, rz + 6)],
            [S(1, R['pad'], rx, rz), S(1, R['tower_radar'], vx + 4, vz - 4)],
            [('relay', 'Bring both Bulwarks to the relay station', 'primary'),
             ('convoy', 'Keep both Bulwarks alive', 'primary')],
            [
                T('intro', at(0), msg('Two Bulwarks for the relay. Get them there in one piece.', f)),
                hint_at(4, 'Send the Lancers ahead to spring the ambushes before the Bulwarks arrive.'),
                *pressure(f, (vx, vz - 8), (rx, rz), start=300, text=('They know the Bulwarks are sitting at the start. They are coming to us.', 'ops')),
                T('amb1', area(1, -30, 30, 18), msg('Ambush in the first gap!', f, 'field'),
                  spawn(2, E['light'], 2, -14, 2, tag='amb1'), spawn(2, E['scout'], 2, -40, 12, tag='amb1'),
                  attack('amb1', -30, 30)),
                T('amb2', area(1, 10, -10, 18), msg('More of them at the second gap!', f, 'field'),
                  spawn(2, E['light'], 3, 30, 4, tag='amb2'), spawn(2, E['missile'], 1, 0, -26, tag='amb2'),
                  attack('amb2', 10, -10)),
                T('amb3', area(1, 50, -50, 18), msg('Heavy contact near the relay. An Aegis!', f, 'ops'),
                  spawn(2, E['heavy'], 1, 78, -48, tag='amb3'),
                  spawn(2, E['light'], 2, 50, -80, tag='amb3'), attack('amb3', 50, -50)),
                T('lost', {'t': 'unitsAlive', 'tag': 'convoy', 'op': '<=', 'count': 1}, failed('convoy'),
                  {'t': 'lose', 'reason': 'convoyLost'}),
                T('arrived', {'t': 'unitEscorted', 'tag': 'convoy', 'x': vx, 'z': vz, 'radius': 12},
                  msg('Both Bulwarks at the relay. Orbit can hear us again.', f), done('relay'), done('convoy')),
            ],
            first_loss=('Lancer down! Keep the road clear for the Bulwarks!', 'field'),
            debrief='The relay is guarded and orbit can hear us again. Now we take the fight to their nest in '
                    'Kessra Valley.')

    # 7: act 1 finale, a full match against an easy enemy. The Bulwark lands at three minutes, so
    # an attack at once meets two guns with light tanks only.
    hx, hz = VALLEY_HOME
    ex, ez = VALLEY_ENEMY
    mission(f, 7, 'landfall_broken', 'Landfall Broken',
            'Every raid on Halden comes from the Arcadian landing nest in Kessra Valley. Javelin missile tanks are '
            'now in Build, and a Bulwark lands in three minutes. Break the nest.',
            'map.c_kessra_valley',
            [player_side(f, 800, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret', 'radar', 'tower_radar',
                                                 'heavy', 'station', 'missile'),
                         research_done=research(f, 'heavy', 'sensors')),
             enemy_side(e, 'ai', ore=300, metal=0, difficulty='easy')],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 8, hz - 8, 6)]
            + [U(1, R['miner'], hx - 8, hz + 2), U(1, R['tug'], hx - 4, hz + 8), U(1, R['radar'], hx + 2, hz - 4)]
            + [U(2, E['light'], x, z, 2.356) for x, z in spread(ex - 8, ez + 8, 3)]
            + [U(2, E['miner'], ex + 6, ez - 4), U(2, E['tug'], ex + 2, ez - 8)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], ex, ez), S(2, E['turret'], ex - 22, ez + 4),
             S(2, E['turret'], ex + 4, ez + 22)],
            [('pad', 'Destroy the Arcadian Landing Ring', 'primary')],
            [
                T('intro', at(0), msg('Every raid on Halden starts in this valley. Mine, build up, then strike.', f)),
                hint_at(4, 'The valley has two ways in, and each is covered by a gun.'),
                contact(f, hx, hz, 35, 'Lumens coming up the valley!'),
                T('heavy', at(180), msg('A Bulwark is coming down at your pad. Use it.', f, 'ops'),
                  spawn(1, R['heavy'], 1, hx + 14, hz - 2, drop=True)),
                T('gun1', standing(2, E['turret'], 2), msg('One of their guns is down!', f, 'field')),
                T('pad', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('Their Ring is burning! Kessra is broken!', f, 'field'), done('pad')),
            ],
            first_loss=('Lancer down! Wait for the others!', 'field'),
            debrief='The Kessra nest is ash. But the rift still hangs over Vesper, and we have to dig in for a '
                    'long war.')


def act1_alien():
    f, e = 'alien', 'human'
    R, E = ROLE[f], ROLE[e]
    lx, lz = LAND
    ox, oz = OUTPOST

    # 1: the seeds fall in the north-west hills and strike a Terran survey camp on the landing field.
    # Its Radar Tower calls a relief drop if it still stands after 100 s.
    nx, nz = -62, -58
    face = heading_to(nx, nz, lx, lz)
    mission(f, 1, 'first_seed', 'First Seed',
            'The rift is open, and the first seeds of the swarm have fallen on Vesper. Wake, young brood-mind. '
            'A Terran survey camp lies south of you; its tower sees us. Put out its eye.',
            'map.c_halden',
            [player_side(f, 0, available=[]), enemy_side(e)],
            [U(1, R['light'], x, z, face) for x, z in spread(nx + 4, nz, 3)]
            + [U(1, R['scout'], x, z, face) for x, z in spread(nx - 6, nz + 6, 3)]
            + [U(2, E['light'], lx + 8, lz - 8, -face), U(2, E['scout'], lx - 8, lz - 6, -face),
               U(2, E['scout'], lx + 6, lz + 8, -face)],
            [S(2, E['tower_radar'], lx, lz)],
            [('mast', 'Destroy the survey camp\'s Radar Tower', 'primary'), ('clear', 'Destroy its guards', 'primary')],
            [
                T('intro', at(0), msg('Wake, little one. A Terran camp lies south. Its tower sees us.', f)),
                hint_at(4, 'Tap All army, then tap the ground to move. Darters are the fast ones.'),
                *pressure(f, LAND, (nx, nz), start=240, every=60, waves=6, roles=('scout', 'light', 'light'),
                           cond=built(2, E['tower_radar']),
                           text=('While that tower stands, their hunters keep coming.', 'cmd')),
                T('warn', all_of(at(60), built(2, E['tower_radar'])),
                  msg('Their tower is calling the sky. Silence it, quickly.', f)),
                T('relief', all_of(at(100), built(2, E['tower_radar'])),
                  msg('Their tower called the sky. More are falling!', f, 'field'),
                  spawn(2, E['light'], 2, lx + 4, lz + 4, tag='relief', drop=True)),
                T('mast', {'t': 'allDestroyed', 'side': 2, 'unitType': E['tower_radar']},
                  msg('The tower is dark. They are deaf now.', f, 'field'), done('mast')),
                T('clear', all_of(obj_done('mast'), {'t': 'unitsAlive', 'side': 2, 'op': '<=', 'count': 0}),
                  msg('The camp is silent. The field is ours.', f, 'field'), done('clear')),
            ],
            first_loss=('A seed is lost. Do not scatter!', 'field'),
            debrief='The Terrans\' eye is put out, and their landing field is ours to feed on. Now the brood '
                    'must eat.')

    # 2: feed and grow, and take the middle field from a Terran mining crew.
    mx, mz = 6, 8
    face = heading_to(lx, lz, ox, oz)
    mission(f, 2, 'feeding_ground', 'Feeding Ground',
            'The swarm is hungry, and Vesper is rich. A Terran mining crew is eating the middle field: kill it, '
            'and grow the brood to twelve before their raiders come.',
            'map.c_halden',
            [player_side(f, 150, available=avail(f, 'light', 'scout', 'miner', 'tug')), enemy_side(e)],
            [U(1, R['light'], lx + 6, lz - 4, face), U(1, R['light'], lx + 2, lz - 8, face),
             U(1, R['scout'], lx + 10, lz, face), U(1, R['scout'], lx + 10, lz - 8, face),
             U(1, R['miner'], lx - 6, lz - 2, face), U(1, R['tug'], lx - 4, lz + 4, face)]
            + [U(2, E['miner'], mx - 6, mz - 4, tag='crew'), U(2, E['tug'], mx - 8, mz + 4, tag='crew'),
               U(2, E['light'], mx - 12, mz - 2), U(2, E['scout'], mx - 4, mz - 10)],
            [S(1, R['pad'], lx, lz)],
            [('crew', 'Destroy the Terran mining crew in the middle field', 'primary'),
             ('brood', 'Grow the brood to twelve units', 'primary'),
             ('ring', 'Keep your Landing Ring', 'primary')],
            [
                T('intro', at(0), msg('Feed, little one. The Terrans dig in the middle field. That ore is ours.', f)),
                hint_at(4, 'Tap a Sifter, then an ore field. Ferriers carry the ore home.'),
                T('raid1', at(120), msg('Terran scouts from the north-east!', f, 'field'),
                  spawn(2, E['scout'], 2, ox - 10, oz + 10, tag='raid1'), attack('raid1', lx, lz)),
                T('raid2', at(260), msg('More come down the lane. Lancers this time.', f, 'ops'),
                  spawn(2, E['light'], 2, ox - 10, oz + 10, tag='raid2'), spawn(2, E['scout'], 1, ox - 4, oz + 14, tag='raid2'),
                  attack('raid2', lx, lz)),
                T('crew', gone('crew'), msg('Their diggers are scrap. The middle field is ours.', f, 'field'), done('crew')),
                T('brood', {'t': 'unitsAlive', 'side': 1, 'op': '>=', 'count': 12},
                  msg('Twelve strong. The brood feels itself growing.', f, 'ops'), done('brood')),
                pad_lost(f, 'ring'),
                T('ringKept', all_of(obj_done('crew'), obj_done('brood')), done('ring')),
            ],
            first_loss=('One of ours is down. They bite back.', 'field'),
            debrief='The brood is fed and strong. Now we take the outpost before the Terrans can dig in.')

    # 3: the assault side of Dig In: the brood attacks the outpost the Terrans hold, against the clock.
    face = heading_to(lx, lz, ox, oz)
    mission(f, 3, 'thorns', 'Thorns',
            'The Terrans are digging in at Halden outpost, and their relief lands in eight minutes. Break their '
            'landing pad before it does. Lumens and Darters are ready, and a Sentinel can guard the Ring.',
            'map.c_halden',
            [player_side(f, 450, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret'),
                         research_done=research(f, 'towers')), enemy_side(e)],
            [U(1, R['light'], x, z, face) for x, z in spread(lx + 10, lz - 8, 4)]
            + [U(1, R['scout'], x, z, face) for x, z in spread(lx + 2, lz - 14, 3)]
            + [U(1, R['miner'], lx - 6, lz - 2), U(1, R['tug'], lx - 4, lz + 4)]
            + [U(2, E['light'], x, z, -face) for x, z in [(ox - 10, oz + 6), (ox - 6, oz + 10), (ox + 4, oz + 12)]]
            + [U(2, E['scout'], ox + 10, oz - 2, -face)],
            [S(1, R['pad'], lx, lz), S(2, E['pad'], ox, oz), S(2, E['turret'], ox - 16, oz + 4),
             S(2, E['turret'], ox - 2, oz + 16)],
            [('pad', 'Destroy the outpost\'s landing pad within 8 minutes', 'primary')],
            [
                T('intro', at(0), msg('The outpost must fall before their relief lands. Eight minutes.', f)),
                hint_at(4, 'A Sentinel can guard the Ring while the brood marches.'),
                say_at(120, 'Their pad hums. Six minutes, little one.', f, 'ops'),
                T('raid', at(150), msg('Outriders slipping past us, going for the Ring!', f, 'field'),
                  spawn(2, E['scout'], 2, 20, 70, tag='raid'), attack('raid', lx, lz)),
                T('relief', at(240), msg('Two more Lancers fell from their sky. Hurry.', f, 'ops'),
                  spawn(2, E['light'], 2, ox + 4, oz - 10, tag='relief', drop=True)),
                say_at(360, 'Two minutes. Break it now!', f),
                T('gun1', standing(2, E['turret'], 2), msg('One gun is silent!', f, 'field')),
                T('pad', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('Their pad is broken! The outpost is ours!', f, 'field'), done('pad')),
            ],
            time_limit=8 * 60,
            first_loss=('A Lumen falls. Their guns reach far.', 'field'),
            debrief='Halden outpost is ours. The survivors are loading their stores to run, and we will not '
                    'let them.')

    # 4: a fleeing convoy. Haulers drive from the outpost to the far road; destroy them before they get there.
    face = heading_to(lx, lz, ox, oz)
    convoy_from, convoy_to = (OUTPOST[0], OUTPOST[1]), (-70, -66)
    mission(f, 4, 'prey', 'Prey',
            'The outpost fell, but its survivors slipped out with the stores on three Haulers. They are running '
            'for the north-west road. Catch them and destroy all three.',
            'map.c_halden',
            [player_side(f, 300, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret'),
                         research_done=research(f, 'towers')), enemy_side(e)],
            [U(1, R['scout'], x, z, face) for x, z in spread(lx + 4, lz - 4, 4)]
            + [U(1, R['light'], x, z, face) for x, z in spread(lx - 4, lz + 2, 2)]
            + [U(1, R['miner'], lx - 8, lz + 6), U(1, R['tug'], lx - 10, lz + 2)]
            + [U(2, E['tug'], x, z, 3.0, tag='convoy') for x, z in spread(convoy_from[0], convoy_from[1], 3, 5)]
            + [U(2, E['light'], x, z, 3.0, tag='escort') for x, z in [(convoy_from[0] - 8, convoy_from[1]),
                                                                        (convoy_from[0], convoy_from[1] - 8)]],
            [S(1, R['pad'], lx, lz)],
            [('convoy', 'Destroy the three Haulers', 'primary'),
             ('escape', 'Let none of them reach the north-west road', 'primary')],
            [
                # The road is shown at the start so the player knows where the convoy is going.
                T('intro', at(0), msg('Darters are fast. Send them ahead to cut the convoy off.', f),
                  reveal(convoy_to[0], convoy_to[1], 12, 60)),
                hint_at(4, 'The lit spot in the north-west is the road they are running for.'),
                # The convoy moves in legs and stops to regroup, so a player has about four minutes.
                T('leg1', at(40), msg('The prey is moving west. It stops to regroup.', f, 'ops'),
                  attack('convoy', 20, -60), attack('escort', 20, -60)),
                T('leg2', at(120), attack('convoy', -15, -45), attack('escort', -15, -45)),
                T('leg3', at(200), msg('They run again! Catch them before the road!', f, 'field'),
                  attack('convoy', -45, -65), attack('escort', -45, -65)),
                T('leg4', at(270), msg('Last stretch. They can see the road.', f, 'ops'),
                  attack('convoy', convoy_to[0], convoy_to[1]), attack('escort', convoy_to[0], convoy_to[1])),
                T('kill1', {'t': 'unitsAlive', 'tag': 'convoy', 'op': '<=', 'count': 2},
                  msg('One Hauler burns!', f, 'field')),
                T('escaped', {'t': 'unitEscorted', 'tag': 'convoy', 'x': convoy_to[0], 'z': convoy_to[1], 'radius': 10},
                  failed('escape'), {'t': 'lose', 'reason': 'convoyEscaped'}),
                T('caught', gone('convoy'), msg('The last one burns. Their stores are ours.', f),
                  done('convoy'), done('escape')),
            ],
            first_loss=('A Darter falls. Their escort bites!', 'field'),
            debrief='Their stores are ours, and the colonies go hungry. Now we find the ears that listen to our '
                    'feeding grounds.')

    # 5: the posts mirror Blind Ridge from the other side of the hills, against a clock.
    sx, sz = 62, -50
    posts = [(-66, 62), (-58, -58), (58, 52)]
    post = E['tower_radar']
    mission(f, 5, 'eyes_of_the_brood', 'Eyes of the Brood',
            'Three Terran listening posts hide in these hills, and their next convoy passes in twelve minutes. '
            'Destroy all three before it does. A Seer can see them from far off.',
            'map.c_blind_ridge',
            [player_side(f, 600, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret', 'radar', 'tower_radar'),
                         research_done=research(f, 'towers', 'sensors')), enemy_side(e)],
            [U(1, R['light'], x, z, 2.4) for x, z in spread(sx - 10, sz + 10, 4)]
            + [U(1, R['radar'], sx - 4, sz + 4, 2.4), U(1, R['miner'], sx + 8, sz - 2), U(1, R['tug'], sx + 4, sz - 8)]
            + [U(2, E['heavy'], posts[0][0] + 6, posts[0][1] - 6)]
            + [U(2, E['scout'], posts[1][0] + 6, posts[1][1] + 4), U(2, E['scout'], posts[1][0] - 4, posts[1][1] + 6)]
            + [U(2, E['light'], posts[2][0] - 6, posts[2][1] - 6)],
            [S(1, R['pad'], sx, sz)] + [S(2, post, px, pz) for px, pz in posts] + [S(2, E['turret'], posts[2][0] - 10, posts[2][1] - 2)],
            [('posts', 'Destroy the three listening posts within 12 minutes', 'primary')],
            [
                T('intro', at(0), msg('Three Terran ears hide in these hills. Twelve minutes until their convoy.', f)),
                hint_at(4, 'Send the Seer ahead. It sees far beyond the Lumens.'),
                T('post1', standing(2, post, 3), msg('One ear torn off! They will send hunters.', f, 'field'),
                  spawn(2, E['light'], 2, 0, 0, tag='hunters'), attack('hunters', sx, sz)),
                T('post2', standing(2, post, 2), msg('Two are deaf. One listens still.', f, 'ops')),
                say_at(360, 'Six minutes left. The convoy is loading.', f, 'ops'),
                say_at(600, 'Two minutes, little one!', f),
                T('posts', {'t': 'allDestroyed', 'side': 2, 'unitType': post},
                  msg('All three are deaf. The convoy rolls blind.', f, 'field'), done('posts')),
            ],
            time_limit=12 * 60,
            first_loss=('A Lumen falls. Stay behind the Seer!', 'field'),
            debrief='Their convoy rolled blind and the brood fed well. Now the Aegis is ready to break their '
                    'checkpoint on the road.')

    # 6: heavy tanks, a breakthrough.
    rx, rz = ROAD_START
    vx, vz = RELAY
    guard = [(vx - 18, vz + 2), (vx - 2, vz + 18)]
    mission(f, 6, 'shell_and_spine', 'Shell and Spine',
            'The Terrans hold a checkpoint at the end of the road: two Bastion Guns and a Radar Tower. Bring '
            'your new Aegis tanks up the road and break it.',
            'map.c_relay_road',
            [player_side(f, 700, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret', 'radar', 'heavy'),
                         research_done=research(f, 'heavy', 'sensors')), enemy_side(e)],
            [U(1, R['heavy'], x, z, -0.785) for x, z in spread(rx + 6, rz - 8, 2)]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(rx + 10, rz - 2, 3)]
            + [U(1, R['miner'], rx - 6, rz + 2), U(1, R['tug'], rx - 2, rz + 6)]
            + [U(2, E['light'], vx - 10, vz + 10), U(2, E['light'], vx - 14, vz + 6), U(2, E['missile'], vx - 6, vz + 14)],
            [S(1, R['pad'], rx, rz), S(2, E['turret'], *guard[0]), S(2, E['turret'], *guard[1]),
             S(2, E['tower_radar'], vx, vz)],
            [('guns', 'Destroy both Bastion Guns', 'primary'), ('radar', 'Destroy the Radar Tower', 'primary')],
            [
                T('intro', at(0), msg('Aegis shrug off gunfire. Lead with them; keep the Lumens behind.', f)),
                hint_at(4, 'Select the two Aegis and move them first. The Lumens follow.'),
                *pressure(f, (vx - 4, vz - 8), (rx, rz), start=300, cond=built(2, E['tower_radar']),
                           text=('Their tower calls for help. Break it before help comes for us.', 'cmd')),
                T('amb1', area(1, -30, 30, 18), msg('Lancers in the gap! An ambush!', f, 'field'),
                  spawn(2, E['light'], 2, -14, 2, tag='amb1'), attack('amb1', -30, 30)),
                T('amb2', area(1, 10, -10, 18), msg('More of them waiting at the second gap!', f, 'field'),
                  spawn(2, E['light'], 2, 30, 4, tag='amb2'),
                  spawn(2, E['scout'], 2, 0, -26, tag='amb2'), attack('amb2', 10, -10)),
                T('gun1', standing(2, E['turret'], 2), msg('One gun silenced!', f, 'field')),
                T('guns', {'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']}, done('guns')),
                T('radar', {'t': 'allDestroyed', 'side': 2, 'unitType': E['tower_radar']},
                  msg('Their tower is dark.', f, 'ops'), done('radar')),
                T('broken', all_of(obj_done('guns'), obj_done('radar')),
                  msg('The checkpoint is broken. The road is ours.', f)),
            ],
            first_loss=('A Lumen falls. Keep them behind the shells!', 'field'),
            debrief='The checkpoint is broken and the road lies open. At its end, in Kessra Valley, the '
                    'colonies land their supplies.')

    # 7: a full match from the valley side: the brood starts inside the ringed valley and the colony
    # sits in the open. While its Radar Tower stands, Lancers drop in every two minutes.
    hx, hz = VALLEY_ENEMY
    ex, ez = VALLEY_HOME
    radar = E['tower_radar']
    drops = [T(f'drop{i}', all_of(at(120 * i), built(2, radar)),
               *([msg('Something falls from their sky. Two more Lancers.', f, 'ops')] if i == 1 else []),
               spawn(2, E['light'], 2, ex + 12, ez - 8, tag=f'drop{i}', drop=True), attack(f'drop{i}', hx, hz))
             for i in range(1, 5)]
    mission(f, 7, 'root_and_ruin', 'Root and Ruin',
            'The colonies land their supplies at Kessra, and their Radar Tower calls new Lancers from the sky '
            'every two minutes. Flares are ready to grow. Tear down their Landing Pad.',
            'map.c_kessra_valley',
            [player_side(f, 800, available=avail(f, 'light', 'scout', 'miner', 'tug', 'turret', 'radar', 'tower_radar',
                                                 'heavy', 'station', 'missile'),
                         research_done=research(f, 'heavy', 'sensors')),
             enemy_side(e, 'ai', ore=200, metal=0, difficulty='easy')],
            [U(1, R['light'], x, z, 2.356) for x, z in spread(hx - 8, hz + 8, 5)]
            + [U(1, R['heavy'], hx - 14, hz + 2, 2.356)]
            + [U(1, R['miner'], hx + 8, hz - 2), U(1, R['tug'], hx + 4, hz - 8), U(1, R['radar'], hx - 2, hz + 4)]
            + [U(2, E['light'], x, z, -0.785) for x, z in spread(ex + 8, ez - 8, 2)]
            + [U(2, E['heavy'], ex + 14, ez - 2, -0.785), U(2, E['miner'], ex - 6, ez + 4), U(2, E['tug'], ex - 2, ez + 8)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], ex, ez), S(2, E['turret'], ex + 18, ez + 2),
             S(2, radar, ex - 4, ez - 20)],
            [('pad', 'Destroy the Terran Landing Pad', 'primary'),
             ('radar', 'Destroy the Radar Tower that calls their drops', 'optional')],
            [
                T('intro', at(0), msg('Their tower calls Lancers from the sky. Feed first, then swarm.', f)),
                hint_at(4, 'Destroy the Radar Tower first, and their drops stop.'),
                contact(f, hx, hz, 35, 'Terrans in the valley mouth!'),
                *drops,
                T('radar', {'t': 'allDestroyed', 'side': 2, 'unitType': radar},
                  msg('Their tower is dark. No more gifts from the sky.', f, 'ops'), done('radar')),
                T('pad', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('Their pad burns! The plains are open!', f, 'field'), done('pad')),
            ],
            first_loss=('A Lumen falls. Gather, then strike!', 'field'),
            debrief='The colony pad at Kessra is ash and the plains are open. Now the brood needs metal to '
                    'grow new forms.')


act1_human()
act1_alien()


# ---------------------------------------------------------------- act 2

ACT2_BASE = ('towers', 'sensors', 'heavy')
# The lab is not bought any more (research starts from a locked card); missions may still place one.
ACT2_UNITS = ('light', 'scout', 'miner', 'tug', 'turret', 'radar', 'tower_radar', 'heavy', 'station')
# The north-east corner of Quiet Fields, where the brood nests in the Arcadian act 2.
FIELDS_NEST = (66, -66)


def act2_human():
    f, e = 'human', 'alien'
    R, E = ROLE[f], ROLE[e]

    # 8: metal and the first research of the player's own, while the "quiet" breaks at once.
    hx, hz = FIELDS_HOME
    mission(f, 8, 'quiet_fields', 'Quiet Fields',
            'The Kessra nest is ash, but the rift still hangs over Vesper. We dig in for a long war: put a Metal '
            'Station on the seam by Tallis and research the Mender repair truck. Do not expect the quiet to last.',
            'map.c_quiet_fields',
            [player_side(f, 900, available=avail(f, *ACT2_UNITS, 'repair'), research_done=research(f, *ACT2_BASE)),
             enemy_side(e)],
            [U(1, R['light'], x, z, -0.7) for x, z in spread(hx + 10, hz - 10, 4)]
            + [U(1, R['heavy'], hx + 14, hz - 2, -0.7), U(1, R['miner'], hx - 10, hz - 4), U(1, R['tug'], hx + 4, hz + 10),
               U(1, R['tug'], hx + 8, hz + 8, tag='metalHauler')],
            [S(1, R['pad'], hx, hz), S(1, R['lab'], hx - 12, hz + 10)],
            [('station', 'Build a Metal Station', 'primary'), ('research', 'Research the Mender', 'primary'),
             ('raid', 'Break all three raids', 'optional')],
            [
                T('intro', at(0), msg('Metal pays for research. Get a Metal Station on the seam.', f)),
                hint_at(4, 'Buy a Metal Station; it drives to the metal seam by itself.'),
                *pressure(f, (66, -66), (hx, hz), start=330),
                T('station', built(1, R['station']), done('station'),
                  hint('Send the spare Hauler to the station, then tap the locked Mender in Build.')),
                T('r1', at(60), msg('So much for quiet. Darters heading for the seam!', f, 'field'),
                  spawn(2, E['scout'], 2, 70, -10, tag='r1'), attack('r1', -42, 72)),
                T('r2', at(150), msg('Bigger group from the east. They know what we are doing.', f, 'ops'),
                  spawn(2, E['scout'], 3, 70, -10, tag='r2'), spawn(2, E['light'], 1, 74, -4, tag='r2'),
                  attack('r2', hx, hz)),
                T('r3', at(240), msg('Third group! Lumens and a Flare!', f, 'field'),
                  spawn(2, E['light'], 2, 30, 80, tag='r3'), spawn(2, E['missile'], 1, 36, 80, tag='r3'),
                  attack('r3', -42, 72)),
                T('raid', all_of(gone('r1'), gone('r2'), gone('r3')), done('raid')),
                T('haulerLost', gone('metalHauler'), msg('We lost the metal Hauler! Research stalls without one.', f, 'ops')),
                T('research', {'t': 'researchDone', 'side': 1, 'node': f'research.{f}.field_repair'},
                  msg('Mender plans are through. Field repairs from now on.', f, 'ops'), done('research')),
                pad_lost(f),
            ],
            first_loss=('Lancer down! Keep them off the station!', 'field'),
            debrief='Menders in the field and metal in the bank. Good timing: Arcadian guns are digging into '
                    'the hill at Long Reach.')

    # 9: artillery against towers on a hill; a spotter behind it calls the second counter-attack.
    hx, hz = REACH_HOME
    gx, gz = REACH_HILL
    cx, cz = REACH_CAMP
    spotter = E['tower_radar']
    mission(f, 9, 'long_reach', 'Long Reach',
            'The Arcadians have dug guns into the hill at the centre of the valley. They outrange our tanks, but '
            'not our new Longbow artillery. Shell the hill until every gun is gone.',
            'map.c_long_reach',
            [player_side(f, 700, available=avail(f, *ACT2_UNITS, 'artillery'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair')), enemy_side(e)],
            [U(1, R['artillery'], x, z, -0.785) for x, z in spread(hx + 4, hz - 4, 2)]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 14, hz - 12, 4)]
            + [U(1, R['heavy'], hx + 18, hz - 4, -0.785), U(1, R['miner'], hx - 8, hz - 2), U(1, R['tug'], hx - 2, hz + 8)]
            + [U(2, E['light'], x, z, 2.356) for x, z in spread(gx + 4, gz + 4, 3)]
            + [U(2, E['missile'], gx + 14, gz - 12, 2.356), U(2, E['light'], cx - 6, cz + 6), U(2, E['light'], cx + 4, cz - 2)],
            [S(1, R['pad'], hx, hz)] + [S(2, E['turret'], x, z) for x, z in REACH_GUNS] + [S(2, E['battery'], gx, gz),
                                                                                         S(2, spotter, cx, cz)],
            [('guns', 'Destroy the Sentinels on the hill', 'primary'),
             ('battery', 'Destroy the Corona missile tower', 'primary'),
             ('camp', 'Destroy the spotter tower behind the hill', 'optional')],
            [
                T('intro', at(0), msg('Their guns outrange our tanks. Not our Longbows. Shell that hill.', f)),
                hint_at(4, 'Keep a tank ahead of the Longbows to spot targets for them.'),
                *pressure(f, (cx, cz), (hx, hz), start=360, cond=built(2, E['battery'])),
                T('ca1', at(300), msg('Counter-attack coming off the hill!', f, 'field'),
                  spawn(2, E['light'], 3, gx - 10, gz + 10, tag='ca1'), attack('ca1', hx, hz)),
                T('ca2', all_of(at(560), built(2, spotter)), msg('Their spotter called it in. More coming off the hill.', f, 'ops'),
                  spawn(2, E['light'], 2, gx - 10, gz + 10, tag='ca2'),
                  spawn(2, E['heavy'], 1, gx - 14, gz + 6, tag='ca2'), attack('ca2', hx, hz)),
                T('gun1', standing(2, E['turret'], 4), msg('First gun is gone. Keep it coming!', f, 'field')),
                T('guns', {'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']}, done('guns')),
                T('battery', {'t': 'allDestroyed', 'side': 2, 'unitType': E['battery']}, done('battery')),
                T('campDone', {'t': 'allDestroyed', 'side': 2, 'unitType': spotter},
                  msg('Spotter is dark. They are blind behind the hill.', f, 'ops'), done('camp')),
                T('hillClear', all_of(obj_done('guns'), obj_done('battery')),
                  msg('Hill is clear. That is how you use a Longbow.', f)),
                pad_lost(f),
            ],
            first_loss=('Lancer down! Stay out of the guns\' reach!', 'field'),
            debrief='The hill is ours and the valley road is open. Next, their camp across the Sallow Delta, and '
                    'the river will not stop us.')

    # 10: hover units across water. Hover Drive is not researched: four Skimmers to start, more for metal.
    hx, hz = DELTA_HOME
    cx, cz = DELTA_CAMP
    mission(f, 10, 'river_run', 'River Run',
            'An Arcadian camp sits on the far side of the delta. Tanks must go the long way round by the southern '
            'ford; our four Skimmers float straight across. Research Hover Drive if you want more of them.',
            'map.c_delta',
            [player_side(f, 600, available=avail(f, *ACT2_UNITS, 'hover', 'missile'),
                         research_done=research(f, *ACT2_BASE, 'artillery')), enemy_side(e)],
            [U(1, R['hover'], x, z, 0.0) for x, z in spread(hx + 10, hz, 4)]
            + [U(1, R['light'], x, z, 0.0) for x, z in spread(hx + 4, hz + 12, 2)]
            + [U(1, R['miner'], hx - 8, hz - 8), U(1, R['tug'], hx - 6, hz + 8), U(1, R['tug'], hx - 10, hz + 4)]
            + [U(2, E['light'], x, z, 3.14) for x, z in spread(cx - 6, cz, 2)]
            + [U(2, E['scout'], 50, -60), U(2, E['scout'], 54, 50)],
            [S(1, R['pad'], hx, hz), S(1, R['turret'], hx + 14, hz - 4), S(2, E['turret'], cx - 16, cz),
             S(2, E['tower_radar'], cx + 8, cz + 6), S(2, E['lab'], cx + 6, cz - 10)],
            [('bank', 'Reach the far bank', 'primary'), ('camp', 'Destroy the camp', 'primary'),
             ('hover', 'Research Hover Drive to buy more Skimmers', 'optional')],
            [
                T('intro', at(0), msg('Tanks go round by the southern ford. Skimmers go straight across.', f)),
                hint_at(4, 'Select the Skimmers and tap the far bank.'),
                *pressure(f, (cx + 6, cz), (hx, hz), start=300, roles=('hover', 'light', 'missile'), cond=built(2, E['lab'])),
                hint_at(10, 'Hover Drive costs metal. A Metal Station on the seam pays for it.'),
                T('bank', area(1, cx - 26, cz, 14), done('bank'),
                  msg('Far bank taken. Now the camp.', f, 'field')),
                T('raid', at(200), msg('Raiders crossing toward the colony. The Bastion Gun will help.', f, 'ops'),
                  spawn(2, E['scout'], 3, 50, 10, tag='raid'), attack('raid', hx, hz)),
                T('raid2', at(420), msg('Gliders on the water, coming straight at us!', f, 'field'),
                  spawn(2, E['hover'], 2, 50, -20, tag='raid2'), spawn(2, E['light'], 2, 30, 90, tag='raid2'),
                  attack('raid2', hx, hz)),
                T('hover', {'t': 'researchDone', 'side': 1, 'node': f'research.{f}.hover_drive'},
                  msg('Hover Drive is through. More Skimmers whenever you want.', f, 'ops'), done('hover')),
                T('camp', all_of({'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']},
                                 {'t': 'allDestroyed', 'side': 2, 'unitType': E['tower_radar']},
                                 {'t': 'allDestroyed', 'side': 2, 'unitType': E['lab']}),
                  msg('Camp is flattened. The delta is ours.', f, 'field'), done('camp')),
                pad_lost(f),
            ],
            first_loss=('Lost a Skimmer! Do not stop on the water!', 'field'),
            debrief='The delta is ours. Five waves are gathering to hit Tallis colony, and we will be there to '
                    'hold it.')

    # 11: five timed waves, with repair units.
    hx, hz = FIELDS_HOME
    wave_from = [(70, -70), (76, 6), (-4, -80), (70, -70), (40, 70)]
    waves = [
        [('light', 3)],
        [('light', 3), ('scout', 2)],
        [('heavy', 1), ('light', 3)],
        [('missile', 2), ('light', 2), ('artillery', 1)],
        [('heavy', 2), ('light', 3), ('artillery', 1)],
    ]
    calls = [
        ('First wave inbound from the north-east.', 'ops'),
        ('Second wave, east side!', 'field'),
        ('Third wave from the north, with an Aegis.', 'ops'),
        ('Fourth wave. Flares and a Sunfall. Keep moving!', 'field'),
        ('Last wave, and it is coming from the south! Everything they have!', 'cmd'),
    ]
    wave_triggers = []
    for i, (group, (wx, wz)) in enumerate(zip(waves, wave_from)):
        tag = f'w{i + 1}'
        acts = [msg(calls[i][0], f, calls[i][1])] + [spawn(2, E[role], n, wx, wz, tag=tag) for role, n in group]
        wave_triggers.append(T(tag, at(60 + i * 110), *acts, attack(tag, hx, hz)))
    mission(f, 11, 'siege_of_tallis', 'Siege of Tallis',
            'Tallis colony is about to be hit by five waves, each bigger than the last. Hold for ten minutes. '
            'Harpoon Battery missile towers are now in Build, and they outrange tanks.',
            'map.c_quiet_fields',
            [player_side(f, 1100, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair')), enemy_side(e)],
            [U(1, R['light'], x, z, -0.7) for x, z in spread(hx + 14, hz - 14, 4)]
            + [U(1, R['heavy'], hx + 20, hz - 8, -0.7), U(1, R['repair'], hx + 8, hz - 6),
               U(1, R['miner'], hx - 10, hz - 4), U(1, R['tug'], hx + 4, hz + 10)],
            [S(1, R['pad'], hx, hz), S(1, R['turret'], hx + 18, hz - 20), S(1, R['station'], -42, 72)],
            [('hold', 'Hold the colony for 10 minutes', 'primary')],
            [
                T('intro', at(0), msg('Five waves, each bigger than the last. Hold Tallis for ten minutes.', f)),
                hint_at(4, 'Keep the Mender behind your line. Harpoon Batteries outrange tanks.'),
                *wave_triggers,
                say_at(300, 'Five minutes gone. Halfway there.', f, 'ops'),
                pad_lost(f, 'hold'),
                T('held', at(600), msg('Ten minutes. Tallis stands. I am proud of every one of you.', f), done('hold')),
            ],
            first_loss=('Lancer down! Mender, get up here!', 'field'),
            debrief='Tallis stands. Their raiders are already turning east toward the metal seams, and we get '
                    'there first.')

    # 12: claim three metal sites the enemy also wants.
    hx, hz = FIELDS_HOME
    held = [S(2, E['station'], x, z) for x, z in FIELDS_SITES[:2]]
    guards = [U(2, E['light'], x + 6, z + 4, 3.14) for x, z in FIELDS_SITES[:2]] + \
             [U(2, E['light'], x - 6, z - 4, 3.14) for x, z in FIELDS_SITES]
    mission(f, 12, 'salvage_rights', 'Salvage Rights',
            'Three rich metal seams lie east of Tallis, and the Arcadians siphon two of them. Take all three: '
            'every seam we hold is one they cannot use. Destroy their Metal Siphons and put our stations there.',
            'map.c_quiet_fields',
            [player_side(f, 1000, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair')), enemy_side(e)],
            [U(1, R['light'], x, z, -0.7) for x, z in spread(hx + 14, hz - 14, 4)]
            + [U(1, R['heavy'], x, z, -0.7) for x, z in spread(hx + 22, hz - 4, 2)]
            + [U(1, R['miner'], hx - 10, hz - 4), U(1, R['tug'], hx + 4, hz + 10), U(1, R['tug'], hx + 8, hz + 8)]
            + guards,
            # Both home seams already have a station, so every new one heads for an eastern seam.
            [S(1, R['pad'], hx, hz), S(1, R['station'], -42, 72), S(1, R['station'], -76, 30)] + held,
            [('sites', 'Put a Metal Station on all three eastern seams', 'primary'),
             ('keep', 'Keep your landing pad', 'primary')],
            [
                T('intro', at(0), msg('Take all three seams. Whatever we do not hold, they will use.', f)),
                hint_at(4, 'Our home seams are full, so new stations head east. Tap a marked seam to steer one.'),
                *pressure(f, (66, -66), (hx, hz), start=360, cond=built(2, E['station']),
                           text=('While their siphons drink, they can pay for more troops. They are coming.', 'ops')),
                T('hover', all_of(at(12), {'t': 'not', 'cond': {'t': 'researchDone', 'side': 1,
                                                                 'node': f'research.{f}.hover_drive'}}),
                  hint('Skimmers still locked? The seams pay for Hover Drive.')),
                T('shard', at(120), msg('Survey teams see crystal spires growing under the rift. Nobody knows why.', f, 'ops')),
                T('r1', at(240), msg('Raiders heading for the seams!', f, 'field'),
                  spawn(2, E['light'], 3, 80, -30, tag='r1'), attack('r1', *FIELDS_SITES[0])),
                say_at(360, 'Little colonists. Vesper was never yours.', f, 'enemy'),
                T('r2', at(480), msg('Lumens and Flares from the north, going for the far seam.', f, 'ops'),
                  spawn(2, E['light'], 2, 20, -85, tag='r2'), spawn(2, E['missile'], 2, 26, -85, tag='r2'),
                  attack('r2', *FIELDS_SITES[2])),
                T('r3', at(720), msg('Two Aegis from the south-east!', f, 'field'),
                  spawn(2, E['heavy'], 2, 80, 60, tag='r3'), spawn(2, E['light'], 2, 84, 54, tag='r3'),
                  attack('r3', *FIELDS_SITES[1])),
                T('siphon1', standing(2, E['station'], 2), msg('One of their siphons is down.', f, 'field')),
                T('sites', all_of(*[built(1, R['station'], 1, x, z, 10) for x, z in FIELDS_SITES]),
                  msg('All three seams are ours. Let them go hungry.', f), done('sites'), done('keep')),
                pad_lost(f, 'keep'),
            ],
            first_loss=('Lancer down! They want these seams too!', 'field'),
            debrief='The seams are ours, and that voice on the radio was their leader, the Matriarch. Now we '
                    'know where she is.')

    # 13: hunt a commander that keeps moving, before she slips away.
    hx, hz = REACH_HOME
    route = [(66, -66), (70, 20), (20, 70), (-40, -10), (-70, -70), (40, -70)]
    legs = [T(f'leg{i}', at(40 + i * 100), attack('boss', x, z), attack('court', x, z), reveal(x, z))
            for i, (x, z) in enumerate(route[1:], start=1)]
    exit_x, exit_z = 96, -96
    mission(f, 13, 'the_matriarch', 'The Matriarch',
            'Intercepts name the Arcadian leader on Vesper: the Matriarch. She rides an Aegis heavy tank and is '
            'touring the valley with her guard. You have ten minutes before she leaves through the north-east '
            'pass. Destroy her.',
            'map.c_long_reach',
            [player_side(f, 900, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair', 'hover'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair', 'hover')), enemy_side(e)],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 14, hz - 12, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 22, hz - 2, 2)]
            + [U(1, R['missile'], hx + 6, hz - 16, -0.785), U(1, R['radar'], hx + 4, hz - 4, -0.785),
               U(1, R['miner'], hx - 8, hz - 2), U(1, R['tug'], hx - 2, hz + 8)]
            + [U(2, E['heavy'], 66, -66, 2.356, tag='boss')]
            # The boss is the only heavy tank on the map, so the player can tell it from its guard.
            + [U(2, E['missile'], 60, -60, 2.356, tag='court'), U(2, E['missile'], 72, -60, 2.356, tag='court'),
               U(2, E['light'], 60, -72, 2.356, tag='court'), U(2, E['light'], 72, -72, 2.356, tag='court')]
            + [U(2, E['light'], x, z) for x, z in [(10, 10), (-30, 30), (40, 40)]],
            [S(1, R['pad'], hx, hz), S(2, E['turret'], 60, -40)],
            [('boss', "Destroy the Matriarch's Aegis within 10 minutes", 'primary')],
            [
                T('intro', at(0), msg('She rides the only Aegis in her guard. We will flag where she heads.', f),
                  reveal(66, -66)),
                hint_at(4, 'Each lit spot is where she goes next. Get there first.'),
                *legs,
                say_at(150, 'Your colonel sends children to hunt me? Come, then.', f, 'enemy'),
                say_at(300, 'Five minutes left. She is still in the valley.', f, 'ops'),
                say_at(420, 'Too slow, little colonists. The pass is close.', f, 'enemy'),
                T('court', {'t': 'unitsAlive', 'tag': 'court', 'op': '<=', 'count': 2},
                  msg('Her guard is thinning out!', f, 'field')),
                T('flee', at(560), msg('She is making for the pass! Stop her!', f),
                  attack('boss', exit_x, exit_z), attack('court', exit_x, exit_z), reveal(exit_x, exit_z, 14, 60)),
                T('escaped', {'t': 'unitEscorted', 'tag': 'boss', 'x': exit_x, 'z': exit_z, 'radius': 8},
                  failed('boss'), {'t': 'lose', 'reason': 'bossEscaped'}),
                T('boss', gone('boss'), msg('The Aegis is burning. She is gone. All units, she is gone.', f, 'field'),
                  done('boss')),
            ],
            time_limit=10 * 60,
            first_loss=('Lancer down! Her guard bites!', 'field'),
            debrief='The Matriarch is dead and the broods are leaderless. We hit their forward base before they '
                    'find a new plan.')

    # 14: act 2 finale, a normal enemy with a fortified forward base.
    hx, hz = GATE_HOME
    ex, ez = GATE_ENEMY
    buildings = ('pad', 'turret', 'battery', 'tower_radar', 'station', 'lab', 'air_base')
    mission(f, 14, 'counterpunch', 'Counterpunch',
            'With the Matriarch dead, the broods are fighting without a plan. Hit them before they find one: '
            'their forward base sits behind the Iron Gate ridges. Destroy every building in it.',
            'map.c_iron_gate',
            [player_side(f, 1200, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair', 'hover'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair', 'hover')),
             # The enemy's starting army (730: five Lumens at 90 and an Aegis at 280, since the
             # faction pass made Arcadians cheaper) just meets Normal's attack threshold, so it comes
             # straight at the player at once: its attack size may vary only downward, or on half
             # the seeds it would sit behind the ridges instead and the mission would be far harder.
             enemy_side(e, 'ai', ore=0, metal=100, difficulty='normal', ai_attack_scale=(0.8, 1.0))],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 14, hz - 14, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 24, hz - 4, 2)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10), U(1, R['radar'], hx + 4, hz - 4)]
            + [U(2, E['light'], x, z, 2.356) for x, z in spread(ex - 12, ez + 12, 5)]
            + [U(2, E['heavy'], ex - 18, ez + 2, 2.356), U(2, E['miner'], ex + 8, ez - 4), U(2, E['tug'], ex + 4, ez - 10)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], ex, ez), S(2, E['turret'], ex - 26, ez + 6),
             S(2, E['turret'], ex - 6, ez + 26), S(2, E['battery'], ex - 18, ez + 18), S(2, E['tower_radar'], ex + 14, ez + 10)],
            [('base', 'Destroy every enemy building', 'primary')],
            [
                T('intro', at(0), msg('Hit them before they find a new leader. Three ways in.', f)),
                hint_at(4, 'Their guns cover the west gap. Longbows can open it.'),
                contact(f, hx, hz, 40, 'They are coming to us first! Hold at the base!'),
                enemies_left(f, 2, 3, 'Their counter-attack is spent. Push now.', who='ops'),
                T('gun1', standing(2, E['turret'], 2), msg('One of their guns is down!', f, 'field')),
                T('base', all_of(*[{'t': 'allDestroyed', 'side': 2, 'unitType': E[k]} for k in buildings]),
                  msg('Nothing left standing. Their forward base is gone.', f), done('base')),
            ],
            first_loss=('Lancer down! Hold the line!', 'field'),
            debrief='Their forward base is rubble and the plains are quiet. Drones saw something pulsing at the '
                    'heart of the rift; to get near it, we need the sky.')


def act2_alien():
    f, e = 'alien', 'human'
    R, E = ROLE[f], ROLE[e]
    nx, nz = FIELDS_NEST

    # 8: the Star Vault: metal from a contested seam far from the nest, and the Vault to keep alive.
    seam = FIELDS_SITES[2]
    vault = (nx - 14, nz - 8)
    mission(f, 8, 'gene_vault', 'The Star Vault',
            'The colony pad at Kessra burned, and the brood nests in the east of the fields. Wake the Star Vault: '
            'grow a Metal Siphon on the western seam and research the Weaver. Keep the Vault alive.',
            'map.c_quiet_fields',
            [player_side(f, 900, available=avail(f, *ACT2_UNITS, 'repair'), research_done=research(f, *ACT2_BASE)),
             enemy_side(e)],
            [U(1, R['light'], x, z, 2.4) for x, z in spread(nx - 12, nz + 10, 4)]
            + [U(1, R['heavy'], nx - 18, nz + 2, 2.4), U(1, R['miner'], nx + 8, nz + 6), U(1, R['tug'], nx + 4, nz + 12),
               U(1, R['tug'], nx + 10, nz + 10)],
            [S(1, R['pad'], nx, nz), S(1, R['lab'], *vault)],
            [('siphon', 'Grow a Metal Siphon on the western seam', 'primary'),
             ('research', 'Research the Weaver', 'primary'),
             ('vault', 'Keep the Star Vault alive', 'primary')],
            [
                T('intro', at(0), msg('The Star Vault wakes. Feed it metal from the western seam.', f)),
                hint_at(4, 'Grow a Metal Siphon, then tap the marked seam to send it there.'),
                T('siphon', built(1, R['station'], 1, seam[0], seam[1], 10), done('siphon'),
                  hint('Send a spare Ferrier to the Siphon, then tap the locked Weaver.')),
                T('r1', at(90), msg('Outriders going for the seam!', f, 'field'),
                  spawn(2, E['scout'], 2, -60, -20, tag='r1'), attack('r1', *seam)),
                T('r2', at(210), msg('Lancers on the move. They smell the Vault.', f, 'ops'),
                  spawn(2, E['light'], 2, -10, 80, tag='r2'), spawn(2, E['scout'], 1, -4, 80, tag='r2'),
                  attack('r2', *vault)),
                T('r3', at(330), msg('A Bulwark leads this one. Stand fast!', f, 'field'),
                  spawn(2, E['heavy'], 1, -60, -20, tag='r3'), spawn(2, E['light'], 2, -56, -26, tag='r3'),
                  attack('r3', *vault)),
                T('research', {'t': 'researchDone', 'side': 1, 'node': f'research.{f}.field_repair'},
                  msg('The Weaver is born. The brood can mend itself.', f, 'ops'), done('research')),
                T('vaultLost', {'t': 'allDestroyed', 'side': 1, 'unitType': R['lab']}, failed('vault'),
                  {'t': 'lose', 'reason': 'vaultLost'}),
                T('vaultKept', all_of(obj_done('siphon'), obj_done('research')), done('vault')),
                pad_lost(f),
            ],
            first_loss=('A Lumen falls. Guard the Vault!', 'field'),
            debrief='The Vault sings again and the brood can mend its wounds. The Terrans have fortified the '
                    'hill at Long Reach; we will rain on it.')

    # 9: from the far side of Long Reach. The hill has Terran Longbows that reach as far as Sunfalls,
    # and Bulwarks counter-attack from the colony.
    hx, hz = REACH_CAMP
    gx, gz = REACH_HILL
    guns = [(26, -24), (24, -2), (2, -26)]
    mission(f, 9, 'slow_rain', 'Slow Rain',
            'The Terrans have fortified the hill in the middle of the valley: three Bastion Guns and two Longbows '
            'that reach as far as our new Sunfalls. Whoever sees first, strikes first. Clear the hill.',
            'map.c_long_reach',
            [player_side(f, 700, available=avail(f, *ACT2_UNITS, 'artillery'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair')), enemy_side(e)],
            [U(1, R['artillery'], x, z, 2.356) for x, z in spread(hx - 4, hz + 4, 2)]
            + [U(1, R['light'], x, z, 2.356) for x, z in spread(hx - 14, hz + 12, 4)]
            + [U(1, R['heavy'], hx - 18, hz + 4, 2.356), U(1, R['radar'], hx - 8, hz + 8, 2.356),
               U(1, R['miner'], hx + 8, hz + 2), U(1, R['tug'], hx + 2, hz - 8)]
            + [U(2, E['artillery'], 8, -8, -0.785, tag='longbows'), U(2, E['artillery'], 18, -6, -0.785, tag='longbows')]
            + [U(2, E['light'], x, z, -0.785) for x, z in spread(gx + 8, gz - 8, 2)],
            [S(1, R['pad'], hx, hz)] + [S(2, E['turret'], x, z) for x, z in guns],
            [('guns', 'Destroy the Bastion Guns on the hill', 'primary'),
             ('longbows', 'Destroy the two Longbows on the hill', 'primary')],
            [
                T('intro', at(0), msg('Terran guns crown the hill, and their Longbows reach as far as ours.', f)),
                hint_at(4, 'Keep the Seer ahead of the Sunfalls. Whoever sees first, strikes first.'),
                T('ca1', at(240), msg('Bulwarks from the south-west! Turn and meet them!', f, 'field'),
                  spawn(2, E['heavy'], 1, -60, 60, tag='ca1'), spawn(2, E['light'], 2, -54, 54, tag='ca1'),
                  attack('ca1', hx, hz)),
                T('ca2', at(480), msg('More shells crawl up from the colony.', f, 'ops'),
                  spawn(2, E['heavy'], 2, -60, 60, tag='ca2'), spawn(2, E['missile'], 1, -54, 54, tag='ca2'),
                  attack('ca2', hx, hz)),
                T('gun1', standing(2, E['turret'], 3), msg('One gun has fallen silent.', f, 'ops')),
                T('guns', {'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']}, done('guns')),
                T('longbows', gone('longbows'), msg('Their Longbows are scrap. The rain is ours now.', f, 'field'),
                  done('longbows')),
                T('hillClear', all_of(obj_done('guns'), obj_done('longbows')), msg('The hill is ours. Good.', f)),
                pad_lost(f),
            ],
            first_loss=('A Lumen falls. Their shells find us!', 'field'),
            debrief='The hill is ours and its guns are silent. Beyond the delta the Terrans think the water '
                    'protects them.')

    # 10: from the east bank. The camp's Lab sends Skimmers over the water until it falls.
    hx, hz = DELTA_CAMP
    cx, cz = DELTA_HOME
    lab = E['lab']
    raids = [T(f'skim{i}', all_of(at(150 * i), built(2, lab)),
               *([msg('Skimmers on the water, coming for the nest!', f, 'ops')] if i == 1 else []),
               spawn(2, E['hover'], 2, cx + 14, cz - 6, tag=f'skim{i}'), attack(f'skim{i}', hx, hz))
             for i in range(1, 5)]
    mission(f, 10, 'over_the_water', 'Over the Water',
            'A Terran camp sits beyond the river channels, and its Lab sends Skimmers across to sting the nest. '
            'Lumens must crawl round by the southern ford; our Gliders skim straight over. Raze the camp.',
            'map.c_delta',
            [player_side(f, 600, available=avail(f, *ACT2_UNITS, 'hover', 'missile'),
                         research_done=research(f, *ACT2_BASE, 'hover', 'artillery')), enemy_side(e)],
            [U(1, R['hover'], x, z, 3.14) for x, z in spread(hx - 10, hz, 6)]
            + [U(1, R['light'], x, z, 3.14) for x, z in spread(hx - 4, hz - 12, 2)]
            + [U(1, R['miner'], hx + 8, hz + 8), U(1, R['tug'], hx + 6, hz - 8)]
            + [U(2, E['light'], x, z, 0.0) for x, z in [(cx + 12, cz - 6), (cx + 12, cz + 8)]]
            + [U(2, E['scout'], -50, 60), U(2, E['scout'], -54, -50)],
            [S(1, R['pad'], hx, hz), S(1, R['turret'], hx - 14, hz + 4), S(2, E['turret'], cx + 16, cz + 2),
             S(2, E['tower_radar'], cx - 12, cz), S(2, lab, cx + 8, cz - 16)],
            [('bank', 'Reach the far bank', 'primary'),
             ('camp', 'Destroy the camp: its gun, Radar Tower and Lab', 'primary')],
            [
                T('intro', at(0), msg('Their Lab sends Skimmers over the water. Break it, and they stop.', f)),
                hint_at(4, 'Gliders ride over water. Select them and tap the far bank.'),
                *pressure(f, (cx - 6, cz), (hx, hz), start=330, roles=('hover', 'light', 'missile'), cond=built(2, lab)),
                *raids,
                T('bank', area(1, cx + 26, cz, 14), done('bank'), msg('The far bank is ours. Now the camp.', f, 'field')),
                T('labDown', {'t': 'allDestroyed', 'side': 2, 'unitType': lab},
                  msg('Their Lab is broken. No more Skimmers.', f, 'field')),
                T('camp', all_of({'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']},
                                 {'t': 'allDestroyed', 'side': 2, 'unitType': E['tower_radar']},
                                 {'t': 'allDestroyed', 'side': 2, 'unitType': lab}),
                  msg('The camp is ash. The channels are ours.', f), done('camp')),
                pad_lost(f),
            ],
            first_loss=('A Glider sinks! Keep moving!', 'field'),
            debrief='The delta is ours, and the Terrans fall back to Tallis colony. This time the brood will be '
                    'every wave that hits it.')

    # 11: the assault side of the Siege of Tallis: five brood waves hatch for the player, who has ten
    # minutes to break the colony before the Terran fleet lands.
    tx, tz = FIELDS_HOME
    waves = [
        [('light', 3)],
        [('light', 2), ('scout', 2)],
        [('heavy', 1), ('light', 2)],
        [('missile', 2), ('artillery', 1)],
        [('heavy', 2), ('light', 2)],
    ]
    wave_triggers = []
    for i, group in enumerate(waves):
        tag = f'hatch{i + 1}'
        line = ([msg('The first wave hatches at the Ring.', f, 'ops')] if i == 0 else
                [msg('The last wave. There will be no more.', f, 'ops')] if i == 4 else [])
        wave_triggers.append(T(tag, at(60 + i * 110), *line,
                               *[spawn(1, R[role], n, nx - 14, nz + 4, tag=tag, drop=True) for role, n in group]))
    mission(f, 11, 'the_long_hunger', 'The Long Hunger',
            'The Terrans are dug in at Tallis colony, and their fleet lands in ten minutes. Five waves of the '
            'brood will hatch at your Ring, one after another. Spend them well: break Tallis\'s landing pad.',
            'map.c_quiet_fields',
            [player_side(f, 500, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair')), enemy_side(e)],
            [U(1, R['light'], x, z, 2.4) for x, z in spread(nx - 14, nz + 14, 3)]
            + [U(1, R['repair'], nx - 8, nz + 6), U(1, R['miner'], nx + 8, nz + 6), U(1, R['tug'], nx + 4, nz + 12)]
            + [U(2, E['light'], x, z, -0.7) for x, z in spread(tx + 14, tz - 14, 3)]
            + [U(2, E['heavy'], tx + 20, tz - 8, -0.7), U(2, E['repair'], tx + 8, tz - 6)],
            [S(1, R['pad'], nx, nz), S(2, E['pad'], tx, tz), S(2, E['turret'], tx + 18, tz - 20),
             S(2, E['turret'], tx + 22, tz - 2), S(2, E['battery'], tx + 6, tz - 18), S(2, E['station'], -42, 72)],
            [('pad', 'Destroy Tallis colony\'s landing pad within 10 minutes', 'primary')],
            [
                T('intro', at(0), msg('You are the hunger now. Five waves will hatch. Spend them on Tallis.', f)),
                hint_at(4, 'New waves land at your Ring. Gather them, then strike together.'),
                *wave_triggers,
                T('raid', at(230), msg('Terrans slipping round to the Ring!', f, 'field'),
                  spawn(2, E['light'], 2, 20, -85, tag='raid'), attack('raid', nx, nz)),
                say_at(300, 'Five minutes. Tallis still stands.', f),
                say_at(480, 'Two minutes, little one. Break it!', f),
                T('gun1', standing(2, E['turret'], 2), msg('One of their guns is silent.', f, 'field')),
                T('pad', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('Tallis\'s pad is broken! The colony is ours!', f, 'field'), done('pad')),
                pad_lost(f),
            ],
            time_limit=10 * 60,
            first_loss=('A Lumen falls. Wait for the next wave!', 'field'),
            debrief='Tallis is broken and the Terrans\' metal runs dry. Their seams in the east will feed the '
                    'brood instead.')

    # 12: the Terrans hold all three seams: break their stations, then take any two.
    sites = FIELDS_SITES
    guards = ([U(2, E['light'], sites[0][0] - 6, sites[0][1] + 6)]
              + [U(2, E['light'], x, z) for x, z in [(sites[1][0] - 6, sites[1][1] - 6), (sites[1][0] + 6, sites[1][1] - 6)]]
              + [U(2, E['heavy'], sites[2][0] - 6, sites[2][1] + 6)])
    two_of = any_of(*[all_of(built(1, R['station'], 1, a[0], a[1], 10), built(1, R['station'], 1, b[0], b[1], 10))
                      for a, b in [(sites[0], sites[1]), (sites[0], sites[2]), (sites[1], sites[2])]])
    mission(f, 12, 'metal_veins', 'Metal Veins',
            'All three metal veins near the nest are drained by Terran Metal Stations. Tear the stations down, '
            'then grow our own siphons on any two of the veins.',
            'map.c_quiet_fields',
            [player_side(f, 1000, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair')), enemy_side(e)],
            [U(1, R['light'], x, z, 2.4) for x, z in spread(nx - 14, nz + 14, 4)]
            + [U(1, R['heavy'], x, z, 2.4) for x, z in spread(nx - 22, nz + 4, 2)]
            + [U(1, R['miner'], nx + 8, nz + 6), U(1, R['tug'], nx + 4, nz + 12), U(1, R['tug'], nx + 10, nz + 10)]
            + guards,
            [S(1, R['pad'], nx, nz)] + [S(2, E['station'], x, z) for x, z in sites] + [S(2, E['turret'], sites[0][0] - 8, sites[0][1] - 4)],
            [('stations', 'Destroy the three Terran Metal Stations', 'primary'),
             ('veins', 'Grow Metal Siphons on two of the three veins', 'primary'),
             ('ring', 'Keep your Landing Ring', 'primary')],
            [
                T('intro', at(0), msg('Terran siphons drink from all three veins. Break them, then drink.', f)),
                hint_at(4, 'Destroy a Metal Station, then grow a Siphon and steer it to that vein.'),
                *pressure(f, (-62, 30), (nx, nz), start=360, cond=built(2, E['station']),
                           text=('While their stations drink, the Terrans keep sending more. Break them.', 'ops')),
                T('shard', at(150), msg('Something sings beneath the rift. Crystal grows there, and it is not ours.', f, 'ops')),
                T('r1', at(200), msg('Outriders, making for the near vein!', f, 'field'),
                  spawn(2, E['scout'], 2, -62, 30, tag='r1'), attack('r1', *sites[0])),
                say_at(300, 'These seams feed our colonies. You will get nothing here.', f, 'enemy'),
                T('r2', at(420), msg('Lancers and a Javelin coming for the Ring.', f, 'ops'),
                  spawn(2, E['light'], 2, -62, 30, tag='r2'), spawn(2, E['missile'], 1, -56, 26, tag='r2'),
                  attack('r2', nx, nz)),
                T('r3', at(640), msg('Two Bulwarks! They want their veins back!', f, 'field'),
                  spawn(2, E['heavy'], 2, -62, 30, tag='r3'), attack('r3', *sites[2])),
                T('station1', standing(2, E['station'], 3), msg('One Terran siphon is broken!', f, 'field')),
                T('stations', {'t': 'allDestroyed', 'side': 2, 'unitType': E['station']}, done('stations')),
                T('veins', two_of, done('veins')),
                pad_lost(f, 'ring'),
                T('ringKept', all_of(obj_done('stations'), obj_done('veins')),
                  msg('The veins drink for us now. Good.', f), done('ring')),
            ],
            first_loss=('A Lumen falls. They guard their veins well!', 'field'),
            debrief='The veins feed the brood now. That voice on the radio was their colonel, Daska, and he is '
                    'out in the open.')

    # 13: hunt the Iron Colonel. He tours from the colony out across the valley and back to the
    # south-west pass; the brood starts in the far corner.
    hx, hz = REACH_CAMP
    route = [(-56, 56), (-30, 10), (20, 40), (50, 0), (10, -50), (-50, -40)]
    legs = [T(f'leg{i}', at(30 + i * 90), attack('boss', x, z), attack('court', x, z), reveal(x, z))
            for i, (x, z) in enumerate(route[1:], start=1)]
    exit_x, exit_z = -94, 94
    mission(f, 13, 'the_iron_colonel', 'The Iron Colonel',
            'Colonel Daska, the one his troops call the Iron Colonel, commands the Terrans on Vesper. He is '
            'touring the valley in a Bulwark with a fast escort. In ten minutes he leaves by the south-west '
            'pass. Destroy him first.',
            'map.c_long_reach',
            [player_side(f, 900, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair', 'hover'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair', 'hover')), enemy_side(e)],
            [U(1, R['light'], x, z, 2.356) for x, z in spread(hx - 14, hz + 12, 4)]
            + [U(1, R['heavy'], x, z, 2.356) for x, z in spread(hx - 22, hz + 2, 2)]
            + [U(1, R['missile'], hx - 6, hz + 16, 2.356), U(1, R['radar'], hx - 4, hz + 4, 2.356),
               U(1, R['miner'], hx + 8, hz + 2), U(1, R['tug'], hx + 2, hz - 8)]
            + [U(2, E['heavy'], *route[0], -0.785, tag='boss')]
            # His is the only Bulwark on the map; the escort is fast.
            + [U(2, E['missile'], route[0][0] - 6, route[0][1] + 6, -0.785, tag='court'),
               U(2, E['missile'], route[0][0] + 6, route[0][1] + 6, -0.785, tag='court'),
               U(2, E['hover'], route[0][0] - 6, route[0][1] - 6, -0.785, tag='court'),
               U(2, E['hover'], route[0][0] + 6, route[0][1] - 6, -0.785, tag='court')]
            + [U(2, E['light'], x, z) for x, z in [(14, -14), (40, -30), (-20, -60)]],
            [S(1, R['pad'], hx, hz), S(2, E['turret'], -62, 62)],
            [('boss', "Destroy the Iron Colonel's Bulwark within 10 minutes", 'primary')],
            [
                T('intro', at(0), msg('His is the only Bulwark in the escort. I will show you his path.', f),
                  reveal(*route[0])),
                hint_at(4, 'Each lit spot is where he heads next. Gliders can get there first.'),
                *legs,
                say_at(140, 'Brood-mind, is it? Come and try me.', f, 'enemy'),
                say_at(300, 'Half the time is gone. He still tours.', f, 'ops'),
                say_at(380, 'Too slow, brood-mind. My shuttle is already warming up.', f, 'enemy'),
                T('court', {'t': 'unitsAlive', 'tag': 'court', 'op': '<=', 'count': 2},
                  msg('His escort is breaking!', f, 'field')),
                T('flee', at(520), msg('He runs for the south-west pass! Cut him off!', f),
                  attack('boss', exit_x, exit_z), attack('court', exit_x, exit_z), reveal(exit_x, exit_z, 14, 80)),
                T('escaped', {'t': 'unitEscorted', 'tag': 'boss', 'x': exit_x, 'z': exit_z, 'radius': 8},
                  failed('boss'), {'t': 'lose', 'reason': 'bossEscaped'}),
                T('boss', gone('boss'), msg('The Bulwark burns. The Iron Colonel is dead.', f, 'field'), done('boss')),
            ],
            time_limit=10 * 60,
            first_loss=('A Lumen falls. His escort bites!', 'field'),
            debrief='The Iron Colonel is dead, and the Terrans are afraid. They will come for our gate now; we '
                    'will be ready.')

    # 14: inverted Iron Gate: the brood holds the ringed fortress, the Terrans attack it first from
    # the open plain, then the brood breaks out and burns their base.
    hx, hz = GATE_ENEMY
    ex, ez = GATE_HOME
    buildings = ('pad', 'turret', 'battery', 'tower_radar', 'station', 'lab', 'air_base')
    mission(f, 14, 'breach', 'Breach',
            'With the Iron Colonel dead, the Terrans are leaderless and afraid, and they will try to break our '
            'gate. Hold them at the gaps, then break out and leave nothing of their base standing.',
            'map.c_iron_gate',
            # Since the faction pass made Arcadian armour lighter, the brood holds the gate with a
            # third Aegis and more ore (with two and 1000 the scripted beginner lost the breakout).
            [player_side(f, 1200, available=avail(f, *ACT2_UNITS, 'missile', 'artillery', 'battery', 'repair', 'hover'),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair', 'hover')),
             enemy_side(e, 'ai', ore=200, metal=100, difficulty='normal', ai_attack_scale=(0.8, 1.0))],
            [U(1, R['light'], x, z, 2.356) for x, z in spread(hx - 12, hz + 12, 4)]
            + [U(1, R['heavy'], x, z, 2.356) for x, z in spread(hx - 18, hz + 2, 3)]
            + [U(1, R['miner'], hx + 8, hz - 4), U(1, R['tug'], hx + 4, hz - 10), U(1, R['radar'], hx - 4, hz + 4)]
            + [U(2, E['light'], x, z, -0.785, tag='assault') for x, z in spread(ex + 14, ez - 14, 4)]
            + [U(2, E['heavy'], ex + 24, ez - 4, -0.785, tag='assault'),
               U(2, E['miner'], ex - 10, ez - 2), U(2, E['tug'], ex - 4, ez + 10)],
            [S(1, R['pad'], hx, hz), S(1, R['turret'], 30, -46), S(1, R['turret'], 42, -22), S(1, R['battery'], hx - 18, hz + 18),
             S(2, E['pad'], ex, ez), S(2, E['turret'], ex + 20, ez - 6), S(2, E['tower_radar'], ex - 6, ez - 16)],
            [('assault', 'Break the first Terran assault at the gaps', 'primary'),
             ('base', 'Destroy every Terran building', 'primary')],
            [
                T('intro', at(0), msg('They come for us at the gaps. Break them there, then go to them.', f)),
                hint_at(4, 'Your Sentinels cover the gaps. Hold behind them first.'),
                T('march', at(20), attack('assault', 36, -30)),
                contact(f, 36, -30, 30, 'Terrans at the gates!'),
                T('assault', gone('assault'), msg('Their assault is broken! Now we go to them.', f, 'field'), done('assault')),
                T('gun1', all_of(obj_done('assault'), standing(2, E['turret'], 1)),
                  msg('Their gun is down! The way is open!', f, 'field')),
                T('base', all_of(*[{'t': 'allDestroyed', 'side': 2, 'unitType': E[k]} for k in buildings]),
                  msg('Nothing stands. Their base is ash.', f), done('base')),
                pad_lost(f),
            ],
            first_loss=('A Lumen falls at the gate!', 'field'),
            debrief='Their base is ash and the plains are quiet. At the heart of the rift the Shard stirs, and '
                    'Terran bombers hunt the brood.')


act2_human()
act2_alien()


# ---------------------------------------------------------------- act 3

# The finale's enemy AI (hard, per the outline: the last three missions use hard AI).
def FINALE_AI(e, ore=500):
    return enemy_side(e, 'ai', ore=ore, metal=200, difficulty='hard')


SHARD_CORE = 'structure.alien.shard_core'
SHARD_SPIRE = 'structure.alien.shard_spire'
ACT3_UNITS = ACT2_UNITS + ('missile', 'artillery', 'battery', 'repair', 'hover', 'air_base', 'fighter')


def raid_waves(prefix, first, every, count):
    """Tags and start times for raider pairs: the next pair comes at its time, or early once the
    pair before it is down (never sooner than 40 s after the last one)."""
    out = []
    for i in range(count):
        tag = f'{prefix}{i + 1}'
        when = at(first + i * every)
        if i > 0:
            when = any_of(when, all_of(at(first + (i - 1) * every + 40), gone(f'{prefix}{i}')))
        out.append((tag, when))
    return out


def act3_human():
    f, e = 'human', 'alien'
    R, E = ROLE[f], ROLE[e]
    base_research = research(f, *ACT2_BASE, 'artillery', 'repair', 'hover', 'air')
    units3 = ACT3_UNITS + ('bomber',)
    hx, hz = HIGH_HOME
    ex, ez = HIGH_ENEMY

    # 15: the first air war. Aviation is not researched: metal from the station pays for it. The
    # raiders fly from an Aerie; destroying it is an objective, so they never have to be chased
    # across the map as parked planes nobody mentioned.
    (t1, w1), (t2, w2) = raid_waves('sky', 120, 180, 2)
    mission(f, 15, 'wings', 'Wings',
            'Survey drones over the rift saw something pulsing at its heart: a crystal we are calling the '
            'Shard. Before we can get near it, we need the sky. Research Aviation, put up an Airfield, and '
            'destroy the Arcadian raiders and the Aerie they fly from.',
            'map.c_highwater',
            [player_side(f, 1100, metal=50, available=avail(f, *units3[:-1]),
                         research_done=research(f, *ACT2_BASE, 'artillery', 'repair', 'hover')), enemy_side(e)],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 14, hz - 12, 3)]
            + [U(1, R['missile'], x, z, -0.785) for x, z in spread(hx + 20, hz - 4, 2)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10), U(1, R['tug'], hx + 2, hz + 10)]
            + [U(2, E['light'], x, z, 2.356) for x, z in spread(ex - 12, ez + 10, 2)],
            [S(1, R['pad'], hx, hz), S(1, R['station'], -88, 88), S(2, E['air_base'], ex, ez)],
            [('research', 'Research Aviation', 'primary'),
             ('roost', 'Build an Airfield', 'primary'),
             ('sky', 'Shoot down both pairs of raiders', 'primary'),
             ('nest', 'Destroy the Aerie the raiders fly from', 'primary')],
            [
                T('intro', at(0), msg('We need the sky. Research Aviation, then put up an Airfield.', f)),
                hint_at(4, 'Tap the locked Airfield card in Build to research Aviation. It costs metal.'),
                *pressure(f, (ex - 8, ez + 8), (hx, hz), start=360, cond=built(2, E['air_base'])),
                T('research', {'t': 'researchDone', 'side': 1, 'node': f'research.{f}.aviation'},
                  msg('Aviation is through. Airfield and Falcons are in Build.', f, 'ops'), done('research')),
                T('roost', built(1, R['air_base']), done('roost')),
                # Raiders only take off while their Aerie stands; burn it first and the sky is
                # clear once whatever is still up has been shot down (or run dry and fallen).
                T('raid1', all_of(w1, built(2, E['air_base'])), msg('Raiders inbound! Javelins, heads up!', f, 'field'),
                  spawn(2, E['fighter'], 2, ex - 20, ez, tag=t1, launch=True), attack(t1, hx, hz)),
                T('raid2', all_of(w2, built(2, E['air_base'])), msg('Second pair off their Aerie. Same heading.', f, 'ops'),
                  spawn(2, E['fighter'], 2, ex, ez - 20, tag=t2, launch=True), attack(t2, hx, hz)),
                T('sky', any_of(all_of(gone(t1), gone(t2)),
                                all_of({'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']},
                                       {'t': 'allDestroyed', 'side': 2, 'unitType': E['fighter']})), done('sky')),
                T('nest', {'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']},
                  msg('Their Aerie is burning. Nowhere left for them to land.', f, 'field'), done('nest')),
                T('skyOurs', all_of(*[obj_done(o) for o in ('research', 'roost', 'sky', 'nest')]),
                  msg('The sky is ours. Now let us see that rift.', f)),
                pad_lost(f),
            ],
            first_loss=('Lancer down! Watch the sky!', 'field'),
            debrief='We own the sky over Highwater. Next, Condor bombers: four Sentinels block the road to the '
                    'rift.')

    # 16: strike targets from the air past anti-air; the enemy fighters fly from an Aerie.
    targets = [(40, -20), (20, -50), (60, -40), (50, 10)]
    mission(f, 16, 'bombing_run', 'Bombing Run',
            'Four Arcadian Sentinels guard the eastern plain on the road to the rift, covered by two Corona '
            'missile towers. Condor bombers can level them from above; Falcons keep the sky clear.',
            'map.c_highwater',
            [player_side(f, 900, available=avail(f, *units3), research_done=base_research), enemy_side(e)],
            [U(1, R['bomber'], hx + 6, hz - 6), U(1, R['bomber'], hx + 8, hz - 2), U(1, R['fighter'], hx + 4, hz - 10)]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 16, hz - 14, 4)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10)]
            + [U(2, E['light'], x + 6, z + 6, 2.356) for x, z in targets[:2]],
            [S(1, R['pad'], hx, hz), S(1, R['air_base'], hx + 10, hz - 18), S(2, E['air_base'], ex, ez)]
            + [S(2, E['turret'], x, z) for x, z in targets]
            + [S(2, E['battery'], 30, -30), S(2, E['battery'], 64, -16)],
            [('towers', 'Destroy the four Sentinels', 'primary'), ('aa', 'Destroy both Corona towers', 'optional'),
             ('nest', 'Destroy the Aerie their fighters fly from', 'optional')],
            [
                T('intro', at(0), msg('Four Sentinels block the road to the rift. Condors can level them.', f)),
                hint_at(4, 'Select the Condors and tap a Sentinel. Stay clear of the Coronas.'),
                *pressure(f, (ex - 8, ez + 8), (hx, hz), start=300, cond=built(2, E['turret'])),
                T('patrol', all_of(at(200), built(2, E['air_base'])), msg('Enemy fliers scrambled off their Aerie.', f, 'ops'),
                  spawn(2, E['fighter'], 2, ex - 10, ez + 10, tag='patrol', launch=True), attack('patrol', hx, hz)),
                T('patrol2', all_of(at(420), built(2, E['air_base'])),
                  spawn(2, E['fighter'], 2, ex - 10, ez + 10, tag='patrol2', launch=True), attack('patrol2', hx, hz)),
                T('tower1', standing(2, E['turret'], 4), msg('One Sentinel flattened!', f, 'field')),
                T('towers', {'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']},
                  msg('Last Sentinel is gone. The road to the rift is open.', f, 'field'), done('towers')),
                T('aa', {'t': 'allDestroyed', 'side': 2, 'unitType': E['battery']},
                  msg('Both Coronas down. Our birds can fly anywhere now.', f, 'ops'), done('aa')),
                T('nest', {'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']}, done('nest')),
                pad_lost(f),
            ],
            first_loss=('We lost one! Keep away from the Coronas!', 'field'),
            debrief='The road to the rift is open. Their answer is already in the air: Discs, and lots of them.')

    # 17: Discs. Waves only come while an Aerie stands, and never more than six at once (both Aeries
    # house eight), so no Disc is ever left without a home to fall out of the sky by itself.
    # The first pair takes off after a minute (at once, it broke the colony before a player could
    # turn round); the sky objective counts Discs by type, so it is met even if none ever flew.
    disc_waves = [T(f's{i}', all_of(at(60 + i * 90), built(2, E['air_base']),
                                    {'t': 'unitsAlive', 'tag': 'saucers', 'op': '<=', 'count': 4}),
                    *([msg('Discs! Two of them, coming straight in!', f, 'field')] if i == 0 else []),
                    spawn(2, E['saucer'], 2, ex - 10, ez + 10, tag='saucers', launch=True), attack('saucers', hx, hz))
                  for i in range(8)]
    mission(f, 17, 'saucer_season', 'Discs Overhead',
            'The Arcadians have grown Discs: heavy saucers that burn whatever is under them. They will keep '
            'coming at the colony while their two Aeries stand. Destroy both Aeries and clear every Disc from '
            'the sky. Falcons and Javelins can reach them.',
            'map.c_highwater',
            [player_side(f, 1200, available=avail(f, *units3), research_done=base_research), enemy_side(e)],
            [U(1, R['missile'], x, z, -0.785) for x, z in spread(hx + 14, hz - 12, 3)]
            + [U(1, R['fighter'], hx + 6, hz - 6), U(1, R['fighter'], hx + 8, hz - 2)]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 20, hz - 2, 2)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10)],
            # The Aeries are guarded: bare, three Javelins burned both in 45 s before a Disc flew.
            [S(1, R['pad'], hx, hz), S(1, R['air_base'], hx + 10, hz - 18), S(2, E['air_base'], ex, ez),
             S(2, E['air_base'], ex - 14, ez + 6), S(2, E['turret'], ex - 22, ez + 16), S(2, E['turret'], ex - 6, ez + 22),
             S(2, E['battery'], ex - 26, ez - 2)],
            [('roosts', 'Destroy both Aeries the Discs fly from', 'primary'),
             ('saucers', 'Clear every Disc from the sky', 'primary')],
            [
                T('intro', at(0), msg('They have grown Discs. Heavy saucers. Meet them with missiles.', f)),
                hint_at(10, 'Discs must fly right over a target. Javelins and Falcons can hit them.'),
                *disc_waves,
                T('roost1', standing(2, E['air_base'], 2), msg('One Aerie down. Their waves are thinning.', f, 'ops')),
                T('roosts', {'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']},
                  msg('Both Aeries burning. Nothing left to launch them!', f, 'field'), done('roosts')),
                T('saucers', all_of(obj_done('roosts'), {'t': 'allDestroyed', 'side': 2, 'unitType': E['saucer']}),
                  msg('Sky is clear. Not a Disc left.', f), done('saucers')),
                pad_lost(f),
            ],
            first_loss=('Javelin down! Spread out under the Discs!', 'field'),
            debrief='No more Discs over the colony. But the swarm is pushing for Ashby and Corran at once.')

    # 18: two places to defend at once. The win waits for the last wave to be beaten.
    ax, az = TWIN_A
    bx, bz = TWIN_B
    tx, tz = TWIN_ENEMY
    waves = [(60, 'a'), (150, 'b'), (240, 'a'), (330, 'b'), (420, 'a'), (510, 'b'), (600, 'a'), (660, 'b')]
    calls = {0: ('First wave, heading for Ashby.', 'ops'), 1: ('Next one is going for Corran!', 'ops'),
             6: ('Big wave for Ashby! Flares with it!', 'field'),
             7: ('Last wave, heading for Corran. Beat it and we are done.', 'ops')}
    wave_triggers = []
    for i, (sec, which) in enumerate(waves):
        wx, wz = (ax, az) if which == 'a' else (bx, bz)
        group = [spawn(2, E['light'], 2 + i // 3, tx, tz, tag=f'w{i}')]
        if i >= 2:
            group.append(spawn(2, E['heavy'], 1 + i // 5, tx - 6, tz + 6, tag=f'w{i}'))
        if i >= 4:
            group.append(spawn(2, E['missile'], 1, tx + 6, tz - 6, tag=f'w{i}'))
        line = [msg(calls[i][0], f, calls[i][1])] if i in calls else []
        wave_triggers.append(T(f'w{i}', at(sec), *line, *group, attack(f'w{i}', wx, wz)))
    mission(f, 18, 'two_fronts', 'Two Fronts',
            'The swarm is pushing for two colonies: Ashby in the west and Corran in the south. Hold both for '
            'twelve minutes and beat the last wave. The waves switch between them, so split your forces or '
            'move fast.',
            'map.c_twin_colonies',
            [player_side(f, 1400, available=avail(f, *units3), research_done=base_research), enemy_side(e)],
            [U(1, R['light'], x, z, 0.0) for x, z in spread(ax + 14, az, 3)]
            + [U(1, R['light'], x, z, -1.57) for x, z in spread(bx, bz - 14, 3)]
            + [U(1, R['heavy'], ax + 18, az + 8), U(1, R['heavy'], bx + 8, bz - 18)]
            + [U(1, R['miner'], ax - 8, az - 10), U(1, R['tug'], ax - 4, az + 8), U(1, R['miner'], bx - 10, bz + 8),
               U(1, R['tug'], bx + 8, bz + 4)],
            # Two towers per colony: with one each, the last waves broke a colony on about a
            # third of world seeds (combat dice vary per attempt).
            [S(1, R['pad'], ax, az), S(1, R['pad'], bx, bz), S(1, R['turret'], ax + 16, az - 8), S(1, R['turret'], bx + 8, bz - 16),
             S(1, R['turret'], ax + 10, az - 18), S(1, R['turret'], bx + 18, bz - 6)],
            [('hold', 'Hold both colonies for 12 minutes and beat the last wave', 'primary')],
            [
                T('intro', at(0), msg('Ashby and Corran both. The waves switch between them. Move fast.', f)),
                hint_at(4, 'Save each colony\'s force as a group, so you can switch with one tap.'),
                *wave_triggers,
                say_at(360, 'Halfway. Both colonies still standing.', f),
                T('padLost', {'t': 'not', 'cond': built(1, R['pad'], 2)}, failed('hold'), {'t': 'lose', 'reason': 'colonyLost'}),
                T('held', all_of(at(720), gone('w7')), msg('Both colonies stand. You held them both.', f), done('hold')),
            ],
            first_loss=('Lancer down! Close the gap!', 'field'),
            debrief='Ashby and Corran stand. The Shard has grown spires near the rift, and we need eyes on '
                    'what lies beyond them.')

    # 19: the Shard wakes. Spires shoot at everyone.
    hx, hz = FIELD_HOME
    gx, gz = FIELD_EDGE
    spires = [S(3, SHARD_SPIRE, x, z) for x, z in FIELD_SPIRES]
    mission(f, 19, 'dead_zone', 'Dead Zone',
            'The Shard has grown spires across the ground near the rift, and they fire on anything that moves, '
            'theirs or ours. Get a Watchman to the rift\'s edge in the north-east so we can see what lies '
            'beyond. Keep it alive.',
            'map.c_crystal_fields',
            [player_side(f, 1200, available=avail(f, *units3), research_done=base_research),
             enemy_side(e), enemy_side('alien', player=3)],
            [U(1, R['radar'], hx + 8, hz - 8, -0.785, tag='eye')]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 18, hz - 10, 3)]
            + [U(1, R['artillery'], x, z, -0.785) for x, z in spread(hx + 10, hz - 22, 2)]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 24, hz - 22, 3)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10)]
            + [U(2, E['light'], x, z) for x, z in spread(40, 10, 3)] + [U(2, E['heavy'], gx - 16, gz + 10)],
            [S(1, R['pad'], hx, hz)] + spires,
            [('edge', 'Bring the Watchman to the rift\'s edge', 'primary'), ('eye', 'Keep the Watchman alive', 'primary')],
            [
                T('intro', at(0), msg('Those spires shoot anything that moves. Ours, theirs, it does not matter.', f)),
                hint_at(4, 'Longbows outrange the spires. Keep the Watchman behind them.'),
                *pressure(f, (gx - 6, gz + 6), (hx, hz), start=300, roles=('heavy', 'light', 'missile')),
                T('patrol', at(240), msg('Arcadian patrol coming down from the rift!', f, 'field'),
                  spawn(2, E['light'], 3, gx - 10, gz + 10, tag='patrol'), attack('patrol', hx, hz)),
                T('spire1', standing(3, SHARD_SPIRE, 5), msg('One spire is down. It just shattered.', f, 'ops')),
                T('eyeLost', gone('eye'), failed('eye'), {'t': 'lose', 'reason': 'radarLost'}),
                T('edge', {'t': 'unitEscorted', 'tag': 'eye', 'x': gx, 'z': gz, 'radius': 12},
                  msg('We can see past the edge now. Colonel, it is enormous.', f, 'ops'), done('edge'), done('eye')),
            ],
            relations=at_war(2, 3),
            first_loss=('We lost one! Stay out of the spires\' reach!', 'field'),
            debrief='Beyond the edge the Shard is the size of a hill, and two broods feed on it. We break them '
                    'before they grow.')

    # 20: two rival broods, hostile to each other as well as to the player.
    hx, hz = RIFT_HOME
    a_x, a_z = RIFT_ENEMY_A
    b_x, b_z = RIFT_ENEMY_B
    mission(f, 20, 'brood_war', 'Rival Broods',
            'Without the Matriarch two broods hold the rift, and they hate each other almost as much as they '
            'hate us: one to the east, one to the north. Let them bleed each other, then destroy both of their '
            'Landing Rings.',
            'map.c_rift',
            [player_side(f, 1600, available=avail(f, *units3), research_done=base_research),
             enemy_side(e, 'ai', ore=300, metal=100, difficulty='hard'),
             # On Hard the northern side stays Easy: two active bases at once beat every soak seed.
             enemy_side(e, 'ai', ore=200, metal=100, difficulty='easy', player=3, hard_difficulty='easy')],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 16, hz - 14, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 26, hz - 4, 3)]
            + [U(1, R['artillery'], hx + 10, hz - 22), U(1, R['missile'], hx + 20, hz - 20)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10), U(1, R['miner'], hx + 2, hz + 12),
               U(1, R['tug'], hx + 8, hz + 8)]
            + [U(2, E['light'], x, z) for x, z in spread(a_x - 12, a_z, 3)] + [U(2, E['miner'], a_x + 8, a_z + 4)]
            + [U(3, E['light'], x, z) for x, z in spread(b_x, b_z + 12, 3)] + [U(3, E['miner'], b_x + 4, b_z + 8)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], a_x, a_z), S(2, E['turret'], a_x - 18, a_z + 4),
             S(3, E['pad'], b_x, b_z), S(3, E['turret'], b_x - 4, b_z + 18)],
            [('a', 'Destroy the eastern brood\'s Landing Ring', 'primary'),
             ('b', 'Destroy the northern brood\'s Landing Ring', 'primary')],
            [
                T('intro', at(0), msg('Two broods, and they hate each other almost as much as us.', f)),
                hint_at(4, 'The northern brood is weaker. Take it first, or let them fight.'),
                *pressure(f, (a_x - 8, a_z + 8), (hx, hz), start=360, cond=built(2, E['pad'])),
                say_at(240, 'Scouts say the broods are clashing near the rift. Good.', f, 'ops'),
                contact(f, hx, hz, 40, 'Here they come! Hold at the pad!'),
                T('a', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('Eastern Ring down!', f, 'field'), done('a')),
                T('b', {'t': 'allDestroyed', 'side': 3, 'unitType': E['pad']},
                  msg('Northern Ring down!', f, 'field'), done('b')),
                T('both', all_of(obj_done('a'), obj_done('b')),
                  msg('Both broods broken. Now only the spires hold the rift open.', f)),
            ],
            relations=at_war(2, 3),
            first_loss=('Lancer down! Keep together!', 'field'),
            debrief='Both broods are broken. Five spires anchor the rift to Vesper; shatter them and it starts '
                    'to fail.')

    # 21: the anchors.
    hx, hz = FIELD_HOME
    gx, gz = FIELD_EDGE
    mission(f, 21, 'anchor_point', 'Anchor Point',
            'The Shard\'s spires anchor the rift to Vesper. The Arcadians are trying to bend the Shard to their '
            'will and hold the rift open for the swarm, though it burns them too. They will throw everything they '
            'have at you. Shatter all five spires.',
            'map.c_crystal_fields',
            [player_side(f, 1600, available=avail(f, *units3), research_done=base_research),
             enemy_side(e, 'ai', ore=800, metal=150, difficulty='hard'), enemy_side('alien', player=3)],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 16, hz - 14, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 26, hz - 4, 3)]
            + [U(1, R['artillery'], x, z, -0.785) for x, z in spread(hx + 10, hz - 24, 2)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10), U(1, R['miner'], hx + 2, hz + 12),
               U(1, R['tug'], hx + 8, hz + 8)]
            + [U(2, E['light'], x, z) for x, z in spread(gx - 14, gz + 14, 4)] + [U(2, E['miner'], gx + 8, gz + 4)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], gx, gz), S(2, E['turret'], gx - 20, gz + 6)] + spires,
            [('anchors', 'Shatter all five spires', 'primary')],
            [
                T('intro', at(0), msg('Five spires anchor the rift. They will throw everything at you.', f)),
                hint_at(4, 'Longbows outrange the spires. Keep tanks back until they are down.'),
                *pressure(f, (gx - 8, gz + 8), (hx, hz), start=360, cond=built(2, E['pad'])),
                contact(f, hx, hz, 40, 'Here they come! Everything they have!'),
                T('spire1', standing(3, SHARD_SPIRE, 5), msg('First anchor is down. The rift flickered.', f, 'ops')),
                T('spire3', standing(3, SHARD_SPIRE, 3), msg('Three down. The rift is shrinking!', f, 'ops')),
                T('anchors', {'t': 'allDestroyed', 'side': 3, 'unitType': SHARD_SPIRE},
                  msg('Last spire is gone! Look at the sky!', f, 'field'), done('anchors')),
                pad_lost(f),
            ],
            # The brood wants the rift open: it leaves the anchors alone (at war with them, it shattered
            # all five for a player who never moved).
            first_loss=('Lancer down! Stay out of spire range!', 'field'),
            debrief='The anchors are shattered and the rift is failing. One last push: the Shard itself, and the '
                    'hive feeding on it.')

    # 22: finale. The Shard sits in the middle and fires on everyone. The hive has more stock than
    # in mission 21, and the reserves (smaller than before) only land once the Shard is down.
    hx, hz = RIFT_HOME
    sx, sz = RIFT_SHARD
    shard = [S(3, SHARD_CORE, sx, sz)] + [S(3, SHARD_SPIRE, sx + dx, sz + dz) for dx, dz in [(-16, 0), (0, 16), (14, -12)]]
    mission(f, 22, 'close_the_rift', 'Close the Rift',
            'This is it. The anchor spires are down and the rift is failing, but the Shard and its last spires '
            'still hold it open, and the last Arcadian hive has dug in beside it to feed on its power. Destroy '
            'the Shard and both of the hive\'s Landing Rings, and the rift closes for good.',
            'map.c_rift',
            [player_side(f, 2400, available=avail(f, *units3), research_done=base_research),
             FINALE_AI(e, ore=900), enemy_side('alien', player=3)],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 16, hz - 14, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 26, hz - 4, 4)]
            + [U(1, R['artillery'], x, z, -0.785) for x, z in spread(hx + 10, hz - 24, 3)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10), U(1, R['miner'], hx + 2, hz + 12),
               U(1, R['tug'], hx + 8, hz + 8)]
            + [U(2, E['light'], x, z) for x, z in spread(a_x - 12, a_z, 4)] + [U(2, E['heavy'], a_x - 16, a_z + 10)]
            + [U(2, E['miner'], a_x + 8, a_z + 4), U(2, E['tug'], a_x + 4, a_z + 10)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], a_x, a_z), S(2, E['pad'], b_x, b_z),
             S(2, E['turret'], a_x - 20, a_z + 4), S(2, E['turret'], b_x - 4, b_z + 20), S(2, E['tower_radar'], a_x + 12, a_z - 12),
             S(2, E['tower_radar'], b_x + 14, b_z + 6)] + shard,
            [('shard', 'Destroy the Shard', 'primary'), ('hive', "Destroy the hive's two Landing Rings", 'primary')],
            [
                T('intro', at(0), msg('This is it. Break the Shard, then the hive. Close the rift.', f)),
                hint_at(4, 'The Shard fires on anything near it. Break its spires with artillery first.'),
                *pressure(f, (b_x - 8, b_z + 8), (hx, hz), start=420, every=60, cond=built(2, E['pad'])),
                contact(f, hx, hz, 40, 'The hive is coming out to meet us!'),
                T('spire1', standing(3, SHARD_SPIRE, 3), msg('One of the Shard\'s spires is down.', f, 'ops')),
                T('shard', {'t': 'allDestroyed', 'side': 3, 'unitType': SHARD_CORE}, done('shard'),
                  msg('The Shard is down! Reserves are landing at your pad.', f),
                  spawn(1, R['heavy'], 2, hx + 18, hz - 8, drop=True), spawn(1, R['light'], 2, hx + 8, hz - 18, drop=True)),
                T('ring1', standing(2, E['pad'], 2), msg('One Ring down! One to go!', f, 'field')),
                T('hive', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']}, done('hive')),
                T('closed', all_of(obj_done('shard'), obj_done('hive')),
                  msg('That is the last of them. The rift is closing. It is over.', f)),
                pad_lost(f),
            ],
            relations=at_war(2, 3),
            first_loss=('Lancer down! Keep pushing!', 'field'),
            epilogue='The Shard shattered, and with nothing to hold it open, the rift collapsed. Across Vesper the '
                     'last Arcadian machines fell still. For the first time since Halden went silent, the sky over '
                     'the colonies is clear.',
            debrief='The rift is closed and the sky over Vesper is ours again. Rest now; you have earned it.')


def act3_alien():
    f, e = 'alien', 'human'
    R, E = ROLE[f], ROLE[e]
    disc_research = research(f, *ACT2_BASE, 'artillery', 'repair', 'hover', 'disc')
    base_research = research(f, *ACT2_BASE, 'artillery', 'repair', 'hover', 'air')
    # Arcadians also get the Dragonfly, an interceptor that only hits aircraft.
    units3 = ACT3_UNITS + ('dragonfly',)

    # 15: from the north-east corner of Highwater. Terran Condors bomb the nest from an Airfield in
    # the south-west; Dragonflies and Flares bring them down, and the Airfield has to burn.
    hx, hz = HIGH_ENEMY
    ex, ez = HIGH_HOME
    (b1, w1), (b2, w2) = raid_waves('bombers', 60, 150, 2)
    mission(f, 15, 'hive_roost', 'Aerie',
            'At the heart of the rift the Shard has stirred, and its crystals burn brood and Terran alike. '
            'Terran Condors now bomb the nest from an Airfield in the south-west. Grow an Aerie, raise '
            'Dragonflies, bring the bombers down and burn their Airfield.',
            'map.c_highwater',
            [player_side(f, 1100, available=avail(f, *units3), research_done=base_research), enemy_side(e)],
            [U(1, R['light'], x, z, 2.356) for x, z in spread(hx - 14, hz + 12, 3)]
            + [U(1, R['missile'], x, z, 2.356) for x, z in spread(hx - 20, hz + 4, 2)]
            + [U(1, R['miner'], hx + 10, hz + 2), U(1, R['tug'], hx + 4, hz - 10), U(1, R['tug'], hx - 2, hz - 10)]
            + [U(2, E['light'], x, z, -0.785) for x, z in spread(ex + 12, ez - 10, 2)],
            [S(1, R['pad'], hx, hz), S(2, E['air_base'], ex, ez), S(2, E['battery'], ex + 16, ez - 4),
             S(2, E['turret'], ex + 14, ez - 18)],
            [('roost', 'Grow an Aerie', 'primary'),
             ('bombers', 'Bring down both Condor wings', 'primary'),
             ('field', 'Destroy the Terran Airfield', 'primary')],
            [
                T('intro', at(0), msg('Terran bombers hunt the brood. Grow an Aerie and raise Dragonflies.', f)),
                hint_at(4, 'Dragonflies hunt only fliers. Flares can hit them too.'),
                T('roost', built(1, R['air_base']), done('roost')),
                # Bombers only take off while their Airfield stands (once it burns, whatever is
                # still up runs dry and falls); the objective is met either way.
                T('wing1', all_of(w1, built(2, E['air_base'])), msg('Condors overhead! They want the Ring!', f, 'field'),
                  spawn(2, E['bomber'], 2, ex + 20, ez, tag=b1, launch=True), attack(b1, hx, hz)),
                T('wing2', all_of(w2, built(2, E['air_base'])), msg('More bombers rising from their Airfield.', f, 'ops'),
                  spawn(2, E['bomber'], 2, ex, ez - 20, tag=b2, launch=True), attack(b2, hx, hz)),
                T('bombers', any_of(all_of(gone(b1), gone(b2)),
                                    all_of({'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']},
                                           {'t': 'allDestroyed', 'side': 2, 'unitType': E['bomber']})), done('bombers')),
                T('field', {'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']},
                  msg('Their Airfield burns. The bombers have no home.', f, 'field'), done('field')),
                T('skyOurs', all_of(*[obj_done(o) for o in ('roost', 'bombers', 'field')]),
                  msg('The sky belongs to the brood.', f)),
                pad_lost(f),
            ],
            first_loss=('A Lumen burns! Spread out!', 'field'),
            debrief='The sky is ours. Four Harpoon Batteries guard the plain beyond; we will burn them.')

    # 16: strike past anti-air; the Falcons keep coming while their Airfield stands.
    hx, hz = HIGH_HOME
    ex, ez = HIGH_ENEMY
    targets = [(40, -20), (20, -50), (60, -40), (50, 10)]
    mission(f, 16, 'burning_sky', 'Burning Sky',
            'Four Terran Harpoon Batteries cover the eastern plain, and their Falcons patrol above. Halos rule the '
            'sky: sweep the Falcons away so the Sunfalls and Gliders can burn all four batteries.',
            'map.c_highwater',
            [player_side(f, 900, available=avail(f, *units3), research_done=base_research), enemy_side(e)],
            [U(1, R['fighter'], hx + 6, hz - 6), U(1, R['fighter'], hx + 8, hz - 2), U(1, R['fighter'], hx + 4, hz - 10)]
            + [U(1, R['artillery'], x, z, -0.785) for x, z in spread(hx + 12, hz - 20, 2)]
            + [U(1, R['hover'], x, z, -0.785) for x, z in spread(hx + 18, hz - 12, 3)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10)]
            + [U(2, E['light'], x + 6, z + 6, 2.356) for x, z in targets[:2]],
            [S(1, R['pad'], hx, hz), S(1, R['air_base'], hx + 10, hz - 18), S(2, E['air_base'], ex, ez)]
            + [S(2, E['battery'], x, z) for x, z in targets],
            [('towers', 'Destroy the four Harpoon Batteries', 'primary'),
             ('field', 'Destroy the Airfield their Falcons fly from', 'optional')],
            [
                T('intro', at(0), msg('Halos rule the sky. Sweep the Falcons away, then burn the batteries.', f)),
                hint_at(4, 'Launch the Halos first, then send the Sunfalls and Gliders.'),
                *pressure(f, (ex + 8, ez - 8), (hx, hz), start=300, cond=built(2, E['battery'])),
                T('patrol', all_of(at(60), built(2, E['air_base'])), msg('Falcons rising from their Airfield!', f, 'field'),
                  spawn(2, E['fighter'], 2, ex - 10, ez + 10, tag='patrol', launch=True), attack('patrol', hx, hz)),
                T('patrol2', all_of(at(260), built(2, E['air_base'])),
                  msg('More Falcons. Their Airfield keeps sending them.', f, 'ops'),
                  spawn(2, E['fighter'], 2, ex - 10, ez + 10, tag='patrol2', launch=True), attack('patrol2', hx, hz)),
                T('battery1', standing(2, E['battery'], 4), msg('One battery burns!', f, 'field')),
                T('towers', {'t': 'allDestroyed', 'side': 2, 'unitType': E['battery']},
                  msg('The last battery is ash. The plain is open.', f, 'field'), done('towers')),
                T('field', {'t': 'allDestroyed', 'side': 2, 'unitType': E['air_base']}, done('field')),
                pad_lost(f),
            ],
            first_loss=('We lost one! Stay clear of the batteries!', 'field'),
            debrief='The plain burns and the way east is open. The brood has grown its first Discs; let the '
                    'Terrans see them.')

    # 17: Discs hunt a moving tank column.
    route = [(60, 60), (0, 70), (-60, 20), (-80, -40)]
    mission(f, 17, 'the_disc', 'The Disc',
            'The brood has grown its first Discs, heavy saucers that burn whatever lies beneath them. A Terran tank '
            'column is crossing the plain toward the western pass. Burn it before it gets through.',
            'map.c_highwater',
            [player_side(f, 1000, available=avail(f, *units3, 'saucer'), research_done=disc_research), enemy_side(e)],
            [U(1, R['saucer'], hx + 6, hz - 6), U(1, R['saucer'], hx + 8, hz - 2), U(1, R['saucer'], hx + 4, hz - 10)]
            + [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 16, hz - 14, 3)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10)]
            + [U(2, E['light'], x, z, 2.356, tag='column') for x, z in spread(ex, ez + 20, 4)]
            + [U(2, E['heavy'], ex - 10, ez + 12, 2.356, tag='column'), U(2, E['missile'], ex + 8, ez + 28, 2.356, tag='column')],
            [S(1, R['pad'], hx, hz), S(1, R['air_base'], hx + 10, hz - 18), S(1, R['air_base'], hx + 22, hz - 10)],
            [('column', 'Destroy the tank column before it reaches the western pass', 'primary')],
            [
                T('intro', at(0), msg('Burn the column before the pass. Kill their Javelin first.', f),
                  reveal(route[-1][0], route[-1][1], 14, 60)),
                hint_at(4, 'Discs must fly right over the column to burn it. Launch them from the Aerie.'),
                *[T(f'leg{i}', at(30 + i * 110), attack('column', x, z)) for i, (x, z) in enumerate(route)],
                say_at(250, 'They turn west. The pass is close now.', f, 'ops'),
                T('javelin', {'t': 'unitsAlive', 'side': 2, 'unitType': E['missile'], 'op': '<=', 'count': 0},
                  msg('Their Javelin is scrap. The sky is safe.', f, 'field')),
                T('half', {'t': 'unitsAlive', 'tag': 'column', 'op': '<=', 'count': 3},
                  msg('Half the column burns!', f, 'field')),
                T('escaped', {'t': 'unitEscorted', 'tag': 'column', 'x': -80, 'z': -40, 'radius': 12},
                  failed('column'), {'t': 'lose', 'reason': 'columnEscaped'}),
                T('column', gone('column'), msg('Nothing left of the column but smoke.', f), done('column')),
            ],
            first_loss=('A Disc falls! Mind their missiles!', 'field'),
            debrief='The column burned on the plain. The Coalition calls to orbit through a relay south-west of '
                    'the nest, and it must fall.')

    # 18: strike the relay while both colonies send raids.
    ax, az = TWIN_A
    bx, bz = TWIN_B
    ex, ez = TWIN_ENEMY
    rx, rz = 30, 40
    raid_times = [60, 150, 240, 330, 420, 510]
    raids = []
    for i, sec in enumerate(raid_times):
        sx_, sz_ = (ax, az) if i % 2 == 0 else (bx, bz)
        group = [spawn(2, E['light'], 2 + i // 3, sx_, sz_, tag=f'w{i}')]
        if i >= 2:
            group.append(spawn(2, E['heavy'], 1 + i // 5, sx_, sz_, tag=f'w{i}'))
        if i >= 4:
            group.append(spawn(2, E['missile'], 1, sx_, sz_, tag=f'w{i}'))
        line = ([msg('Raiders from the western colony!', f, 'field')] if i == 0 else
                [msg('Now the southern colony sends its own.', f, 'ops')] if i == 1 else [])
        raids.append(T(f'w{i}', at(sec), *line, *group, attack(f'w{i}', ex, ez)))
    mission(f, 18, 'orbital_relay', 'Orbital Relay',
            'The Coalition\'s orbital relay stands on the plain south-west of our nest; through it the colonies '
            'call to orbit for help. Destroy the relay tower and its guns while both colonies send raids at '
            'the nest.',
            'map.c_twin_colonies',
            [player_side(f, 1300, available=avail(f, *units3, 'saucer'), research_done=disc_research),
             enemy_side(e)],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(ex - 18, ez + 14, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(ex - 24, ez + 4, 2)]
            + [U(1, R['artillery'], ex - 10, ez + 20), U(1, R['miner'], ex + 10, ez + 2), U(1, R['tug'], ex + 4, ez + 10)]
            + [U(2, E['light'], x, z) for x, z in spread(rx - 8, rz - 8, 3)] + [U(2, E['missile'], rx + 10, rz)],
            [S(1, R['pad'], ex, ez), S(1, R['turret'], ex - 14, ez + 14),
             S(2, E['tower_radar'], rx, rz), S(2, E['turret'], rx - 12, rz - 6), S(2, E['turret'], rx + 6, rz - 12),
             S(2, E['pad'], ax, az), S(2, E['pad'], bx, bz)],
            [('relay', 'Destroy the relay tower', 'primary'), ('guns', "Destroy the relay's Bastion Guns", 'primary'),
             ('nest', 'Keep your Landing Ring', 'primary')],
            [
                T('intro', at(0), msg('The relay is south-west of the nest. Raids will come from both colonies.', f)),
                hint_at(4, 'Sunfalls outrange the relay\'s guns. Keep a Lumen ahead to spot.'),
                *raids,
                T('gun1', standing(2, E['turret'], 2), msg('One relay gun is down!', f, 'field')),
                T('relay', {'t': 'allDestroyed', 'side': 2, 'unitType': E['tower_radar']},
                  msg('The relay is dust. They call into silence now.', f, 'ops'), done('relay')),
                T('guns', {'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']}, done('guns')),
                T('nestKept', all_of(obj_done('relay'), obj_done('guns')), done('nest')),
                pad_lost(f, 'nest'),
            ],
            first_loss=('A Lumen falls. The colonies bite!', 'field'),
            debrief='Their relay is dust and the colonies call into silence. Now the brood nests among the '
                    'Shard\'s crystals.')

    # 19: hold the nest while the spires wake. Two spires grow inside the nest, and the Terran
    # columns come along the north edge, clear of the outer spire field.
    hx, hz = FIELD_HOME
    gx, gz = FIELD_EDGE
    nest_spires = [(100, -76), (76, -100)]
    spires = [S(3, SHARD_SPIRE, x, z) for x, z in FIELD_SPIRES + nest_spires]
    wx, wz = -100, -70
    lines = {0: ('Terrans from the north-west!', 'field'), 2: ('Another column. Heavier this time.', 'ops'),
             4: ('Their last push! Flares with it!', 'field')}
    waves = [T(f't{i}', at(90 + i * 110),
               *([msg(lines[i][0], f, lines[i][1])] if i in lines else []),
               spawn(2, E['light'], 2 + i, wx, wz, tag=f't{i}'),
               spawn(2, E['heavy'], 1 + i // 3, wx + 6, wz - 6, tag=f't{i}'),
               *([spawn(2, E['missile'], 1, wx + 6, wz + 6, tag=f't{i}')] if i >= 3 else []),
               attack(f't{i}', gx, gz))
             for i in range(5)]
    mission(f, 19, 'shard_song', 'Shard Song',
            'The brood has nested among the Shard\'s crystals at the rift; two spires grow inside the nest itself. '
            'Learn the Shard\'s song and the rift will open wide, but it serves no one. Hold the nest for ten '
            'minutes against the Terrans and the spires both.',
            'map.c_crystal_fields',
            [player_side(f, 1400, available=avail(f, *units3, 'saucer'), research_done=disc_research),
             enemy_side(e), enemy_side('alien', player=3)],
            [U(1, R['heavy'], x, z, 2.356) for x, z in spread(gx - 16, gz + 14, 3)]
            + [U(1, R['artillery'], x, z, 2.356) for x, z in spread(gx - 8, gz + 22, 2)]
            + [U(1, R['light'], x, z, 2.356) for x, z in spread(gx - 24, gz + 4, 3)]
            + [U(1, R['repair'], gx - 4, gz + 10), U(1, R['miner'], gx + 10, gz - 2), U(1, R['tug'], gx + 4, gz - 10)],
            # A second Sentinel: with the two nest spires awake, one lost the nest on a third of seeds.
            [S(1, R['pad'], gx, gz), S(1, R['turret'], gx - 18, gz + 2), S(1, R['turret'], gx + 2, gz + 18)] + spires,
            [('hold', 'Hold the nest for 10 minutes', 'primary'),
             ('spires', 'Shatter the two spires inside the nest', 'optional')],
            [
                T('intro', at(0), msg('The spires are quiet for now. Two grow inside the nest. Be ready.', f)),
                hint_at(4, 'Sunfalls can break a spire from beyond its reach.'),
                T('wake', at(120), msg('The Shard is singing. The spires are turning on us!', f),
                  {'t': 'setRelation', 'a': 1, 'b': 3, 'relation': 'hostile'}),
                *waves,
                say_at(300, 'Half the song is sung. Hold.', f, 'ops'),
                T('spires', all_of(*[{'t': 'not', 'cond': built(3, SHARD_SPIRE, 1, x, z, 3)} for x, z in nest_spires]),
                  msg('The nest spires are shattered!', f, 'field'), done('spires')),
                pad_lost(f, 'hold'),
                T('held', at(600), msg('The song is ours. The rift will open wide.', f), done('hold')),
            ],
            relations=at_war(2, 3), neutral=(3,),
            first_loss=('An Aegis cracks! The crystals bite!', 'field'),
            debrief='We held, and the Shard\'s song is ours to learn. The Coalition has hired mercenaries to keep '
                    'us from the rift.')

    # 20: the brood comes out of the east; the mercenaries (weak, near, to the north) and the
    # Coalition (strong, far, in the south-west) fly two banners. Break the mercenaries and they
    # stop fighting.
    hx, hz = RIFT_ENEMY_A
    m_x, m_z = RIFT_ENEMY_B
    c_x, c_z = RIFT_HOME
    mission(f, 20, 'two_banners', 'Two Banners',
            'With their relay gone, the Coalition has hired a mercenary company to hold the rift against us. '
            'The mercenaries sit close by in the north; the Coalition base lies far to the south-west. Break '
            'the mercenaries first, then destroy the Coalition\'s Landing Pad.',
            'map.c_rift',
            [player_side(f, 1600, available=avail(f, *units3, 'saucer'), research_done=disc_research),
             enemy_side(e, 'ai', ore=300, metal=100, difficulty='hard', team=2),
             # On Hard the mercenaries stay Easy: two active bases at once beat every soak seed.
             enemy_side(e, 'ai', ore=200, metal=100, difficulty='easy', player=3, team=2, hard_difficulty='easy')],
            [U(1, R['light'], x, z, 2.7) for x, z in spread(hx - 16, hz + 8, 4)]
            + [U(1, R['heavy'], x, z, 2.7) for x, z in spread(hx - 22, hz - 6, 3)]
            + [U(1, R['artillery'], hx - 8, hz + 18), U(1, R['missile'], hx - 18, hz + 18)]
            + [U(1, R['miner'], hx + 8, hz + 6), U(1, R['tug'], hx + 4, hz + 12), U(1, R['miner'], hx + 8, hz - 10),
               U(1, R['tug'], hx + 4, hz - 14)]
            + [U(2, E['light'], x, z) for x, z in spread(c_x + 16, c_z - 14, 3)] + [U(2, E['miner'], c_x - 10, c_z - 2)]
            + [U(3, E['light'], x, z) for x, z in spread(m_x, m_z + 12, 3)] + [U(3, E['miner'], m_x + 4, m_z + 8)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], c_x, c_z), S(2, E['turret'], c_x + 18, c_z - 4),
             S(3, E['pad'], m_x, m_z), S(3, E['turret'], m_x - 4, m_z + 18)],
            [('mercs', 'Destroy the mercenaries\' Landing Pad in the north', 'primary'),
             ('coalition', 'Destroy the Coalition Landing Pad in the south-west', 'primary')],
            [
                T('intro', at(0), msg('The Coalition paid hired guns to guard the rift. Break the hired ones first.', f)),
                hint_at(4, 'The mercenaries are close, to the north. The Coalition lies far to the south-west.'),
                *pressure(f, (m_x - 8, m_z + 8), (hx, hz), start=360, cond=built(3, E['pad']), side=3),
                contact(f, hx, hz, 40, 'Hired tanks at the Ring!', side=3),
                T('mercs', {'t': 'allDestroyed', 'side': 3, 'unitType': E['pad']},
                  msg('The hired ones flee! They will not die for Coalition pay.', f, 'field'),
                  {'t': 'setRelation', 'a': 1, 'b': 3, 'relation': 'neutral'}, done('mercs')),
                say_at(300, 'Coalition tanks gather in the south-west.', f, 'ops'),
                T('coalition', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']},
                  msg('The Coalition pad burns!', f, 'field'), done('coalition')),
                T('both', all_of(obj_done('mercs'), obj_done('coalition')), msg('Both banners have fallen.', f)),
                pad_lost(f),
            ],
            first_loss=('A Lumen falls! Keep the brood together!', 'field'),
            debrief='Both banners are torn down and the rift is ours to reach. Only the citadel\'s ring of guns '
                    'still stands before Vesper.')

    # 21: the citadel's outer ring.
    hx, hz = FIELD_HOME
    gx, gz = FIELD_EDGE
    ring = [(-50, 30), (-30, 50), (-60, 60), (-20, 20), (-70, 10), (-10, 70)]
    mission(f, 21, 'citadel_walls', 'Citadel Walls',
            'Only the Coalition citadel still stands between the swarm and Vesper. It is ringed by gun towers: '
            'break the outer ring and destroy every Bastion Gun.',
            'map.c_crystal_fields',
            [player_side(f, 1600, available=avail(f, *units3, 'saucer'), research_done=disc_research),
             enemy_side(e, 'ai', ore=800, metal=150, difficulty='hard')],
            [U(1, R['light'], x, z, 2.356) for x, z in spread(gx - 16, gz + 14, 4)]
            + [U(1, R['heavy'], x, z, 2.356) for x, z in spread(gx - 26, gz + 4, 3)]
            + [U(1, R['artillery'], x, z, 2.356) for x, z in spread(gx - 10, gz + 24, 2)]
            + [U(1, R['miner'], gx + 10, gz + 2), U(1, R['tug'], gx + 4, gz - 10), U(1, R['miner'], gx - 2, gz - 12),
               U(1, R['tug'], gx - 8, gz - 8)]
            + [U(2, E['light'], x, z) for x, z in spread(hx + 14, hz - 14, 4)] + [U(2, E['miner'], hx - 8, hz - 4)],
            [S(1, R['pad'], gx, gz), S(2, E['pad'], hx, hz)] + [S(2, E['turret'], x, z) for x, z in ring],
            [('walls', 'Destroy every Bastion Gun', 'primary')],
            [
                T('intro', at(0), msg('Sunfalls outrange the guns. Shell them from a distance.', f)),
                hint_at(4, 'Keep a Lumen ahead of the Sunfalls to spot the guns for them.'),
                contact(f, gx, gz, 40, 'Coalition tanks at the nest!'),
                T('gun1', standing(2, E['turret'], 6), msg('The first gun is rubble!', f, 'field')),
                T('gun3', standing(2, E['turret'], 3), msg('Half the ring is down. Keep breaking it.', f, 'ops')),
                T('walls', {'t': 'allDestroyed', 'side': 2, 'unitType': E['turret']},
                  msg('The walls are down! The citadel is naked!', f, 'field'), done('walls')),
                pad_lost(f),
            ],
            first_loss=('A Lumen falls at the wall!', 'field'),
            debrief='The walls are down. Two radar towers still carry the citadel\'s commands; silence them, and '
                    'Vesper falls.')

    # 22: finale. The reserves hatch when the first Radar Tower falls; the Shard should be left standing.
    hx, hz = RIFT_HOME
    a_x, a_z = RIFT_ENEMY_A
    b_x, b_z = RIFT_ENEMY_B
    sx, sz = RIFT_SHARD
    shard = [S(3, SHARD_CORE, sx, sz)] + [S(3, SHARD_SPIRE, sx + dx, sz + dz) for dx, dz in [(-16, 0), (0, 16), (14, -12)]]
    mission(f, 22, 'vesper_falls', 'Vesper Falls',
            'The citadel\'s walls are down. Destroy its two Radar Towers, which carry its commands, and every '
            'Landing Pad, and Vesper belongs to the swarm. Keep clear of the Shard: it burns us still, and the '
            'swarm needs it whole.',
            'map.c_rift',
            [player_side(f, 2000, available=avail(f, *units3, 'saucer'), research_done=disc_research),
             FINALE_AI(e, ore=300), enemy_side('alien', player=3)],
            [U(1, R['light'], x, z, -0.785) for x, z in spread(hx + 16, hz - 14, 4)]
            + [U(1, R['heavy'], x, z, -0.785) for x, z in spread(hx + 26, hz - 4, 4)]
            + [U(1, R['artillery'], x, z, -0.785) for x, z in spread(hx + 10, hz - 24, 3)]
            + [U(1, R['miner'], hx - 10, hz - 2), U(1, R['tug'], hx - 4, hz + 10), U(1, R['miner'], hx + 2, hz + 12),
               U(1, R['tug'], hx + 8, hz + 8)]
            + [U(2, E['light'], x, z) for x, z in spread(a_x - 12, a_z, 4)] + [U(2, E['heavy'], a_x - 16, a_z + 10)]
            + [U(2, E['miner'], a_x + 8, a_z + 4), U(2, E['tug'], a_x + 4, a_z + 10)],
            [S(1, R['pad'], hx, hz), S(2, E['pad'], a_x, a_z), S(2, E['pad'], b_x, b_z),
             S(2, E['turret'], a_x - 20, a_z + 4), S(2, E['turret'], b_x - 4, b_z + 20), S(2, E['tower_radar'], a_x + 12, a_z - 12),
             S(2, E['tower_radar'], b_x + 14, b_z + 6)] + shard,
            [('towers', 'Destroy both Radar Towers', 'primary'), ('pads', 'Destroy every Landing Pad', 'primary'),
             ('shard', 'Leave the Shard standing', 'optional')],
            [
                T('intro', at(0), msg('Two towers carry the citadel\'s voice. Silence them, then break every pad.', f)),
                hint_at(4, 'Go round the Shard. It fires on anything near it.'),
                *pressure(f, (b_x - 8, b_z + 8), (hx, hz), start=480, every=55, cond=built(2, E['pad'])),
                contact(f, hx, hz, 40, 'Coalition tanks at the Ring!'),
                T('reserves', standing(2, E['tower_radar'], 2),
                  msg('One tower is silent. The brood reserves hatch at your Ring!', f, 'ops'),
                  spawn(1, R['heavy'], 4, hx + 18, hz - 8, drop=True), spawn(1, R['light'], 4, hx + 8, hz - 18, drop=True)),
                T('towers', {'t': 'allDestroyed', 'side': 2, 'unitType': E['tower_radar']},
                  msg('Both towers dark! The citadel is deaf!', f, 'field'), done('towers')),
                T('pads', {'t': 'allDestroyed', 'side': 2, 'unitType': E['pad']}, done('pads')),
                T('shardBroken', {'t': 'allDestroyed', 'side': 3, 'unitType': SHARD_CORE}, failed('shard'),
                  msg('You broke the Shard? Foolish child. The rift weakens.', f)),
                T('fallen', all_of(obj_done('towers'), obj_done('pads')),
                  msg('Vesper is ours. Let the swarm descend.', f), done('shard')),
                pad_lost(f),
            ],
            relations=at_war(2, 3),
            first_loss=('A Lumen falls. Keep pushing!', 'field'),
            epilogue='The citadel\'s last tower fell silent, and the Coalition\'s hold on Vesper broke with it. '
                     'Above the plains the rift opened wide, and the rest of the swarm began its descent. Vesper '
                     'is ours.',
            debrief='Vesper is ours, and the swarm descends through the open rift. You have grown well, '
                    'brood-mind.')


act3_human()
act3_alien()

# ---------------------------------------------------------------- training

# Five short lessons, one idea each, all Terran (the outline: drops, mining, combat, research,
# air). Every lesson is a chain of steps: the objective line always says what to do next, a
# step's goal ring only shows once the step before it is done, and Command tops up the ore a
# step needs, so a player who spent it elsewhere can't get stuck. There is no time limit and
# nothing in them can destroy the landing pad. The text matches the touch controls (see the
# Help screen and src/ui/input.ts).

TRAINING = []
COACH = 'Command'
H = ROLE['human']
A = ROLE['alien']

# Drill Yard: a small practice ground. The pad sits in the south-west with ore and a metal site
# round it; a low ridge with a gap crosses the middle, and the target range is beyond it.
YARD_PAD = (-40, 32)
add_map('map.t_drill_yard', 'Drill Yard', 150, [YARD_PAD, (44, -40)], [
    ('ore', -60, 12, 1500), ('ore', -62, 50, 1500), ('ore', -22, 58, 1200), ('metal', -64, 32, 400),
], {
    'seed': 1301, 'roughness': 0.5, 'centreRidge': False, 'symmetric': False,
    'ridges': [{'x0': -8, 'z0': -74, 'x1': 2, 'z1': -10, 'height': 6, 'width': 6},
               {'x0': 6, 'z0': 14, 'x1': 14, 'z1': 74, 'height': 6, 'width': 6}],
    'hills': [{'x': 40, 'z': 40, 'radius': 18, 'height': 3}, {'x': -40, 'z': -40, 'radius': 20, 'height': 4}],
    'flats': [{'x': YARD_PAD[0], 'z': YARD_PAD[1], 'radius': 15}, {'x': 4, 'z': 2, 'radius': 8}],
})

# Kestrel Field: open ground for the research and air lessons. Metal by the pad, a target range
# out to the north-east.
FIELD_PAD = (-44, 40)
add_map('map.t_kestrel_field', 'Kestrel Field', 160, [FIELD_PAD, (50, -46)], [
    ('ore', -64, 22, 1500), ('ore', -26, 62, 1500), ('metal', -66, 58, 600), ('metal', -64, 40, 600),
], {
    'seed': 1402, 'roughness': 0.5, 'centreRidge': False, 'symmetric': False,
    'hills': [{'x': 10, 'z': 20, 'radius': 20, 'height': 3}, {'x': 40, 'z': 50, 'radius': 18, 'height': 4},
              {'x': -30, 'z': -40, 'radius': 22, 'height': 4}],
    'flats': [{'x': FIELD_PAD[0], 'z': FIELD_PAD[1], 'radius': 16}, {'x': 34, 'z': -30, 'radius': 12}],
})


def coach(text):
    return {'t': 'message', 'speaker': COACH, 'text': text}


def grant(ore=0, metal=0):
    g = {'t': 'grant', 'side': 1}
    if ore:
        g['ore'] = ore
    if metal:
        g['metal'] = metal
    return g


def has(unit, count=1):
    return {'t': 'unitsAlive', 'side': 1, 'unitType': unit, 'op': '>=', 'count': count}


def not_(cond):
    return {'t': 'not', 'cond': cond}


def step_open(steps, i):
    """True while step i is the current one: the step before is done and this one is not."""
    conds = [not_({'t': 'objectiveDone', 'id': steps[i][0]})]
    if i > 0:
        conds.insert(0, {'t': 'objectiveDone', 'id': steps[i - 1][0]})
    return conds


def topup(ore, have):
    """A step's safety net: while it is open, the player lacks `have` and has under `ore` ore,
    Command grants `ore` (so a wrong purchase, or a lost unit, never leaves the lesson stuck)."""
    return (ore, have)


def built(structure):
    return {'t': 'structureBuilt', 'side': 1, 'structureType': structure}


def lesson(order, slug, title, briefing, map_id, player, units, structures, steps, intro, enemy=True,
           extra=(), debrief=None):
    """steps: (id, objective text, condition, actions when the step starts[, topups]). The first
    step's actions run with the intro; a step's condition is only checked once the step before is
    done. topups: list of topup(ore, have) safety nets, one repeating trigger each."""
    triggers = [T('intro', at(0), coach(intro), *steps[0][3])]
    for i, (sid, _text, cond, _start, *rest) in enumerate(steps):
        when = cond if i == 0 else {'t': 'and', 'conds': [{'t': 'objectiveDone', 'id': steps[i - 1][0]}, cond]}
        do = [done(sid)]
        if i + 1 < len(steps):
            nid, ntext, _c, nstart, *_ = steps[i + 1]
            do += [{'t': 'setObjective', 'id': nid, 'status': 'add', 'text': ntext, 'kind': 'primary'}, *nstart]
        triggers.append(T(sid, when, *do))
        for k, (ore, have) in enumerate(rest[0] if rest else []):
            short = not_({'t': 'resourceReached', 'side': 1, 'ore': ore})
            # Silent: a top-up fires in the same tick as the step's own line, which it would bury.
            # The first lesson says once that Command tops up the ore a step needs.
            triggers.append(T(f'{sid}TopUp{k + 1}', {'t': 'and', 'conds': [*step_open(steps, i), not_(have), short]},
                              grant(ore), repeat=True))
    triggers += list(extra)
    TRAINING.append({
        'id': f'mission.training.{order}_{slug}', 'campaign': 'training', 'order': order, 'title': title,
        'briefing': briefing, 'mapId': map_id, 'sides': [player, enemy_side('alien')], 'units': units,
        'structures': structures,
        'objectives': [{'id': steps[0][0], 'text': steps[0][1], 'kind': 'primary'}],
        'triggers': triggers,
        'relations': at_war(1, 2) if enemy else [],
        'placeholder': False,
        **({'debrief': debrief} if debrief else {}),
    })


def ring(x, z, r=7):
    return area(1, x, z, r)


# 1. Drops: everything arrives by orbital drop onto the landing pad.
px, pz = YARD_PAD
lesson(1, 'drops', 'Drops',
       'Welcome, Commander. Nothing is built on Vesper: everything you buy is dropped from orbit onto your '
       'landing pad. Buy a few units, drive one about, and order your first building.',
       'map.t_drill_yard',
       player_side('human', 250, available=avail('human', 'light', 'scout', 'turret')),
       [], [S(1, H['pad'], px, pz)],
       [
           ('buy', 'Tap your landing pad to open Build, then tap the Lancer card', has(H['light']), [],
            [topup(100, has(H['light']))]),
           ('more', 'Buy two Outriders. They land one at a time; the strip at the top shows the queue',
            has(H['scout'], 2),
            [coach('Lancer down! Everything you buy lands on the pad, then drives off it.')],
            [topup(75, has(H['scout'], 2))]),
           ('drive', 'Tap one of your units to select it, then tap inside the ring to drive there',
            ring(-6, 10), [coach('All landed. Close Build with the X to see the whole map again.')]),
           ('tower', 'Buildings come by drop too. Open Build, tap Structures, buy a Bastion Gun. It sets itself up',
            built(H['turret']),
            [coach('Nicely driven. Command tops up your ore whenever a step needs it.')],
            [topup(150, built(H['turret']))]),
       ],
       'Your landing pad is the big square platform. Tap it to see what you can buy.',
       enemy=False,
       debrief='Drops done right, Commander. Next: the ore that pays for all of it.')

# 2. Mining: miners dig ore, haulers carry it home, ore pays for everything.
lesson(2, 'mining', 'Mining',
       'Ore pays for everything you buy. A Prospector digs ore and stacks it in crates by the field; a '
       'Hauler carries the crates home to your landing pad. Get the ore flowing and bank some.',
       'map.t_drill_yard',
       player_side('human', 0, available=avail('human', 'light', 'miner', 'tug')),
       [U(1, H['miner'], px - 10, pz - 2, 0.0), U(1, H['tug'], px - 10, pz + 6, 0.0)],
       [S(1, H['pad'], px, pz)],
       [
           ('dig', 'Tap the Prospector, then tap a pink ore field to start digging',
            {'t': 'resourceReached', 'side': 1, 'ore': 10}, []),
           ('crew', 'Buy a second Prospector and a second Hauler. Send the new Prospector to dig too',
            {'t': 'and', 'conds': [has(H['miner'], 2), has(H['tug'], 2)]},
            [coach('First load home! Haulers fetch the crates by themselves. Here is 150 ore for more workers.'),
             grant(150)],
            [topup(100, has(H['miner'], 2)), topup(50, has(H['tug'], 2))]),
           ('bank', 'Bank 400 ore. Your ore count is at the top of the screen',
            {'t': 'resourceReached', 'side': 1, 'ore': 400},
            [coach('Two crews dig twice as fast. Keep an idle miner busy: tap it, then an ore field.')]),
           ('spend', 'Ore buys everything. Spend some: buy a Lancer', has(H['light']),
            [coach('400 ore banked. Tanks, buildings and workers are all paid in ore.')],
            [topup(100, has(H['light']))]),
       ],
       'Your Prospector and Hauler are beside the pad. Ore fields are the pink rocks.',
       enemy=False,
       debrief='The ore is flowing. Next: four Lancers, a target range and a real fight.')

# 3. Combat: select, move, attack, attack-move, hold, groups.
targets = [(30, 4), (34, -4)]
road = [(30, -24), (36, -20)]
end_ring = (46, -40)
lesson(3, 'combat', 'Combat',
       'Four Lancers are yours to command. Learn to pick them, move them and fight with them. The '
       'Arcadian Darters on the range are light scouts, no match for four Lancers.',
       'map.t_drill_yard',
       player_side('human', 0, available=[]),
       [U(1, H['light'], x, z, 0.0) for x, z in spread(px + 12, pz - 4, 4, 5)]
       + [U(2, A['scout'], x, z, 3.1, tag='targets') for x, z in targets]
       + [U(2, A['scout'], x, z, 2.3) for x, z in road],
       [S(1, H['pad'], px, pz)],
       [
           ('move', 'Tap a Lancer to select it, then tap inside the ring to move it', ring(-14, 18, 6), []),
           ('all', 'Double-tap a Lancer to pick every Lancer on screen, or tap All army. Move them to the ring',
            ring(4, 2, 8), [coach('Well done. Drag one finger on the map to look around.')]),
           ('attack', 'Two Darters on the range. With your Lancers selected, tap a Darter to attack it',
            {'t': 'unitDestroyed', 'tag': 'targets'}, [coach('Through the gap is the target range.')]),
           ('advance', 'Tap Attack, then tap inside the far ring. Your Lancers fight anything on the way',
            ring(*end_ring, 8), [coach('Targets down. A plain move drives past enemies; an Attack move fights them.')]),
           ('hold', 'Select your Lancers and tap Hold: they stay put and fire at anything in range. Beat the raid',
            {'t': 'unitDestroyed', 'tag': 'raid'},
            [coach('Well fought. Arcadian raiders are coming through the gap behind you!'),
             spawn(2, A['scout'], 3, -46, -56, tag='raid'), attack('raid', end_ring[0], end_ring[1])]),
           ('group', 'Tap All army, then hold tile 1 to save them as a group. Tap 1, then tap the ring',
            ring(-14, 6, 8), [coach('Raid beaten. Groups let you pick a squad again with one tap.')]),
       ],
       'Units are selected by tapping them. Move by tapping the ground.',
       extra=[
           # Never run out of tanks: reinforcements land whenever only one is left, every time,
           # until the lesson is over.
           T('reinforce', {'t': 'and', 'conds': [{'t': 'unitsAlive', 'side': 1, 'op': '<=', 'count': 1},
                                                 not_({'t': 'objectiveDone', 'id': 'group'})]},
             coach('Reinforcements are landing at your pad.'), spawn(1, H['light'], 3, px + 10, pz - 6, drop=True),
             repeat=True),
       ],
       debrief='Well fought. Next: metal, research, and a Lancer that fires faster.')

# 4. Research: metal from a metal station pays for research and upgrades.
fx, fz = FIELD_PAD
lesson(4, 'research', 'Research',
       'New weapons need research, and research is paid in metal as well as ore. Set up a Metal Station, '
       'let a Hauler bring the metal home, then research a new tank and upgrade an old one.',
       'map.t_kestrel_field',
       player_side('human', 250, available=avail('human', 'missile', 'station', 'tug')),
       [U(1, H['light'], fx + 12, fz - 6, -0.7), U(1, H['light'], fx + 14, fz + 2, -0.7),
        U(1, H['tug'], fx - 2, fz - 12, 0.0)],
       [S(1, H['pad'], fx, fz)],
       [
           ('station', 'Open Build, tap Structures and buy a Metal Station. It drives to a blue metal site',
            built(H['station']), [], [topup(200, built(H['station']))]),
           ('metal', 'Bank 50 metal. Your Hauler fetches it from the station by itself',
            {'t': 'resourceReached', 'side': 1, 'metal': 50},
            [coach('Station up. Haulers carry metal home just like ore.')],
            # No Hauler left (dismantled or salvaged): one for the station.
            [topup(50, has(H['tug']))]),
           ('research', 'Open Build and tap the locked Javelin card to research Missiles',
            {'t': 'researchDone', 'side': 1, 'node': 'research.human.missiles'},
            [coach('Research costs metal and some ore.')],
            [topup(100, {'t': 'researchDone', 'side': 1, 'node': 'research.human.missiles'})]),
           ('upgrade', 'Missiles also unlock Fire rate. Select a Lancer, tap Upgrade, then tap Fire rate',
            {'t': 'upgraded', 'side': 1, 'upgrade': 'fireRate'},
            [coach('Missiles researched! Upgrades cost a little ore and metal.')],
            [topup(60, {'t': 'upgraded', 'side': 1, 'upgrade': 'fireRate'})]),
           ('javelin', 'Buy a Javelin. Units cost only ore; metal is for research and upgrades',
            has(H['missile']), [coach('That Lancer fires faster for the rest of the match.')],
            [topup(200, has(H['missile']))]),
       ],
       'Metal sites are the blue rocks by your pad. Tap your landing pad to open Build.',
       enemy=False,
       debrief='Research done and a Lancer upgraded. One lesson left: aircraft.')

# 5. Air: an airfield, fighters, and the few weapons that can hit aircraft.
range_ring = (34, -30)
lesson(5, 'air', 'Air',
       'Aircraft fly over hills and water, but they need an Airfield to land, refuel and rearm. Only '
       'some weapons can hit them: missiles and fighters. Build an air wing and put it to work.',
       'map.t_kestrel_field',
       player_side('human', 300, available=avail('human', 'missile', 'air_base', 'fighter'),
                   research_done=research('human', 'air', 'artillery')),
       [U(1, H['light'], fx + 12, fz - 6, -0.7), U(1, H['light'], fx + 14, fz + 2, -0.7)]
       + [U(2, A['scout'], x, z, 2.3, tag='darters') for x, z in [(range_ring[0] + 3, range_ring[1] - 2),
                                                                 (range_ring[0] - 3, range_ring[1] + 3)]],
       [S(1, H['pad'], fx, fz)],
       [
           ('airfield', 'Open Build, tap Structures and buy an Airfield. Aircraft land, refuel and rearm there',
            built(H['air_base']), [], [topup(300, built(H['air_base']))]),
           ('javelin', 'Lancers cannot hit aircraft. Buy a Javelin: its missiles can', has(H['missile']),
            [coach('Airfield up. Something is coming: get a weapon that can shoot upward.')],
            [topup(200, has(H['missile']))]),
           # The Dragonflies only come once a Javelin is there to meet them, so they are shot down
           # over the pad rather than left to run out of fuel somewhere.
           ('antiair', 'Shoot down both Dragonflies. Select the Javelin and tap one',
            {'t': 'unitDestroyed', 'tag': 'drones'},
            [coach('Arcadian Dragonflies overhead! They only hunt aircraft, but Lancers cannot touch them.'),
             spawn(2, A['dragonfly'], 2, 60, -60, tag='drones', launch=True), attack('drones', fx, fz)],
            # A Javelin lost before the Dragonflies are down is replaced the same way.
            [topup(200, has(H['missile']))]),
           ('falcon', 'Buy a Falcon. It parks on the Airfield until you launch it', has(H['fighter']),
            [coach('Only missiles, missile towers and fighters can hit aircraft.')],
            [topup(300, has(H['fighter']))]),
           ('fly', 'Tap the Falcon on the Airfield, tap Launch, then tap inside the ring',
            area(1, range_ring[0], range_ring[1], 10, unitType=H['fighter']), [],
            # A Falcon that ran out of fuel and crashed can be bought again.
            [topup(300, has(H['fighter']))]),
           ('strike', 'Falcons hit ground units too. Destroy both Darters. Empty Falcons fly home; launch them again',
            {'t': 'unitDestroyed', 'tag': 'darters'},
            [coach('Falcons carry little fuel and ammunition. They return to the Airfield by themselves.')]),
       ],
       'Aviation research is done for you. Tap your landing pad to open Build.',
       debrief='Training complete, Commander. Vesper is waiting.')


# ---------------------------------------------------------------- site spacing

# Ore and metal sites stay 12-14 m clear of every landing pad's edge, so pad traffic (arrivals
# driving off, haulers queueing at the three delivery spots) has room. Sites closer than that are
# pushed straight out from the pad; a station built on a moved site moves with it.
PAD_HALF = 6
SITE_GAP_MIN = 12
SITE_GAP_STEP = 1  # targets cycle 12, 13, 14 so sites don't all sit on one ring


# Hand-picked spots where pushing straight out would land a site on a cliff or in water
# (the generator can't see terrain; tests/unit/siteSpacing.test.ts checks every site).
SITE_SPOTS = {
    ('map.c_relay_road', -86, 58): (-78, 54),
    ('map.c_relay_road', -62, 86): (-68, 90),
}


def pad_gap(px, pz, x, z):
    return math.hypot(max(0.0, abs(x - px) - PAD_HALF), max(0.0, abs(z - pz) - PAD_HALF))


def space_sites():
    for m in MAPS:
        # The pads the missions actually place (map starts are only camera spots in the campaign).
        pads = []
        users = [ms for ms in MISSIONS + TRAINING if ms['mapId'] == m['id']]
        for ms in users:
            for st in ms['structures']:
                if st['structureType'].endswith('landing_pad') and (st['x'], st['z']) not in pads:
                    pads.append((st['x'], st['z']))
        if not pads:
            continue
        for i, dep in enumerate(m['deposits']):
            x0, z0 = dep['x'], dep['z']
            x, z = SITE_SPOTS.get((m['id'], x0, z0), (x0, z0))
            for _ in range(4):
                near = min(pads, key=lambda p: pad_gap(p[0], p[1], x, z))
                if pad_gap(near[0], near[1], x, z) >= SITE_GAP_MIN - 1e-6:
                    break
                # +1.5 so rounding to even metres never lands inside the minimum. Even
                # coordinates keep a station's footprint on the 2 m path grid, so haulers can
                # park within reach of it.
                target = SITE_GAP_MIN + SITE_GAP_STEP * (i % 3) + 1.5
                dx, dz = x - near[0], z - near[1]
                length = math.hypot(dx, dz)
                if length < 1e-6:
                    dx, dz, length = -near[0] or 1.0, -near[1], math.hypot(-near[0] or 1.0, -near[1])
                base = math.atan2(dz, dx)
                half = m['size'] / 2 - 6
                # Straight out from the pad; if the map edge is in the way, swing round the pad.
                for turn in [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6]:
                    angle = base + turn * math.radians(15)
                    ux, uz = math.cos(angle), math.sin(angle)
                    lo, hi = 0.0, 80.0
                    for _ in range(50):
                        mid = (lo + hi) / 2
                        if pad_gap(near[0], near[1], near[0] + ux * mid, near[1] + uz * mid) < target:
                            lo = mid
                        else:
                            hi = mid
                    x = 2 * round((near[0] + ux * hi) / 2)
                    z = 2 * round((near[1] + uz * hi) / 2)
                    if abs(x) <= half and abs(z) <= half:
                        break
                x = int(max(-half, min(half, x)))
                z = int(max(-half, min(half, z)))
            if (x, z) != (x0, z0):
                dep['x'], dep['z'] = x, z
                for ms in users:
                    for st in ms['structures']:
                        if (st['x'], st['z']) == (x0, z0):
                            st['x'], st['z'] = x, z
                print(f"  {m['id']}: {dep['kind']} ({x0},{z0}) -> ({x},{z})")


space_sites()

# ---------------------------------------------------------------- write

def write():
    with open(os.path.join(ROOT, 'src/data/maps.campaign.json'), 'w') as f:
        json.dump(MAPS, f, indent=2)
        f.write('\n')
    out_dir = os.path.join(ROOT, 'src/data/missions/campaign')
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        if name.endswith('.json'):
            os.remove(os.path.join(out_dir, name))
    lines = ['// Generated by tools/missions/build.py. Do not edit by hand.']
    names = []
    for i, m in enumerate(MISSIONS):
        file = m['id'].split('.', 1)[1].replace('.', '_') + '.json'
        with open(os.path.join(out_dir, file), 'w') as f:
            json.dump(m, f, indent=2)
            f.write('\n')
        lines.append(f"import m{i} from './campaign/{file}';")
        names.append(f'm{i}')
    lines.append('')
    lines.append(f"export const CAMPAIGN_MISSIONS: readonly unknown[] = [{', '.join(names)}];")
    with open(os.path.join(ROOT, 'src/data/missions/campaign.ts'), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    # Training lessons: src/data/missions/training_<n>_<slug>.json and the import list training.ts.
    for name in os.listdir(os.path.join(ROOT, 'src/data/missions')):
        if name.startswith('training_') and name.endswith('.json'):
            os.remove(os.path.join(ROOT, 'src/data/missions', name))
    lines = ['// Generated by tools/missions/build.py. Do not edit by hand.']
    names = []
    for i, m in enumerate(TRAINING):
        file = 'training_' + m['id'].split('.')[-1] + '.json'
        with open(os.path.join(ROOT, 'src/data/missions', file), 'w') as f:
            json.dump(m, f, indent=2)
            f.write('\n')
        lines.append(f"import t{i} from './{file}';")
        names.append(f't{i}')
    lines.append('')
    lines.append(f"export const TRAINING_MISSIONS: readonly unknown[] = [{', '.join(names)}];")
    with open(os.path.join(ROOT, 'src/data/missions/training.ts'), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'{len(MAPS)} maps, {len(MISSIONS)} missions, {len(TRAINING)} training missions')


write()
