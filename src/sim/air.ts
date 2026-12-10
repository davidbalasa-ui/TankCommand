import { setOutcome } from './drops';
import { SIM_TICK_HZ } from './constants';
import type { Command } from './commands';
import type { PlayerId, StructureState, UnitState, WeaponStats, WeaponTarget, WorldState } from './types';

const DT = 1 / SIM_TICK_HZ;
const LAND_DISTANCE = 1.5;
const FUEL_MARGIN = 1.25;
const DEFAULT_TARGETS: readonly WeaponTarget[] = ['ground', 'structure'];
/**
 * homeId of an aircraft whose base was destroyed with no other to go to. Unlike null (a mission
 * raider flown in with no base at all, which flies on for ever) it still burns fuel and falls out
 * of the sky when the tank runs dry: a mission's Condors used to fly on for ever once their
 * Airfield burned, bombing a player who had no anti-air left.
 */
const LOST_BASE = -1;

function homelessId(previous: number | null): number | null {
  return previous === null ? null : LOST_BASE;
}

export function isAirborne(unit: UnitState): boolean {
  return unit.air !== null && (unit.air.mode === 'flying' || unit.air.mode === 'returning');
}

/** What a weapon may hit: 'air' for airborne units, 'ground' for ground and parked ones. */
export function weaponCanHit(
  weapon: WeaponStats,
  target: 'airborne' | 'ground' | 'structure',
): boolean {
  const targets = weapon.targets ?? DEFAULT_TARGETS;
  const need = target === 'airborne' ? 'air' : target;
  return targets.includes(need);
}

export function unitTargetKind(unit: UnitState): 'airborne' | 'ground' {
  return isAirborne(unit) ? 'airborne' : 'ground';
}

function baseCapacity(world: WorldState, base: StructureState): number {
  return world.structureTypes.get(base.typeId)?.airCapacity ?? 0;
}

function housed(world: WorldState, base: StructureState): number {
  let count = 0;
  for (const unit of world.units) {
    if (unit.hp > 0 && unit.air?.homeId === base.id) {
      count += 1;
    }
  }
  return count;
}

export function airBases(world: WorldState, player: PlayerId): StructureState[] {
  return world.structures.filter(
    (s) => s.hp > 0 && s.owner === player && !s.work && baseCapacity(world, s) > 0,
  );
}

/** Room for one more aircraft, counting `queued` aircraft already bought and on their way. */
export function hasFreeAirSlot(world: WorldState, player: PlayerId, queued = 0): boolean {
  let room = 0;
  for (const base of airBases(world, player)) {
    room += Math.max(0, baseCapacity(world, base) - housed(world, base));
  }
  return room > queued;
}

/** Sides run by mission script (or nobody): their aircraft get no AI to relaunch them. */
function scriptedSide(world: WorldState, player: PlayerId): boolean {
  const controller = world.sides.find((side) => side.player === player)?.controller;
  return controller === 'scripted' || controller === 'none';
}

/**
 * Mission aircraft with no airfield on their side at all (raiders flown in by the script): they
 * never run out of fuel or ammunition, so they fight until shot down instead of falling out of the
 * sky on a timer.
 */
export function freeFlight(world: WorldState, unit: UnitState): boolean {
  if (!unit.air || unit.air.homeId !== null || !scriptedSide(world, unit.owner)) {
    return false;
  }
  return airBases(world, unit.owner).length === 0;
}

function homeBase(world: WorldState, unit: UnitState): StructureState | undefined {
  const id = unit.air?.homeId;
  return world.structures.find((s) => s.id === id && s.hp > 0);
}

/**
 * After a player (or AI, or mission) order: an aircraft flying home takes it and flies on (the
 * fuel check sends it home again when it must), and a parked one given somewhere to go takes off.
 * A strike waiting to be flown again is dropped: the new order replaces it.
 */
