import type { Command } from '../sim/commands';
import { isHostile } from '../sim/diplomacy';
import { crateOre, isFightingUnitType } from '../sim/economy';
import { hasFreeAirSlot, isAirborne, unitTargetKind, weaponCanHit } from '../sim/air';
import { Rng } from '../sim/rng';
import { isItemUnlocked, researchDone } from '../sim/research';
import { placementValidity } from '../sim/spawn';
import { padLayout } from '../sim/pad';
import { clampToMap, isBlockedAt } from '../sim/map';
import { findPath } from '../sim/pathfinding';
import { UNIT_RADIUS } from '../sim/tuning';
import { perceivedUnits } from '../sim/vision';
import { isPackedOnTheWay } from '../sim/unpack';
import type {
  AiDifficulty,
  AiPersonality,
  AiState,
  PlayerId,
  SimStructureType,
  SimUnitType,
  StructureState,
  UnitState,
  WorldState,
} from '../sim/types';
import { aiDataFor, AI_RESEARCH_ORDER, AI_VARIETY, HOME_PAST_RALLY, UNIT_ORDER_PERIOD, DEFEND_RADIUS, KIT_RING_RADIUS, RETREAT_HP_FRACTION, TACTICAL_EVERY_TICKS } from './aiData';

type Untimed = Command extends infer C ? (C extends Command ? Omit<C, 'tick' | 'issuer'> : never) : never;

export interface AiOptions {
  /** Narrower bounds for the per-attack threshold scale (a mission's aiAttackScale). */
  attackScaleRange?: [number, number];
  personality?: AiPersonality;
}

export function createAiState(player: PlayerId, difficulty: AiDifficulty, seed: number, options: AiOptions = {}): AiState {
  // Integer mixing (not float multiplication, which loses the low bits of a large seed).
  const rng = new Rng((Math.imul(seed >>> 0, 0x9e3779b1) ^ Math.imul(player, 0x85ebca6b)) >>> 0);
  const traitSeed = rng.nextU32();
  const range = options.attackScaleRange;
  const attackScale = drawAttackScale(rng.next(), range);
  return {
    player,
    difficulty,
    ...(options.personality && options.personality !== 'balanced' ? { personality: options.personality } : {}),
    rngState: rng.getState(),
    scoutId: null,
    groupIds: [],
    groupStartValue: 0,
    waypoint: 0,
    lastPads: [],
    spent: 0,
    traitSeed,
    attackScale,
    ...(range ? { attackScaleRange: [range[0], range[1]] as [number, number] } : {}),
  };
}

function drawAttackScale(roll: number, range: readonly [number, number] | undefined): number {
  return between(roll, range?.[0] ?? AI_VARIETY.attackScaleMin, range?.[1] ?? AI_VARIETY.attackScaleMax);
}

function between(roll: number, min: number, max: number): number {
  return min + roll * (max - min);
}

