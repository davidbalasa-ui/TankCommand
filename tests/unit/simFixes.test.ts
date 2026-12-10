import { describe, expect, it } from 'vitest';
import { createWorld, hashWorld, rankForKills, step } from '../../src/sim/world';
import { decodeSave, encodeSave } from '../../src/platform/saves';
import { loadResearchSides } from '../../src/sim/research';
import { placementValidity } from '../../src/sim/spawn';
import { missionMarkers, type MissionState } from '../../src/sim/triggers';
import { DIG_SLOTS } from '../../src/sim/workers';
import type { Command } from '../../src/sim/commands';
import type { Trigger } from '../../src/sim/missionSchema';
import type {
  SideState,
  SimStructureType,
  SimUnitType,
  StartStructure,
  StartUnit,
  UnitState,
  WorldState,
} from '../../src/sim/types';
import { minerType, padType, scoutType, tankType, tugType } from './simHelpers';

const SEC = 20;

const fighter = (o: Partial<SimUnitType> = {}): SimUnitType =>
  tankType({
    id: 'unit.test.fighter',
    role: 'air',
    movement: 'air',
    topSpeed: 16,
    accel: 10,
    turnDegPerSec: 200,
    turretTurnDegPerSec: 0,
    fireOnMove: false,
    hp: 90,
    air: { ammo: 6, fuelSec: 30, rearmSec: 2, cruiseHeight: 6 },
    weapon: {
      damage: 20,
      range: 9,
      reloadSec: 0.5,
      projectileSpeed: 60,
      accuracy: 1,
      splashRadius: 0,
      targets: ['air', 'ground'],
    },
    ...o,
  });

const artillery = (): SimUnitType =>
  tankType({
    id: 'unit.test.artillery',
    role: 'artillery',
    topSpeed: 0,
    sightRange: 40,
    weapon: {
      kind: 'shell',
      damage: 30,
      range: 34,
      reloadSec: 1,
      projectileSpeed: 25,
      accuracy: 1,
      splashRadius: 3,
      targets: ['ground', 'structure'],
    },
  });

const target = (): SimUnitType => tankType({ id: 'unit.test.target', topSpeed: 0, weapon: null, hp: 2000 });

const airBase = (): SimStructureType => padType({ id: 'structure.test.air_base', kind: 'airBase', airCapacity: 4 });
const tower = (): SimStructureType =>
  padType({
    id: 'structure.test.tower',
    kind: 'turret',
    footprint: { cellsX: 1, cellsZ: 1 },
    sightRange: 14,
    weapon: {
      damage: 20,
      range: 14,
      reloadSec: 0.5,
      projectileSpeed: 45,
      accuracy: 1,
      splashRadius: 0,
      targets: ['ground', 'structure'],
    },
    turretTurnDegPerSec: 360,
  });

interface BuildOptions {
  units?: StartUnit[];
  structures?: StartStructure[];
  deposits?: Array<{ kind: 'ore' | 'metal'; x: number; z: number; amount: number }>;
  fog?: boolean;
  sides?: SideState[];
  ore?: number;
}

function build(options: BuildOptions): WorldState {
  const units = new Map<string, SimUnitType>();
  for (const type of [tankType(), scoutType(), minerType(), tugType(), fighter(), artillery(), target()]) {
    units.set(type.id, type);
  }
  const structures = new Map<string, SimStructureType>();
  for (const type of [padType(), airBase(), tower()]) {
    structures.set(type.id, type);
  }
  return createWorld(5, {
    unitTypes: units,
    structureTypes: structures,
    startUnits: options.units ?? [],
    startStructures: options.structures ?? [
      { owner: 1, typeId: 'structure.test.pad', x: -60, z: -60 },
      { owner: 2, typeId: 'structure.test.pad', x: 60, z: 60 },
    ],
    deposits: options.deposits ?? [],
    fog: options.fog ?? false,
    ...(options.sides ? { sides: options.sides } : {}),
    factions: [
      { player: 1, faction: 'human' },
      { player: 2, faction: 'alien' },
    ],
    startResources: [
      { player: 1, ore: options.ore ?? 5000, metal: 1000 },
      { player: 2, ore: 0, metal: 0 },
    ],
  });
}