export function afterPlayerOrder(world: WorldState, units: readonly UnitState[]): void {
  for (const unit of units) {
    const air = unit.air;
    if (!air) {
      continue;
    }
    air.sortie = null;
    if (air.mode === 'returning') {
      air.mode = 'flying';
    } else if (air.mode === 'parked' && unit.order.kind !== 'idle' && homeBase(world, unit)) {
      air.mode = 'flying';
      air.runOut = false;
    }
  }
}

function nearestBase(world: WorldState, unit: UnitState, needFree: boolean): StructureState | null {
  let best: StructureState | null = null;
  let bestD = Number.POSITIVE_INFINITY;
  for (const base of airBases(world, unit.owner)) {
    if (needFree && housed(world, base) >= baseCapacity(world, base)) {
      continue;
    }
    const d = Math.hypot(base.x - unit.x, base.z - unit.z);
    if (d < bestD) {
      best = base;
      bestD = d;
    }
  }
  return best;
}

/** Call right after an aircraft is delivered: it parks at the nearest base with room. */
export function assignHome(world: WorldState, unit: UnitState): void {
  if (!unit.air) {
    return;
  }
  // A full base still takes in a mission's aircraft rather than leaving them homeless (free
  // flight, which never ends): bought aircraft never get here without a free slot.
  const base = nearestBase(world, unit, true) ?? nearestBase(world, unit, false);
  if (base) {
    unit.air.homeId = base.id;
    unit.x = base.x;
    unit.z = base.z;
  }
  unit.air.mode = 'parked';
}

/**
 * Call when an aircraft has just come down on a landing pad: it takes off at once and flies to
 * the nearest base with room, where it lands and parks.
 */
export function flyNewAircraftHome(world: WorldState, unit: UnitState): void {
  if (!unit.air) {
    return;
  }
  const base = nearestBase(world, unit, true);
  unit.air.homeId = base ? base.id : null;
  if (!base) {
    unit.air.mode = 'parked';
    return;
  }
  sendHome(world, unit);
}

export function applyAirCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'air' }>,
): void {
  let ok = false;
  for (const id of command.unitIds) {
    const unit = world.units.find((u) => u.id === id && u.owner === command.issuer && u.hp > 0);
    if (!unit?.air) {
      continue;
    }
    if (command.action === 'launch' && unit.air.mode === 'parked') {
      if (homeBase(world, unit)) {
        // An order given while it stood on the ground is kept: it flies it now.
        unit.air.mode = 'flying';
        unit.air.runOut = false;
        ok = true;
      }
    } else if (command.action === 'recall' && isAirborne(unit)) {
      unit.air.sortie = null;
      sendHome(world, unit);
      ok = true;
    }
  }
  setOutcome(world, command.tick, 'air', ok, ok ? 'ok' : 'nothingToDo');
}

/**
 * Remember the strike an aircraft is breaking off (out of ammo or fuel), to fly it again once
 * rearmed. Mission aircraft keep their last strike even when it was finished: they fly it again
 * and again, as the AI's aircraft do.
 */
function rememberSortie(world: WorldState, unit: UnitState): void {
  const air = unit.air;
  if (!air) {
    return;
  }
  const order = unit.order;
  if (order.kind === 'attack') {
    const id = order.targetId;
    const target =
      world.units.find((u) => u.id === id && u.hp > 0) ?? world.structures.find((s) => s.id === id && s.hp > 0);
    air.sortie = target ? { x: target.x, z: target.z, targetId: id } : null;
  } else if (order.kind === 'attackMove') {
    air.sortie = { x: order.x, z: order.z };
  } else if (!scriptedSide(world, unit.owner)) {
    air.sortie = null;
  }
}