// A fixed roll in [0, 1) for one named trait of this side's play style: the same all match long.
function traitRoll(state: AiState, key: string): number | null {
  if (state.traitSeed === undefined) {
    return null;
  }
  let hash = 0x811c9dc5;
  for (let i = 0; i < key.length; i += 1) {
    hash ^= key.charCodeAt(i) & 0xff;
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return new Rng((state.traitSeed ^ hash) >>> 0).next();
}

// How much this side favours a fighting unit type (1 = plain, even mix).
function mixWeight(state: AiState, typeId: string): number {
  const roll = traitRoll(state, `mix:${typeId}`);
  return roll === null ? 1 : between(roll, AI_VARIETY.mixWeightMin, AI_VARIETY.mixWeightMax);
}

function faction(world: WorldState, player: PlayerId): string | null {
  return world.factions.find((entry) => entry.player === player)?.faction ?? null;
}

function valueOf(type: SimUnitType | undefined): number {
  return type ? type.oreCost + type.metalCost : 0;
}

class Planner {
  readonly commands: Untimed[] = [];
  private ore: number;
  private metal: number;
  metalReserve = 0;
  private readonly rng: Rng;

  constructor(
    readonly world: WorldState,
    readonly state: AiState,
  ) {
    const stats = world.resources.find((item) => item.player === state.player);
    this.ore = stats?.ore ?? 0;
    this.metal = stats?.metal ?? 0;
    this.rng = new Rng(state.rngState);
  }

  get player(): PlayerId {
    return this.state.player;
  }

  endRng(): number {
    return this.rng.getState();
  }

  /** A roll in [0, 1) from this side's own random stream (deterministic for the world seed). */
  roll(): number {
    return this.rng.next();
  }

  /** Whether this side has a seeded play style (sides from older saves play the plain one). */
  get varied(): boolean {
    return this.state.traitSeed !== undefined;
  }

  /** Picks one of the items at random, or the first without a play style (none for an empty list). */
  pick<T>(items: readonly T[]): T | undefined {
    if (items.length <= 1 || !this.varied) {
      return items[0];
    }
    return items[Math.min(items.length - 1, Math.floor(this.roll() * items.length))];
  }

  ownUnits(): UnitState[] {
    return this.world.units.filter((unit) => unit.owner === this.player && unit.hp > 0);
  }

  ownStructures(): StructureState[] {
    return this.world.structures.filter((item) => item.owner === this.player && item.hp > 0);
  }

  structureKind(item: StructureState): string | undefined {
    return this.world.structureTypes.get(item.typeId)?.kind;
  }

  unitType(unit: UnitState): SimUnitType | undefined {
    return this.world.unitTypes.get(unit.typeId);
  }

  myTypes(): SimUnitType[] {
    const f = faction(this.world, this.player);
    return [...this.world.unitTypes.values()].filter((type) => type.faction === f && type.deploysTo === null);
  }

  myStructureTypes(): SimStructureType[] {
    const f = faction(this.world, this.player);
    return [...this.world.structureTypes.values()].filter((type) => type.faction === f && type.buyable);
  }

  canAfford(ore: number, metal: number, reserve: number, useMetalReserve = true): boolean {
    return this.ore - reserve >= ore && this.metal - (useMetalReserve ? this.metalReserve : 0) >= metal;
  }

  /** Orders for the item still coming down, plus packed vehicles of it driving out to unpack. */
  queued(itemId: string): number {
    const ordered = this.world.dropQueue.filter((o) => o.owner === this.player && o.itemId === itemId).length;
    const onTheWay = this.world.units.filter(
      (u) => u.owner === this.player && u.hp > 0 && isPackedOnTheWay(u) && this.world.unitTypes.get(u.typeId)?.deploysTo === itemId,
    ).length;
    return ordered + onTheWay;
  }

  buy(itemId: string, ore: number, metal: number, reserve: number, useMetalReserve = true): boolean {
    const pad = this.ownStructures().find((s) => this.structureKind(s) === 'pad');
    if (!pad || !isItemUnlocked(this.world, this.player, itemId) || !this.canAfford(ore, metal, reserve, useMetalReserve)) {
      return false;
    }
    if (this.world.dropQueue.filter((o) => o.owner === this.player).length >= 3) {
      return false;
    }
    this.ore -= ore;
    this.metal -= metal;
    this.state.spent += ore + metal;
    this.commands.push({ kind: 'buy', itemId, padId: pad.id });
    return true;
  }

  buyUnit(type: SimUnitType, reserve: number): boolean {
    return this.buy(type.id, type.oreCost, type.metalCost, reserve);
  }

  buyStructure(type: SimStructureType, reserve: number, useMetalReserve = true): boolean {
    return this.buy(type.id, type.cost.ore, type.cost.metal, reserve, useMetalReserve);
  }
}

// Where units sent home wait: out past the pad's rally point, toward the map centre, so they stand
// guard in front of the base and leave the pad and its first arrival spots free for deliveries.
function homeSpot(world: WorldState, pad: StructureState): { x: number; z: number } {
  const layout = padLayout(world, pad);
  return clampToMap(
    world.map,
    layout.rallyX + Math.round(Math.cos(layout.facing)) * HOME_PAST_RALLY,
    layout.rallyZ + Math.round(Math.sin(layout.facing)) * HOME_PAST_RALLY,
    UNIT_RADIUS,
  );
}

function isMiner(type: SimUnitType | undefined): boolean {
  return type?.workerKind === 'oreMiner';
}

function isTug(type: SimUnitType | undefined): boolean {
  return type?.workerKind === 'tug';
}

function isFighter(type: SimUnitType | undefined, desperate = false): boolean {
  return isFightingUnitType(type) && (type?.role === 'tank' || type?.role === 'artillery' || (desperate && type?.role === 'scout'));
}

// Metal deposits the AI believes are taken by someone else's station: only stations it can see now
// or remembers as ghosts count (perception API), never hidden ones.
function foreignStationDeposits(planner: Planner): Set<number> {
  const { world } = planner;
  const view = perceivedUnits(world, planner.player);
  const spots = [
    ...view.structures.filter((st) => st.owner !== planner.player && st.hp > 0),
    ...view.ghosts.filter((g) => g.owner !== planner.player),
  ].filter((st) => world.structureTypes.get(st.typeId)?.kind === 'metalStation');
  const taken = new Set<number>();
  for (const deposit of world.deposits) {
    if (deposit.kind === 'metal' && spots.some((st) => Math.hypot(st.x - deposit.x, st.z - deposit.z) < 3)) {
      taken.add(deposit.id);
    }
  }
  return taken;
}

// A deposit we could still build a station on, as far as we know.
function freeMetalDeposit(planner: Planner, depositId: number, taken: ReadonlySet<number>): boolean {
  const deposit = planner.world.deposits.find((d) => d.id === depositId);
  return (
    deposit !== undefined &&
    deposit.kind === 'metal' &&
    deposit.amount > 1 &&
    !taken.has(deposit.id) &&
    !planner.ownStructures().some((st) => st.depositId === deposit.id && planner.structureKind(st) === 'metalStation')
  );
}

function placeKits(planner: Planner): void {
  const { world } = planner;
  const pad = planner.ownStructures().find((s) => planner.structureKind(s) === 'pad');
  for (const kit of world.pendingKits.filter((item) => item.owner === planner.player)) {
    const type = world.structureTypes.get(kit.structureTypeId);
    if (!type || !pad) {
      continue;
    }
    if (type.buildOnMetalDeposit) {
      const taken = foreignStationDeposits(planner);
      const deposit = world.deposits
        .filter((d) => freeMetalDeposit(planner, d.id, taken))
        .sort(
          (a, b) =>
            Math.hypot(a.x - pad.x, a.z - pad.z) - Math.hypot(b.x - pad.x, b.z - pad.z) || a.id - b.id,
        )[0];
      if (deposit) {
        const offsets: Array<[number, number]> = [[0, 0], [3, 0], [-3, 0], [0, 3], [0, -3], [3, 3], [-3, -3], [3, -3], [-3, 3]];
        const spot = offsets
          .map(([dx, dz]) => ({ x: deposit.x + dx, z: deposit.z + dz }))
          .find((point) => {
            const check = placementValidity(world, planner.player, type, point.x, point.z);
            return check.valid && check.depositId === deposit.id;
          });
        if (spot) {
          planner.commands.push({ kind: 'placeKit', kitId: kit.id, x: spot.x, z: spot.z });
        } else {
          // Something is standing on the deposit: send our own idle units home.
          const blockers = planner
            .ownUnits()
            .filter((u) => u.order.kind === 'idle' && Math.hypot(u.x - deposit.x, u.z - deposit.z) < 8)
            .map((u) => u.id);
          if (blockers.length > 0) {
            planner.commands.push({ kind: 'move', unitIds: blockers, ...homeSpot(world, pad) });
          }
        }
      }
      continue;
    }
    // Rings of growing radius around the pad; bigger structures and crowded bases need the outer rings.
    search: for (let ring = 0; ring < 6; ring += 1) {
      const radius = KIT_RING_RADIUS + ring * 5;
      for (let step = 0; step < 24; step += 1) {
        const angle = (step / 24) * Math.PI * 2 + planner.state.waypoint * 0.7;
        const x = pad.x + Math.cos(angle) * radius;
        const z = pad.z + Math.sin(angle) * radius;
        if (placementValidity(world, planner.player, type, x, z).valid) {
          planner.commands.push({ kind: 'placeKit', kitId: kit.id, x, z });
          break search;
        }
      }
    }
  }
}

function assignWorkers(planner: Planner): void {
  const { world } = planner;
  const miners = planner.ownUnits().filter((u) => isMiner(planner.unitType(u)));
  const busy = new Map<number, number>();
  // A miner whose deposit ran dry sits in 'waiting' with nothing left to dig: send it elsewhere.
  const dry = (unit: UnitState): boolean =>
    unit.job !== null &&
    unit.job.stage === 'waiting' &&
    unit.job.load <= 0 &&
    !world.deposits.some((d) => d.id === unit.job?.targetId && d.amount > 0);
  for (const unit of miners) {
    if (unit.job && !dry(unit)) {
      busy.set(unit.job.targetId, (busy.get(unit.job.targetId) ?? 0) + 1);
    }
  }
  for (const unit of miners) {
    if ((unit.job && !dry(unit)) || unit.order.kind !== 'idle') {
      continue;
    }
    const deposit = world.deposits
      .filter((d) => d.kind === 'ore' && d.amount > 0)
      .sort(
        (a, b) =>
          (busy.get(a.id) ?? 0) - (busy.get(b.id) ?? 0) ||
          Math.hypot(a.x - unit.x, a.z - unit.z) - Math.hypot(b.x - unit.x, b.z - unit.z) ||
          a.id - b.id,
      )[0];
    if (deposit) {
      busy.set(deposit.id, (busy.get(deposit.id) ?? 0) + 1);
      planner.commands.push({ kind: 'mine', unitIds: [unit.id], depositId: deposit.id });
    }
  }
  const stations = planner.ownStructures().filter((s) => planner.structureKind(s) === 'metalStation');
  const tugs = planner.ownUnits().filter((u) => isTug(planner.unitType(u)) && !u.job && u.order.kind === 'idle');
  tugs.forEach((tug, index) => {
    const station = stations[index % Math.max(1, stations.length)];
    if (station) {
      planner.commands.push({ kind: 'assign', unitIds: [tug.id], stationId: station.id });
    }
  });
}

function knownEnemyStructures(world: WorldState, player: PlayerId): Array<{ x: number; z: number; kind: string; id: number }> {
  const view = perceivedUnits(world, player);
  const result: Array<{ x: number; z: number; kind: string; id: number }> = [];
  for (const item of view.structures) {
    if (isHostile(world, player, item.owner)) {
      result.push({ x: item.x, z: item.z, kind: world.structureTypes.get(item.typeId)?.kind ?? 'pad', id: item.id });
    }
  }
  for (const ghost of view.ghosts) {
    if (isHostile(world, player, ghost.owner)) {
      result.push({ x: ghost.x, z: ghost.z, kind: world.structureTypes.get(ghost.typeId)?.kind ?? 'pad', id: ghost.id });
    }
  }
  return result;
}

function waypoints(world: WorldState, home: { x: number; z: number }): Array<{ x: number; z: number }> {
  const e = world.map.size * 0.38;
  const all = [
    { x: e, z: e },
    { x: -e, z: e },
    { x: e, z: -e },
    { x: -e, z: -e },
    { x: 0, z: 0 },
  ];
  return all.sort(
    (a, b) => Math.hypot(b.x - home.x, b.z - home.z) - Math.hypot(a.x - home.x, a.z - home.z),
  );
}

// The scout's route: the same corners and centre, but this side visits the farthest three in its
// own order and each point is shifted a little (where the shifted spot is open ground).
function scoutPoints(world: WorldState, state: AiState, home: { x: number; z: number }): Array<{ x: number; z: number }> {
  const points = waypoints(world, home);
  if (state.traitSeed === undefined) {
    return points;
  }
  const order = traitRoll(state, 'scout:order') ?? 0;
  const head = points.slice(0, 3);
  // One of the six orders of the first three points.
  const perm = Math.floor(order * 6);
  const first = head.splice(perm % 3, 1);
  const second = head.splice(Math.floor(perm / 3) % head.length, 1);
  const ordered = [...first, ...second, ...head, ...points.slice(3)];
  const reach = world.map.size * AI_VARIETY.scoutJitter;
  return ordered.map((point, index) => {
    const dx = ((traitRoll(state, `scout:x${index}`) ?? 0.5) * 2 - 1) * reach;
    const dz = ((traitRoll(state, `scout:z${index}`) ?? 0.5) * 2 - 1) * reach;
    const moved = clampToMap(world.map, point.x + dx, point.z + dz, UNIT_RADIUS * 4);
    return isBlockedAt(world.map, moved.x, moved.z) ? point : moved;
  });
}

function isAircraft(type: SimUnitType | undefined): boolean {
  return type?.air !== null && type?.air !== undefined;
}

function hitsAir(type: SimUnitType | undefined): boolean {
  return type?.weapon?.targets?.includes('air') ?? false;
}

// Interceptors (air-only weapons, e.g. the Dragonfly) can't strike ground targets.
function hitsGround(type: SimUnitType | undefined): boolean {
  const targets = type?.weapon?.targets;
  return targets === undefined ? type?.weapon !== null && type?.weapon !== undefined : targets.includes('ground') || targets.includes('structure');
}

// Air base, aircraft purchases and air strikes. Aircraft fly from their base to a target and come
// home by themselves when ammunition or fuel runs low (sim/air.ts), so the AI only buys and launches.
function airOps(
  planner: Planner,
  fighterCount: number,
  known: Array<{ x: number; z: number; kind: string; id: number }>,
  hasKit: boolean,
): void {
  const { world, state } = planner;
  const data = aiDataFor(state.difficulty, state.personality);
  if (data.airBaseAfterFighters <= 0) {
    return;
  }
  const baseType = planner.myStructureTypes().find((t) => t.kind === 'airBase');
  const bases = planner.ownStructures().filter((s) => planner.structureKind(s) === 'airBase');
  if (
    baseType &&
    bases.length === 0 &&
    !hasKit &&
    fighterCount >= data.airBaseAfterFighters &&
    planner.queued(baseType.id) === 0 &&
    isItemUnlocked(world, planner.player, baseType.id)
  ) {
    planner.buyStructure(baseType, data.reserveOre);
    return;
  }
  if (bases.length === 0) {
    return;
  }
  const view = perceivedUnits(world, planner.player);
  const enemyAir = view.units.filter(
    (u) => isHostile(world, planner.player, u.owner) && isAirborne(u),
  );
  const airTypes = planner
    .myTypes()
    .filter((t) => isAircraft(t) && t.weapon !== null && isItemUnlocked(world, planner.player, t.id))
    .sort((a, b) => a.id.localeCompare(b.id));
  const queuedAir = airTypes.reduce((sum, t) => sum + planner.queued(t.id), 0);
  if (airTypes.length > 0 && queuedAir === 0 && hasFreeAirSlot(world, planner.player)) {
    const owned = planner.ownUnits();
    const pick =
      (enemyAir.length > 0 ? airTypes.find((t) => hitsAir(t)) : undefined) ??
      airTypes
        .filter((t) => hitsGround(t))
        .map((t) => ({ t, count: owned.filter((u) => u.typeId === t.id).length }))
        .sort((x, y) => x.count - y.count || x.t.id.localeCompare(y.t.id))[0]?.t;
    if (pick) {
      planner.buyUnit(pick, data.reserveOre);
    }
  }

  const ready = planner.ownUnits().filter((u) => {
    const type = planner.unitType(u);
    return (
      u.air !== null &&
      u.air.mode === 'parked' &&
      type?.air &&
      u.air.ammo >= type.air.ammo &&
      u.air.fuelLeft >= type.air.fuelSec
    );
  });
  if (ready.length === 0) {
    return;
  }
  // Interceptors first: anything that can hit air goes after enemy aircraft near our holdings.
  const pad = planner.ownStructures().find((s) => planner.structureKind(s) === 'pad');
  const intruder = pad
    ? enemyAir
        .filter((u) => Math.hypot(u.x - pad.x, u.z - pad.z) < DEFEND_RADIUS * 2)
        .sort((a, b) => Math.hypot(a.x - pad.x, a.z - pad.z) - Math.hypot(b.x - pad.x, b.z - pad.z) || a.id - b.id)[0]
    : undefined;
  if (intruder) {
    const interceptors = ready.filter((u) => hitsAir(planner.unitType(u))).map((u) => u.id);
    if (interceptors.length > 0) {
      planner.commands.push({ kind: 'air', unitIds: interceptors, action: 'launch' });
      planner.commands.push({ kind: 'attack', unitIds: interceptors, targetId: intruder.id });
      return;
    }
  }
  const strikers = ready.filter((u) => hitsGround(planner.unitType(u)));
  if (strikers.length < data.airStrikeSize) {
    return;
  }
  // Strike: radar and turrets first (they blind and guard), then pads; workers if no structure is known.
  const rank = (kind: string): number => (kind === 'radar' ? 0 : kind === 'turret' ? 1 : kind === 'metalStation' ? 2 : kind === 'pad' ? 3 : 4);
  const home = bases[0] ?? pad;
  const target = [...known]
    .sort(
      (a, b) =>
        rank(a.kind) - rank(b.kind) ||
        (home ? Math.hypot(a.x - home.x, a.z - home.z) - Math.hypot(b.x - home.x, b.z - home.z) : 0) ||
        a.id - b.id,
    )[0];
  const worker = view.units.find((u) => isHostile(world, planner.player, u.owner) && u.job !== null);
  const ids = strikers.map((u) => u.id);
  if (target) {
    planner.commands.push({ kind: 'air', unitIds: ids, action: 'launch' });
    planner.commands.push({ kind: 'attackMove', unitIds: ids, x: target.x, z: target.z });
  } else if (worker) {
    planner.commands.push({ kind: 'air', unitIds: ids, action: 'launch' });
    planner.commands.push({ kind: 'attack', unitIds: ids, targetId: worker.id });
  }
}

function strategic(planner: Planner): void {
  const { world, state } = planner;
  const data = aiDataFor(state.difficulty, state.personality);
  const units = planner.ownUnits();
  const types = planner.myTypes();
  const structures = planner.ownStructures();
  const pad = structures.find((s) => planner.structureKind(s) === 'pad');
  if (!pad) {
    return;
  }

  placeKits(planner);
  assignWorkers(planner);

  // Skirmish endgame: every ore field is mined out and nothing is still being hauled in, so no
  // more workers or stations are worth buying. (Missions script their own sides.)
  const minedOut =
    world.mission === null &&
    !world.deposits.some((d) => d.kind === 'ore' && (d.amount > 1 || crateOre(d, planner.player) > 1)) &&
    !units.some((u) => (u.job?.load ?? 0) > 0);

  const stationTypeEarly = planner.myStructureTypes().find((t) => t.kind === 'metalStation');
  const taken = foreignStationDeposits(planner);
  const freeMetal = world.deposits.some((d) => freeMetalDeposit(planner, d.id, taken));
  const stationCount = structures.filter((s) => planner.structureKind(s) === 'metalStation').length;
  if (stationTypeEarly && !minedOut && stationCount < data.maxStations && freeMetal && !world.pendingKits.some((k) => k.owner === planner.player)) {
    planner.metalReserve = stationTypeEarly.cost.metal;
  }
  const minerType = types.find((t) => isMiner(t));
  const miners = units.filter((u) => isMiner(planner.unitType(u))).length + (minerType ? planner.queued(minerType.id) : 0);
  if (minerType && miners < data.minersWanted && !minedOut) {
    planner.buyUnit(minerType, 0);
  }

  const stationType = planner.myStructureTypes().find((t) => t.kind === 'metalStation');
  const hasStation = structures.some((s) => {
    if (planner.structureKind(s) !== 'metalStation') {
      return false;
    }
    const deposit = world.deposits.find((d) => d.id === s.depositId);
    return deposit !== undefined && deposit.amount > 1;
  });
  // A station kit with nowhere left to go must not block every other purchase forever.
  const hasKit =
    world.pendingKits.some(
      (k) =>
        k.owner === planner.player &&
        !(world.structureTypes.get(k.structureTypeId)?.buildOnMetalDeposit === true && !freeMetal),
    ) || units.some((u) => isPackedOnTheWay(u));
  if (
    stationType &&
    !minedOut &&
    stationCount < data.maxStations &&
    !hasKit &&
    planner.queued(stationType.id) === 0 &&
    freeMetal
  ) {
    planner.buyStructure(stationType, 0, false);
  }
  const tugType = types.find((t) => isTug(t));
  // Haulers carry both the miners' ore crates and the stations' metal to the pad: about one per
  // miner plus one for metal.
  const minerCount = units.filter((u) => isMiner(planner.unitType(u))).length;
  const tugCount = units.filter((u) => isTug(planner.unitType(u))).length;
  const tugsWanted = Math.min(5, Math.max(1, minerCount) + (hasStation || hasKit ? 1 : 0));
  if (tugType && tugCount < tugsWanted && planner.queued(tugType.id) === 0 && !minedOut) {
    planner.buyUnit(tugType, 0);
  }

  // Metal is still reachable if one of our stations sits on a non-empty deposit or a free deposit
  // is left to build on. Deposits held by an enemy station don't count.
  const metalLeft =
    freeMetal ||
    world.deposits.some(
      (d) =>
        d.kind === 'metal' &&
        d.amount > 1 &&
        structures.some((st) => st.depositId === d.id && planner.structureKind(st) === 'metalStation'),
    );
  const cheapestTankMetal = Math.min(...types.filter((t) => isFighter(t)).map((t) => t.metalCost), Infinity);
  const cheapest = types
    .filter((t) => isFighter(t, true))
    .sort((a, b) => valueOf(a) - valueOf(b) || a.id.localeCompare(b.id))[0];
  // Endgame (minedOut): the last ore is spent on whatever fighter it buys (scouts too, no reserve
  // kept back); once even the cheapest is out of reach no bigger army is ever coming, so whatever
  // is left attacks instead of idling at home for the rest of the match.
  const broke = minedOut && (!cheapest || !planner.canAfford(cheapest.oreCost, cheapest.metalCost, 0, false));
  const armyReserve = minedOut ? 0 : data.reserveOre;
  const desperate = minedOut || (!metalLeft && planner.canAfford(0, cheapestTankMetal, 0, false) === false);
  const fighters = units.filter((u) => isFighter(planner.unitType(u), desperate));
  const armyValue = fighters.reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
  const known = knownEnemyStructures(world, planner.player);

  // Scout until an enemy structure is known.
  const scoutType = types.filter((t) => t.role === 'scout').sort((a, b) => valueOf(a) - valueOf(b))[0];
  const scoutUnit = units.find((u) => planner.unitType(u)?.role === 'scout');
  if (scoutUnit) {
    state.scoutId = scoutUnit.id;
  } else if (known.length === 0 && scoutType && planner.queued(scoutType.id) === 0) {
    planner.buyUnit(scoutType, data.reserveOre);
  }
  const activeScout = units.find((u) => u.id === state.scoutId);
  if (activeScout) {
    if (known.length > 0) {
      // Its job is done: back home, once. A scout already fighting (in the attack group, or on
      // an attack order) is left to it, or it would be pulled out of every fight it joins.
      state.scoutId = null;
      const fighting =
        state.groupIds.includes(activeScout.id) ||
        activeScout.order.kind === 'attack' ||
        activeScout.order.kind === 'attackMove';
      if (!fighting && Math.hypot(activeScout.x - pad.x, activeScout.z - pad.z) > DEFEND_RADIUS) {
        planner.commands.push({ kind: 'move', unitIds: [activeScout.id], ...homeSpot(world, pad) });
      }
    } else if (activeScout.order.kind === 'idle') {
      const points = scoutPoints(world, state, pad);
      const point = points[state.waypoint % points.length];
      state.waypoint += 1;
      if (point) {
        planner.commands.push({ kind: 'move', unitIds: [activeScout.id], x: point.x, z: point.z });
      }
    }
  }

  // Army, research and defences. Research needs no building: one step at a time once an army exists.
  const sideRes = world.research.find((r) => r.player === planner.player);
  const researchIdle = !sideRes || (sideRes.active === null && sideRes.queue.length === 0);
  if (data.research && researchIdle && fighters.length >= 3) {
    const done = researchDone(world, planner.player);
    const prefix = `research.${faction(world, planner.player)}.`;
    const node = AI_RESEARCH_ORDER.map((name) => world.researchTree.get(prefix + name))
      .find((n) => n !== undefined && !done.has(n.id) && n.requires.every((r) => done.has(r)));
    if (node && planner.canAfford(node.cost.ore, node.cost.metal, data.reserveOre + 100)) {
      planner.commands.push({ kind: 'research', nodeId: node.id });
    }
  }
  // Every other defence is anti-air once enemy aircraft have shown up (and it is unlocked).
  const turretTypes = planner
    .myStructureTypes()
    .filter((t) => t.kind === 'turret' && isItemUnlocked(world, planner.player, t.id))
    .sort((a, b) => a.id.localeCompare(b.id));
  const ownTurrets = structures.filter((s) => planner.structureKind(s) === 'turret');
  const turrets = ownTurrets.length;
  const enemyAirSeen = perceivedUnits(world, planner.player).units.some(
    (u) => isHostile(world, planner.player, u.owner) && u.air !== null,
  );
  const antiAir = turretTypes.find((t) => t.weapon?.targets?.includes('air'));
  const groundGun = turretTypes.find((t) => !t.weapon?.targets?.includes('air')) ?? turretTypes[0];
  const antiAirCount = ownTurrets.filter((s) => s.typeId === antiAir?.id).length;
  const turretType = enemyAirSeen && antiAir && antiAirCount * 2 <= turrets ? antiAir : groundGun;
  const turretQueued = turretTypes.some((t) => planner.queued(t.id) > 0);
  let savingForTurret = false;
  if (turretType && !hasKit && turrets < Math.floor(fighters.length / data.fightersPerTurret) && !turretQueued) {
    const bought = planner.buyStructure(turretType, data.reserveOre + data.turretReserve);
    savingForTurret = !bought && !minedOut && turrets < data.turretsFirst;
  }
  const combat = types
    .filter((t) => isFighter(t, desperate))
    .sort((a, b) => a.id.localeCompare(b.id));
  if (combat.length > 0 && !savingForTurret) {
    // Fewest of first, each count scaled by this side's liking for the type.
    const order = combat
      .map((t) => ({ t, count: (units.filter((u) => u.typeId === t.id).length + planner.queued(t.id) + 0.5) / mixWeight(state, t.id) }))
      .sort((x, y) => x.count - y.count || x.t.id.localeCompare(y.t.id));
    for (const entry of order) {
      if (planner.buyUnit(entry.t, armyReserve)) {
        break;
      }
    }
  }

  airOps(planner, fighters.length, known, hasKit);

  // Retreat a mauled attack group.
  if (state.groupIds.length > 0) {
    const alive = fighters.filter((u) => state.groupIds.includes(u.id) && u.order.kind !== 'idle');
    const value = alive.reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
    if (alive.length === 0) {
      state.groupIds = [];
      state.groupStartValue = 0;
    } else if (!broke && value < state.groupStartValue * (1 - data.retreatLossFraction)) {
      planner.commands.push({ kind: 'move', unitIds: alive.map((u) => u.id), ...homeSpot(world, pad) });
      state.groupIds = [];
    }
  }

  // Defend, otherwise attack once the army is big enough.
  const view = perceivedUnits(world, planner.player);
  const holdings = [...units.map((u) => ({ x: u.x, z: u.z })), ...structures.map((st) => ({ x: st.x, z: st.z }))];
  const threats = view.units
    .filter(
      (u) =>
        isHostile(world, planner.player, u.owner) &&
        holdings.some((h) => Math.hypot(h.x - u.x, h.z - u.z) < DEFEND_RADIUS) &&
        Math.hypot(pad.x - u.x, pad.z - u.z) < DEFEND_RADIUS * 2,
    )
    .sort((a, b) => Math.hypot(pad.x - a.x, pad.z - a.z) - Math.hypot(pad.x - b.x, pad.z - b.z) || a.id - b.id);
  const idle = fighters.filter((u) => u.order.kind === 'idle');
  const threat = data.defends ? threats[0] : undefined;
  if (threat) {
    const defenders = fighters.filter(
      (u) => u.order.kind === 'idle' || (u.order.kind === 'attackMove' && Math.hypot(u.x - pad.x, u.z - pad.z) < DEFEND_RADIUS * 2),
    );
    if (defenders.length > 0) {
      planner.commands.push({ kind: 'attackMove', unitIds: defenders.map((u) => u.id), x: threat.x, z: threat.z });
    }
    return;
  }
  const decay = Math.max(0.15, 1 - world.tick / (15 * 1200));
  const threshold = broke ? 0 : data.attackThresholdValue * decay * (state.attackScale ?? 1);
  const idleValue = idle.reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
  if (idle.length > 0 && (idleValue >= threshold || (armyValue >= threshold && state.groupIds.length === 0))) {
    let target: { x: number; z: number } | undefined;
    let knownTarget = false;
    const workers = view.units.filter((u) => isHostile(world, planner.player, u.owner) && (u.job !== null));
    const worker = planner.varied ? planner.pick(comparable(workers, pad)) : workers[0];
    if (worker) {
      target = { x: worker.x, z: worker.z };
      knownTarget = true;
    } else {
      const rank = (kind: string): number => (kind === 'radar' ? 0 : kind === 'pad' ? 1 : 2);
      const best = Math.min(...known.map((k) => rank(k.kind)));
      const pick = planner.pick(comparable(known.filter((k) => rank(k.kind) === best), pad));
      if (pick) {
        knownTarget = true;
        target = { x: pick.x, z: pick.z };
        state.lastPads = [{ x: pick.x, z: pick.z }];
      } else {
        const points = waypoints(world, pad);
        target = points[state.waypoint % points.length];
        state.waypoint += 1;
      }
    }
    if (target && idle.length > 0) {
      const ids = idle.map((u) => u.id);
      const via = knownTarget ? flankPoint(planner, idle, target) : null;
      if (via) {
        planner.commands.push({ kind: 'attackMove', unitIds: ids, x: via.x, z: via.z });
        planner.commands.push({ kind: 'attackMove', unitIds: ids, x: target.x, z: target.z, queue: true });
      } else {
        planner.commands.push({ kind: 'attackMove', unitIds: ids, x: target.x, z: target.z });
      }
      if (state.attackScale !== undefined) {
        state.attackScale = drawAttackScale(planner.roll(), state.attackScaleRange);
      }
      // New units join the group already out fighting rather than replacing it: a member dropped
      // from the group while on an attack order would be recalled home as a stray defender.
      const staying = fighters.filter((u) => state.groupIds.includes(u.id) && u.order.kind !== 'idle');
      state.groupIds = [...staying, ...idle].map((u) => u.id);
      state.groupStartValue = [...staying, ...idle].reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
    }
  }
}

// The candidates about as close to home as the nearest one, nearest first (ties by id), so the
// AI may go for any of them rather than always the same one.
function comparable<T extends { x: number; z: number; id: number }>(items: readonly T[], home: { x: number; z: number }): T[] {
  const sorted = items
    .map((item) => ({ item, d: Math.hypot(item.x - home.x, item.z - home.z) }))
    .sort((a, b) => a.d - b.d || a.item.id - b.item.id);
  const nearest = sorted[0]?.d ?? 0;
  const limit = nearest * AI_VARIETY.targetSlackFactor + AI_VARIETY.targetSlackMetres;
  return sorted.filter((entry) => entry.d <= limit).map((entry) => entry.item);
}

function pathLength(from: { x: number; z: number }, path: ReadonlyArray<{ x: number; z: number }>): number {
  let total = 0;
  let at = from;
  for (const point of path) {
    total += Math.hypot(point.x - at.x, point.z - at.z);
    at = point;
  }
  return total;
}

// Somewhere to swing out to on the way to the target, to one side of the straight line, or null
// to go straight in. The point must be open ground the group can reach, and the detour through it
// no more than a set fraction longer than the direct route.
function flankPoint(planner: Planner, group: readonly UnitState[], target: { x: number; z: number }): { x: number; z: number } | null {
  const { world, state } = planner;
  if (state.traitSeed === undefined || group.length === 0) {
    return null;
  }
  // Draw every roll up front so the stream advances the same whatever the terrain allows.
  const flank = planner.roll();
  const sideRoll = planner.roll();
  const offsetRoll = planner.roll();
  const alongRoll = planner.roll();
  if (flank >= AI_VARIETY.flankChance) {
    return null;
  }
  const from = {
    x: group.reduce((sum, u) => sum + u.x, 0) / group.length,
    z: group.reduce((sum, u) => sum + u.z, 0) / group.length,
  };
  const dx = target.x - from.x;
  const dz = target.z - from.z;
  const distance = Math.hypot(dx, dz);
  if (distance < AI_VARIETY.flankMinDistance) {
    return null;
  }
  const direct = findPath(world.map, from.x, from.z, target.x, target.z);
  if (!direct) {
    return null;
  }
  const directLength = pathLength(from, direct);
  const along = between(alongRoll, 0.4, 0.6);
  const offset = between(offsetRoll, AI_VARIETY.flankOffsetMin, AI_VARIETY.flankOffsetMax) * distance;
  const firstSide = sideRoll < 0.5 ? 1 : -1;
  // The chosen side first, then the other, then each at half the swing.
  for (const [side, scale] of [[firstSide, 1], [-firstSide, 1], [firstSide, 0.5], [-firstSide, 0.5]] as const) {
    const raw = {
      x: from.x + dx * along + (-dz / distance) * offset * scale * side,
      z: from.z + dz * along + (dx / distance) * offset * scale * side,
    };
    const point = clampToMap(world.map, raw.x, raw.z, UNIT_RADIUS * 4);
    if (isBlockedAt(world.map, point.x, point.z)) {
      continue;
    }
    const out = findPath(world.map, from.x, from.z, point.x, point.z);
    const end = out?.[out.length - 1];
    if (!out || !end || Math.hypot(end.x - point.x, end.z - point.z) > 3) {
      continue;
    }
    const back = findPath(world.map, point.x, point.z, target.x, target.z);
    if (!back) {
      continue;
    }
    if (pathLength(from, out) + pathLength(point, back) <= directLength * AI_VARIETY.flankMaxDetour) {
      return point;
    }
  }
  return null;
}

function tactical(planner: Planner): void {
  const { world, state } = planner;
  const data = aiDataFor(state.difficulty, state.personality);
  const view = perceivedUnits(world, planner.player);
  const enemies = view.units.filter((u) => isHostile(world, planner.player, u.owner));
  const repairer = planner.ownUnits().find((u) => planner.unitType(u)?.repair);
  const pad = planner.ownStructures().find((s) => planner.structureKind(s) === 'pad');
  for (const unit of planner.ownUnits()) {
    const type = planner.unitType(unit);
    if (!type || !isFighter(type, true) || unit.transform || (Math.floor((world.tick + state.player * 7) / TACTICAL_EVERY_TICKS) + unit.id) % UNIT_ORDER_PERIOD !== 0) {
      continue;
    }
    if (data.focusFire && repairer && unit.hp < type.hp * RETREAT_HP_FRACTION && unit.order.kind !== 'move') {
      const home = repairer;
      if (home) {
        planner.commands.push({ kind: 'move', unitIds: [unit.id], x: home.x, z: home.z });
        continue;
      }
    }
    // A defender that locked onto a raider stops chasing once it is well away from home: a fast
    // scout would otherwise lead it all the way into the enemy's base. The attack group may chase.
    if (
      unit.order.kind === 'attack' &&
      pad &&
      !state.groupIds.includes(unit.id) &&
      Math.hypot(unit.x - pad.x, unit.z - pad.z) > DEFEND_RADIUS * 2
    ) {
      planner.commands.push({ kind: 'move', unitIds: [unit.id], ...homeSpot(world, pad) });
      continue;
    }
    if (!type.weapon || unit.order.kind === 'attack' || unit.order.kind === 'move') {
      continue;
    }
    const weapon = type.weapon;
    const range = weapon.range;
    // Only targets this gun can hit: a ground tank never chases an aircraft in flight.
    const hittable = enemies.filter((e) => weaponCanHit(weapon, unitTargetKind(e)));
    const structureInRange = weaponCanHit(weapon, 'structure')
      ? view.structures
          .filter((e) => isHostile(world, planner.player, e.owner) && Math.hypot(e.x - unit.x, e.z - unit.z) <= range + 2)
          .sort((a, b) => a.hp - b.hp || a.id - b.id)[0]
      : undefined;
    const anyEnemyNear = hittable.some((e) => Math.hypot(e.x - unit.x, e.z - unit.z) <= range + 4);
    if (structureInRange && !anyEnemyNear) {
      planner.commands.push({ kind: 'attack', unitIds: [unit.id], targetId: structureInRange.id });
      continue;
    }
    const inRange = hittable
      .filter((e) => Math.hypot(e.x - unit.x, e.z - unit.z) <= range)
      .sort((a, b) => a.hp - b.hp || a.id - b.id)[0];
    if (inRange && data.focusFire) {
      planner.commands.push({ kind: 'attack', unitIds: [unit.id], targetId: inRange.id });
    }
  }
}

// One AI decision step for one side. Reads only the perception API and its own side's state and
// returns commands; the caller applies them through the normal command channel.
export function thinkAi(world: WorldState, input: AiState): { commands: Command[]; state: AiState } {
  const state: AiState = { ...input, groupIds: [...input.groupIds], lastPads: input.lastPads.map((p) => ({ ...p })) };
  const planner = new Planner(world, state);
  const data = aiDataFor(state.difficulty, state.personality);
  const offset = state.player * 7;
  if ((world.tick + offset) % data.strategicEveryTicks === 0) {
    strategic(planner);
  }
  if ((world.tick + offset) % TACTICAL_EVERY_TICKS === 0) {
    tactical(planner);
  }
  state.rngState = planner.endRng();
  const commands = planner.commands.map((c) => ({ ...c, tick: world.tick + 1, issuer: state.player }));
  return { commands, state };
}