type Untimed = Command extends infer C ? (C extends Command ? Omit<C, 'tick'> : never) : never;

function run(world: WorldState, commands: Untimed[], ticks: number): WorldState {
  let state = world;
  const stamped = commands.map((c) => ({ ...c, tick: world.tick + 1 }) as Command);
  for (let i = 0; i < ticks; i += 1) {
    state = step(state, i === 0 ? stamped : []);
  }
  return state;
}

function unit(world: WorldState, id: number): UnitState | undefined {
  return world.units.find((item) => item.id === id);
}

function idOf(world: WorldState, typeId: string, owner = 1, nth = 0): number {
  const found = world.units.filter((item) => item.typeId === typeId && item.owner === owner)[nth];
  if (!found) {
    throw new Error(`no ${typeId}`);
  }
  return found.id;
}

describe('[SIM-FIX] aircraft', () => {
  for (const [name, dx, dz] of [
    ['north', 0, -20],
    ['west', -20, 0],
    ['south', 0, 20],
  ] as const) {
    it(`[SIM-FIX] a fighter turns and hits a target to the ${name}`, () => {
      let world = build({
        units: [
          { owner: 1, typeId: 'unit.test.fighter', x: 0, z: 0, heading: 0 },
          { owner: 2, typeId: 'unit.test.target', x: dx, z: dz },
        ],
        structures: [
          { owner: 1, typeId: 'structure.test.air_base', x: -10, z: 10 },
          { owner: 2, typeId: 'structure.test.pad', x: 60, z: 60 },
        ],
      });
      const jet = idOf(world, 'unit.test.fighter');
      const foe = idOf(world, 'unit.test.target', 2);
      world = run(world, [{ kind: 'attack', issuer: 1, unitIds: [jet], targetId: foe }], 1);
      // A parked aircraft given an attack order takes off by itself.
      expect(unit(world, jet)?.air?.mode).toBe('flying');
      // It flies strafing passes: over the target, on past it, and round again.
      let passed = false;
      for (let i = 0; i < 8 * SEC; i += 1) {
        world = step(world, []);
        passed ||= unit(world, jet)?.air?.runOut === true;
      }
      expect(unit(world, foe)!.hp).toBeLessThan(2000);
      expect(passed).toBe(true);
    });
  }

  it('[SIM-FIX] launch keeps the order given on the ground', () => {
    let world = build({
      units: [
        { owner: 1, typeId: 'unit.test.fighter', x: 0, z: 0 },
        { owner: 2, typeId: 'unit.test.target', x: 25, z: 0 },
      ],
      structures: [
        { owner: 1, typeId: 'structure.test.air_base', x: 0, z: 0 },
        { owner: 2, typeId: 'structure.test.pad', x: 60, z: 60 },
      ],
    });
    const jet = idOf(world, 'unit.test.fighter');
    const foe = idOf(world, 'unit.test.target', 2);
    world = run(world, [{ kind: 'attackMove', issuer: 1, unitIds: [jet], x: 25, z: 0 }], 1);
    world = run(world, [{ kind: 'air', issuer: 1, unitIds: [jet], action: 'launch' }], 6 * SEC);
    expect(unit(world, foe)!.hp).toBeLessThan(2000);
  });

  it('[SIM-FIX] a returning aircraft given a move order still lands and rearms instead of crashing', () => {
    let world = build({
      units: [{ owner: 1, typeId: 'unit.test.fighter', x: 0, z: 0 }],
      structures: [
        { owner: 1, typeId: 'structure.test.air_base', x: 0, z: 0 },
        { owner: 2, typeId: 'structure.test.pad', x: 60, z: 60 },
      ],
    });
    const jet = idOf(world, 'unit.test.fighter');
    world = run(world, [{ kind: 'air', issuer: 1, unitIds: [jet], action: 'launch' }], 1);
    world = run(world, [{ kind: 'move', issuer: 1, unitIds: [jet], x: 30, z: 30 }], 3 * SEC);
    world = run(world, [{ kind: 'air', issuer: 1, unitIds: [jet], action: 'recall' }], 1);
    world = run(world, [{ kind: 'move', issuer: 1, unitIds: [jet], x: -30, z: 30 }], 60 * SEC);
    const plane = unit(world, jet);
    expect(plane).toBeDefined();
    expect(['parked', 'rearming']).toContain(plane?.air?.mode);
  });

  it('[SIM-FIX] a mission raider with no airfield on its side never falls out of the sky', () => {
    let world = build({
      units: [{ owner: 2, typeId: 'unit.test.fighter', x: 0, z: 0 }],
      sides: [
        { player: 1, controller: 'human', team: 1, groupId: null, provokable: false, forgiveAfterSec: null },
        { player: 2, controller: 'none', team: 2, groupId: null, provokable: false, forgiveAfterSec: null },
      ],
      structures: [{ owner: 1, typeId: 'structure.test.pad', x: -60, z: -60 }],
    });
    const jet = idOf(world, 'unit.test.fighter', 2);
    world.units.find((item) => item.id === jet)!.air!.mode = 'flying';
    world = run(world, [], 90 * SEC);
    expect(unit(world, jet)?.hp).toBe(90);
  });

  it('[SIM-FIX] mission aircraft fly their strike again after rearming', () => {
    const sides: SideState[] = [
      { player: 1, controller: 'human', team: 1, groupId: null, provokable: false, forgiveAfterSec: null },
      { player: 2, controller: 'none', team: 2, groupId: null, provokable: false, forgiveAfterSec: null },
    ];
    let world = build({
      units: [{ owner: 2, typeId: 'unit.test.fighter', x: 40, z: 40 }],
      sides,
      structures: [
        { owner: 1, typeId: 'structure.test.pad', x: -60, z: -60 },
        { owner: 2, typeId: 'structure.test.air_base', x: 40, z: 40 },
      ],
    });
    const jet = idOf(world, 'unit.test.fighter', 2);
    world = run(world, [{ kind: 'attackMove', issuer: 2, unitIds: [jet], x: -40, z: 40 }], 1);
    expect(unit(world, jet)?.air?.mode).toBe('flying');
    const modes: string[] = [];
    for (let i = 0; i < 80 * SEC; i += 1) {
      world = step(world, []);
      const mode = unit(world, jet)?.air?.mode ?? 'gone';
      if (modes[modes.length - 1] !== mode) {
        modes.push(mode);
      }
    }
    // Out, home to rearm, and out again: it does not park for good.
    expect(modes.slice(0, 4)).toEqual(['flying', 'returning', 'rearming', 'flying']);
  });

  it('[SIM-FIX] a fighter that cannot hurt buildings does not stall beside one on an attack-move', () => {
    let world = build({
      units: [{ owner: 1, typeId: 'unit.test.fighter', x: -30, z: 0 }],
      structures: [
        { owner: 1, typeId: 'structure.test.air_base', x: -30, z: 0 },
        { owner: 2, typeId: 'structure.test.pad', x: 0, z: 0 },
      ],
    });
    const jet = idOf(world, 'unit.test.fighter');
    world = run(world, [{ kind: 'attackMove', issuer: 1, unitIds: [jet], x: 30, z: 0 }], 10 * SEC);
    expect(unit(world, jet)!.x).toBeGreaterThan(25);
  });
});

