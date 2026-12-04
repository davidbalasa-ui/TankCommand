import { describe, expect, it } from 'vitest';
import { createSkirmishWorld } from '../../src/data/simData';
import { step } from '../../src/sim/world';
import { spillCargo } from '../../src/sim/workers';
import { canStand } from '../../src/sim/motion';
import { LOOSE_CANISTER_MAX, ORE_CRATE_SIZE } from '../../src/sim/tuning';
import type { UnitState, WorldState } from '../../src/sim/types';
import { data } from './aiHelpers';

function world2(): WorldState {
  return createSkirmishWorld(
    data,
    7,
    [
      { player: 1, faction: 'human', controller: 'human' },
      { player: 2, faction: 'alien', controller: 'human' },
    ],
    { mapId: 'map.wp02_skirmish', fog: false },
  );
}

function tugOf(world: WorldState, owner: number): UnitState {
  const tug = world.units.find(
    (unit) => unit.owner === owner && world.unitTypes.get(unit.typeId)?.workerKind === 'tug',
  );
  if (!tug) throw new Error('no hauler');
  return tug;
}

function openSpot(world: WorldState): { x: number; z: number } {
  for (let r = 0; r < 40; r += 2) {
    for (let a = 0; a < 12; a += 1) {
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r;
      if (canStand(world, x, z) && canStand(world, x + 12, z)) return { x, z };
    }
  }
  throw new Error('no open spot');
}

function loaded(tug: UnitState, load: number): void {
  tug.job = { kind: 'tug', targetId: -1, stage: 'toPad', load, progress: 0, reportedEmpty: false, cargo: 'ore', source: 'deposit' };
}

describe('ore canisters', () => {
  it('[ECO-20] a destroyed hauler spills its ore as canisters an enemy hauler can steal', () => {
    let world = world2();
    const victim = tugOf(world, 1);
    const thief = tugOf(world, 2);
    loaded(victim, 25);
    // Out in the middle of the map, away from both bases' guns.
    const spot = openSpot(world);
    victim.x = spot.x;
    victim.z = spot.z;
    victim.hp = 0;
    // Park the thief nearby with nothing to do.
    thief.x = victim.x + 12;
    thief.z = victim.z;
    thief.job = null;
    thief.order = { kind: 'idle' } as UnitState['order'];
    thief.path = [];
    world = step(world, []);
    expect(world.canisters).toHaveLength(3);
    expect(world.canisters.reduce((sum, item) => sum + item.amount, 0)).toBeCloseTo(25);
    expect(Math.max(...world.canisters.map((item) => item.amount))).toBeLessThanOrEqual(ORE_CRATE_SIZE);
    const before = world.resources.find((item) => item.player === 2)!.ore;
    let picked = false;
    for (let tick = 0; tick < 20 * 120 && !picked; tick += 1) {
      world = step(world, []);
      picked = world.resources.find((item) => item.player === 2)!.ore > before;
    }
    expect(picked).toBe(true);
  });

  it('[ECO-21] loose canisters are capped and crumble away', () => {
    let world = world2();
    const victim = tugOf(world, 1);
    for (let i = 0; i < 4; i += 1) {
      loaded(victim, 80);
      spillCargo(world, victim);
    }
    expect(world.canisters.length).toBe(LOOSE_CANISTER_MAX);
    world.canisters[0]!.ttl = 0.01;
    world = step(world, []);
    expect(world.canisters.length).toBeLessThan(LOOSE_CANISTER_MAX);
  });

  it('[ECO-22] a hauler raids a hostile canister pile at a nearby deposit', () => {
    let world = world2();
    const deposit = world.deposits.find((item) => item.kind === 'ore')!;
    deposit.crates = [{ owner: 1, ore: 30 }];
    const thief = tugOf(world, 2);
    thief.x = deposit.x + 15;
    thief.z = deposit.z;
    thief.job = null;
    thief.order = { kind: 'idle' } as UnitState['order'];
    thief.path = [];
    for (const unit of world.units) {
      if (unit.owner === 1 && world.unitTypes.get(unit.typeId)?.workerKind) unit.hp = 0;
    }
    for (let tick = 0; tick < 20 * 20; tick += 1) {
      world = step(world, []);
    }
    const left = world.deposits.find((item) => item.id === deposit.id)!.crates?.find((p) => p.owner === 1)?.ore ?? 0;
    expect(left).toBeLessThan(30);
  });
});