/** Rearmed with a strike to fly again: take off and fly it. */
function relaunch(world: WorldState, unit: UnitState): void {
  const air = unit.air;
  const sortie = air?.sortie;
  if (!air || !sortie) {
    return;
  }
  const id = sortie.targetId;
  const target =
    id === undefined
      ? undefined
      : world.units.find((u) => u.id === id && u.hp > 0) ?? world.structures.find((s) => s.id === id && s.hp > 0);
  unit.order =
    target && id !== undefined
      ? { kind: 'attack', targetId: id }
      : { kind: 'attackMove', x: target?.x ?? sortie.x, z: target?.z ?? sortie.z, queue: false };
  unit.path = [];
  unit.legs = [];
  air.mode = 'flying';
  air.runOut = false;
  if (!scriptedSide(world, unit.owner)) {
    air.sortie = null;
  }
}

function sendHome(world: WorldState, unit: UnitState): void {
  const air = unit.air;
  if (!air) {
    return;
  }
  let home = world.structures.find((s) => s.id === air.homeId && s.hp > 0) ?? null;
  if (!home) {
    home = nearestBase(world, unit, false);
    air.homeId = home ? home.id : homelessId(air.homeId);
  }
  if (!home) {
    return;
  }
  air.mode = 'returning';
  unit.order = { kind: 'move', x: home.x, z: home.z, queue: false };
  unit.path = [];
}

export function updateAir(world: WorldState): void {
  for (const unit of world.units) {
    const air = unit.air;
    const type = world.unitTypes.get(unit.typeId);
    if (!air || !type?.air || unit.hp <= 0) {
      continue;
    }
    if (air.mode === 'parked' || air.mode === 'rearming') {
      const homeAlive = world.structures.some((s) => s.id === air.homeId && s.hp > 0);
      if (!homeAlive) {
        const base = nearestBase(world, unit, true);
        air.homeId = base ? base.id : homelessId(air.homeId);
        if (base) {
          unit.x = base.x;
          unit.z = base.z;
        }
      }
    }
    if (air.mode === 'parked') {
      continue;
    }
    if (air.mode === 'rearming') {
      air.rearmLeft = Math.max(0, air.rearmLeft - DT);
      if (air.rearmLeft <= 0) {
        air.ammo = type.air.ammo;
        air.fuelLeft = type.air.fuelSec;
        air.mode = 'parked';
        relaunch(world, unit);
      }
      continue;
    }
    if (freeFlight(world, unit)) {
      continue;
    }
    air.fuelLeft -= DT;
    if (air.fuelLeft <= 0) {
      unit.hp = 0; // out of fuel away from base: crashes
      continue;
    }
    if (air.mode === 'flying') {
      if (!air.sortie && (unit.order.kind === 'attack' || unit.order.kind === 'attackMove') && scriptedSide(world, unit.owner)) {
        // Mission aircraft remember their strike from the start, to fly it again and again.
        rememberSortie(world, unit);
      }
      let home = homeBase(world, unit);
      if (!home) {
        // Its base is gone: adopt the nearest other one now, not when the tank is nearly dry.
        home = nearestBase(world, unit, false) ?? undefined;
        air.homeId = home ? home.id : homelessId(air.homeId);
      }
      const distance = home ? Math.hypot(home.x - unit.x, home.z - unit.z) : 0;
      const needFuel = distance / Math.max(0.1, type.topSpeed) * FUEL_MARGIN + 1;
      const dry = type.weapon !== null && air.ammo <= 0;
      if (dry || air.fuelLeft <= needFuel) {
        rememberSortie(world, unit);
        sendHome(world, unit);
      }
      continue;
    }
    // returning: land when over the base
    const home = world.structures.find((s) => s.id === air.homeId && s.hp > 0);
    if (!home) {
      sendHome(world, unit);
      continue;
    }
    if (Math.hypot(home.x - unit.x, home.z - unit.z) <= LAND_DISTANCE) {
      unit.x = home.x;
      unit.z = home.z;
      unit.speed = 0;
      unit.order = { kind: 'idle' };
      unit.path = [];
      air.mode = 'rearming';
      air.rearmLeft = type.air.rearmSec;
    }
  }
}