describe('[SIM-FIX] miners and haulers', () => {
  it(`[SIM-FIX] ${DIG_SLOTS} miners dig one deposit at once`, () => {
    const amount = 5000;
    let world = build({
      units: [0, 1, 2].map((i) => ({ owner: 1, typeId: 'unit.test.miner', x: -20 + i * 4, z: -20 })),
      deposits: [{ kind: 'ore', x: -10, z: -10, amount }],
    });
    world = run(world, [{ kind: 'mine', issuer: 1, unitIds: world.units.map((u) => u.id), depositId: 1 }], 20 * SEC);
    const digging = world.units.filter((u) => u.job?.stage === 'digging');
    expect(digging).toHaveLength(3);
    // Each digs at about 20 ore/s; the crate stack (50) caps what is packed, so check the hoppers moved.
    expect(world.deposits[0]!.amount).toBeLessThan(amount - 50);
  });

  it('[SIM-FIX] a fourth miner moves on to another deposit', () => {
    let world = build({
      units: [0, 1, 2, 3].map((i) => ({ owner: 1, typeId: 'unit.test.miner', x: -20 + i * 4, z: -20 })),
      deposits: [
        { kind: 'ore', x: -10, z: -10, amount: 5000 },
        { kind: 'ore', x: 10, z: -30, amount: 5000 },
      ],
    });
    world = run(world, [{ kind: 'mine', issuer: 1, unitIds: world.units.map((u) => u.id), depositId: 1 }], 20 * SEC);
    const sites = world.units.map((u) => u.job?.targetId);
    expect(sites.filter((id) => id === 1)).toHaveLength(3);
    expect(sites.filter((id) => id === 2)).toHaveLength(1);
    expect(world.units.every((u) => u.job?.stage === 'digging')).toBe(true);
  });

  it('[SIM-FIX] an idle miner starts by itself and moves on when its deposit runs out', () => {
    let world = build({
      units: [{ owner: 1, typeId: 'unit.test.miner', x: -20, z: -20 }],
      deposits: [
        { kind: 'ore', x: -12, z: -12, amount: 30 },
        { kind: 'ore', x: 10, z: -30, amount: 5000 },
      ],
    });
    const miner = idOf(world, 'unit.test.miner');
    const sites: number[] = [];
    for (let i = 0; i < 30 * SEC; i += 1) {
      world = step(world, []);
      const site = unit(world, miner)?.job?.targetId;
      if (site !== undefined && sites[sites.length - 1] !== site) {
        sites.push(site);
      }
    }
    // The nearest deposit first, then on to the next once it is dug out.
    expect(sites).toEqual([1, 2]);
    expect(world.deposits[0]!.amount).toBeLessThan(1);
    expect(unit(world, miner)?.job?.targetId).toBe(2);
    expect(unit(world, miner)?.job?.stage).toBe('digging');
  });

  it('[SIM-FIX] a digging miner obeys a move order, then goes back to work; on hold it stays put', () => {
    let world = build({
      units: [{ owner: 1, typeId: 'unit.test.miner', x: -20, z: -20 }],
      deposits: [{ kind: 'ore', x: -12, z: -12, amount: 5000 }],
    });
    const miner = idOf(world, 'unit.test.miner');
    world = run(world, [{ kind: 'mine', issuer: 1, unitIds: [miner], depositId: 1 }], 8 * SEC);
    expect(unit(world, miner)?.job?.stage).toBe('digging');
    world = run(world, [{ kind: 'move', issuer: 1, unitIds: [miner], x: -40, z: -12 }], 6 * SEC);
    const moved = unit(world, miner)!;
    expect(Math.hypot(moved.x + 40, moved.z + 12)).toBeLessThan(3);
    world = run(world, [], 12 * SEC);
    expect(unit(world, miner)?.job?.stage).toBe('digging');

    world = run(world, [{ kind: 'hold', issuer: 1, unitIds: [miner] }], 20 * SEC);
    expect(unit(world, miner)?.job?.paused).toBe(true);
    expect(unit(world, miner)?.speed).toBe(0);
  });

  it('[SIM-FIX] a miner is not sent to dig metal', () => {
    let world = build({
      units: [{ owner: 1, typeId: 'unit.test.miner', x: -20, z: -20 }],
      deposits: [{ kind: 'metal', x: -12, z: -12, amount: 500 }],
    });
    const miner = idOf(world, 'unit.test.miner');
    world = run(world, [{ kind: 'mine', issuer: 1, unitIds: [miner], depositId: 1 }], 1);
    expect(world.lastCommandOutcome?.reason).toBe('notOre');
  });
});

describe('[SIM-FIX] landing pads', () => {
  function deliveryTicks(pads: number): number {
    const structures: StartStructure[] = [
      { owner: 1, typeId: 'structure.test.pad', x: -60, z: -60 },
      { owner: 2, typeId: 'structure.test.pad', x: 60, z: 60 },
    ];
    if (pads > 1) {
      structures.push({ owner: 1, typeId: 'structure.test.pad', x: -30, z: -60 });
    }
    let world = build({ structures });
    const pad = world.structures[0]!.id;
    const buys: Untimed[] = [0, 1, 2, 3].map(() => ({ kind: 'buy', issuer: 1, itemId: 'unit.test.tank', padId: pad }));
    world = run(world, buys, 1);
    let ticks = 1;
    while (world.units.filter((u) => u.owner === 1).length < 4 && ticks < 120 * SEC) {
      world = step(world, []);
      ticks += 1;
    }
    return ticks;
  }

  it('[SIM-FIX] a second pad is a second production line', () => {
    const one = deliveryTicks(1);
    const two = deliveryTicks(2);
    expect(two).toBeLessThan(one * 0.75);
  });

  it('[SIM-FIX] a pad kit only goes on explored ground near own holdings', () => {
    const world = build({ fog: true, units: [{ owner: 1, typeId: 'unit.test.tank', x: -40, z: -40 }] });
    const pad = world.structureTypes.get('structure.test.pad')!;
    expect(placementValidity(world, 1, pad, 50, 20).reason).toBe('unexplored');
    expect(placementValidity(world, 1, pad, -40, -30).valid).toBe(true);
  });
});

describe('[SIM-FIX] combat', () => {
  it('[SIM-FIX] an attack order ends when its target dies: no hunt across the map', () => {
    let world = build({
      units: [
        { owner: 1, typeId: 'unit.test.tank', x: -20, z: 0 },
        { owner: 2, typeId: 'unit.test.scout', x: -10, z: 0 },
        { owner: 2, typeId: 'unit.test.scout', x: 50, z: 0 },
      ],
    });
    const tank = idOf(world, 'unit.test.tank');
    const near = idOf(world, 'unit.test.scout', 2, 0);
    world.units.find((u) => u.id === near)!.hp = 1;
    world = run(world, [{ kind: 'attack', issuer: 1, unitIds: [tank], targetId: near }], 10 * SEC);
    expect(unit(world, near)).toBeUndefined();
    expect(unit(world, tank)?.order.kind).toBe('idle');
    expect(unit(world, tank)!.x).toBeLessThan(0);
  });

  it('[SIM-FIX] an attack on a target that is already gone is refused', () => {
    const world = build({ units: [{ owner: 1, typeId: 'unit.test.tank', x: -20, z: 0 }] });
    const tank = idOf(world, 'unit.test.tank');
    const next = run(world, [{ kind: 'attack', issuer: 1, unitIds: [tank], targetId: 9999 }], 1);
    expect(next.lastCommandOutcome?.reason).toBe('targetGone');
    expect(unit(next, tank)?.order.kind).toBe('idle');
  });

  it('[SIM-FIX] units do not shoot into the fog, and towers do not see stealthed units', () => {
    // An artillery piece with a 4 m sight: an enemy 20 m off is in range but unseen.
    const blind = build({
      fog: true,
      units: [
        { owner: 1, typeId: 'unit.test.artillery', x: -20, z: 0 },
        { owner: 2, typeId: 'unit.test.target', x: 0, z: 0 },
      ],
    });
    blind.unitTypes.get('unit.test.artillery')!.sightRange = 4;
    const after = run(blind, [], 6 * SEC);
    expect(unit(after, idOf(after, 'unit.test.target', 2))?.hp).toBe(2000);

    let world = build({
      fog: true,
      units: [{ owner: 2, typeId: 'unit.test.target', x: 0, z: 10 }],
      structures: [
        { owner: 1, typeId: 'structure.test.tower', x: 0, z: 0 },
        { owner: 1, typeId: 'structure.test.pad', x: -60, z: -60 },
        { owner: 2, typeId: 'structure.test.pad', x: 60, z: 60 },
      ],
    });
    world.units[0]!.upgrades.push('stealth');
    world = run(world, [], 6 * SEC);
    expect(world.units[0]?.hp).toBe(2000);
  });

  it('[SIM-FIX] artillery fires over a ridge it cannot see through (with a spotter)', () => {
    let world = build({
      units: [
        { owner: 1, typeId: 'unit.test.artillery', x: -15, z: 0 },
        { owner: 2, typeId: 'unit.test.target', x: 15, z: 0 },
      ],
    });
    const map = { ...world.map, heights: new Float32Array(world.map.heights) };
    const stride = map.cols + 1;
    const ridge = Math.round((0 + map.size / 2) / map.cellSize);
    for (let iz = 0; iz <= map.rows; iz += 1) {
      map.heights[iz * stride + ridge] = 12;
    }
    world = { ...world, map };
    world = run(world, [], 10 * SEC);
    expect(unit(world, idOf(world, 'unit.test.target', 2))!.hp).toBeLessThan(2000);
  });

  it('[SIM-FIX] an idle tank shelled from beyond its range goes after the shooter', () => {
    let world = build({
      units: [
        { owner: 1, typeId: 'unit.test.tank', x: -15, z: 0 },
        { owner: 2, typeId: 'unit.test.artillery', x: 15, z: 0 },
      ],
    });
    const tank = idOf(world, 'unit.test.tank');
    const gun = idOf(world, 'unit.test.artillery', 2);
    let ticks = 0;
    while (unit(world, tank)?.lastAttackerId === undefined && ticks < 10 * SEC) {
      world = step(world, []);
      ticks += 1;
    }
    expect(unit(world, tank)?.lastAttackerId).toBe(gun);
    expect(world.alerts.some((a) => a.kind === 'underAttack' && a.owner === 1)).toBe(true);
    world = run(world, [], 3);
    expect(unit(world, tank)?.order.kind).toBe('attackMove');
    world = run(world, [], 15 * SEC);
    expect(unit(world, gun)?.hp ?? 0).toBeLessThan(220);
  });

  it('[SIM-FIX] kills earn veterancy, which survives save and load', () => {
    expect([0, 1, 2, 5, 9, 20].map(rankForKills)).toEqual([0, 0, 1, 2, 3, 3]);
    let world = build({
      units: [
        { owner: 1, typeId: 'unit.test.tank', x: -10, z: 0 },
        { owner: 2, typeId: 'unit.test.scout', x: 0, z: 0 },
        { owner: 2, typeId: 'unit.test.scout', x: -2, z: 3 },
      ],
    });
    for (const foe of world.units.filter((u) => u.owner === 2)) {
      foe.hp = 5;
    }
    world = run(world, [], 10 * SEC);
    const tank = world.units.find((u) => u.owner === 1)!;
    expect(tank.kills).toBe(2);
    expect(tank.rank).toBe(1);
    const decoded = decodeSave(encodeSave(world, { gameVersion: 'test', savedAtIso: '2026-12-08T00:00:00.000Z' }));
    expect(decoded.ok).toBe(true);
    if (decoded.ok) {
      expect(hashWorld(decoded.world)).toBe(hashWorld(world));
      expect(decoded.world.units.find((u) => u.owner === 1)?.rank).toBe(1);
    }
  });
});

describe('[SIM-FIX] saves and missions', () => {
  it('[SIM-FIX] loading a current save does not add Hover Drive', () => {
    const sides = loadResearchSides(
      [{ player: 1, done: ['research.human.sensors', 'research.human.aviation'], active: null, queue: [] }],
      [],
    );
    expect(sides[0]?.done).toEqual(['research.human.sensors', 'research.human.aviation']);
  });

  it('[SIM-FIX] ambush zones are not drawn as goal rings', () => {
    const triggers: Trigger[] = [
      { id: 'goal', when: { t: 'areaEntered', side: 1, x: 70, z: -70, radius: 8 }, do: [{ t: 'setObjective', id: 'relay', status: 'done' }] },
      {
        id: 'ambush',
        when: { t: 'areaEntered', side: 1, x: -30, z: 30, radius: 18 },
        do: [{ t: 'spawn', side: 2, unitType: 'unit.test.tank', count: 2, x: -30, z: 40 }],
      },
      { id: 'hidden', when: { t: 'areaEntered', side: 1, x: 5, z: 5, radius: 4 }, do: [{ t: 'setObjective', id: 'later', status: 'done' }] },
    ];
    const mission: MissionState = {
      def: { id: 'mission.test', triggers, timeLimitTicks: null },
      humanSide: 1,
      fired: [],
      objectives: [{ id: 'relay', text: 'Reach the relay', kind: 'primary', status: 'active' }],
      messages: [],
      nextMessage: 0,
      tags: {},
      reveals: [],
      failReason: null,
    };
    expect(missionMarkers(mission)).toEqual([{ x: 70, z: -70, radius: 8 }]);
  });
});
