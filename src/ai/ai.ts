import type { Command } from '../sim/commands';
import { isHostile } from '../sim/diplomacy';
import { crateOre, isFightingUnitType } from '../sim/economy';
import { hasFreeAirSlot, isAirborne, unitTargetKind, weaponCanHit } from '../sim/air';
import { Rng } from '../sim/rng';
import { isItemUnlocked, isUpgradeAvailable, researchDone } from '../sim/research';
import { placementValidity } from '../sim/spawn';
import { padLayout } from '../sim/pad';
import { clampToMap, isBlockedAt } from '../sim/map';
import { findPath } from '../sim/pathfinding';
import { UNIT_RADIUS, UPGRADE_COST_METAL, UPGRADE_COST_ORE } from '../sim/tuning';
import { perceivedUnits } from '../sim/vision';
import { isPackedOnTheWay } from '../sim/unpack';
import type {
  AiDifficulty,
  AiState,
  PlayerId,
  ResearchNode,
  SimStructureType,
  SimUnitType,
  StructureState,
  UnitState,
  UpgradeKind,
  WorldState,
} from '../sim/types';
import {
  AI_DATA,
  AI_RESEARCH_ORDER,
  AI_VARIETY,
  AIR_MIX,
  ARTILLERY_AFTER_FIGHTERS,
  ARTILLERY_STANDOFF,
  BASE_MIX,
  DEFEND_RADIUS,
  HOME_PAST_RALLY,
  KIT_RING_RADIUS,
  OUTMATCHED_RATIO,
  RAID_RETREAT_HP,
  REGROUP_SEC,
  STALLED_INCOME_SEC,
  RETREAT_HP_FRACTION,
  SKIRMISH_WAVE_GROWTH,
  SKIRMISH_WAVE_MAX,
  TACTICAL_EVERY_TICKS,
  UNIT_ORDER_PERIOD,
} from './aiData';

type Untimed = Command extends infer C ? (C extends Command ? Omit<C, 'tick' | 'issuer'> : never) : never;

export interface AiOptions {
  /** Narrower bounds for the per-attack threshold scale (a mission's aiAttackScale). */
  attackScaleRange?: [number, number];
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

// Skirmish memory the AI keeps in its own state (saved with it; absent in older saves).
interface AiMemory {
  /** Enemy units seen lately, by UnitClass index (decays while unseen). */
  intel?: number[];
  /** Units out raiding enemy miners. */
  raidIds?: number[];
  /** Tick the next raid may set out. */
  nextRaidTick?: number;
  /** After a retreat, no new attack before this tick. */
  regroupUntil?: number;
  /** No income left (skirmish): everything fights to the end, nobody limps home. */
  allIn?: boolean;
  /** Ore gathered so far, and the tick that total last grew (to notice an economy that stopped). */
  gathered?: number;
  incomeTick?: number;
}

type BrainState = AiState & AiMemory;

class Planner {
  readonly commands: Untimed[] = [];
  private ore: number;
  private metal: number;
  metalReserve = 0;
  private readonly rng: Rng;

  constructor(
    readonly world: WorldState,
    readonly state: BrainState,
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
    const pads = this.ownStructures().filter((s) => this.structureKind(s) === 'pad');
    if (pads.length === 0 || !isItemUnlocked(this.world, this.player, itemId) || !this.canAfford(ore, metal, reserve, useMetalReserve)) {
      return false;
    }
    const orders = this.world.dropQueue.filter((o) => o.owner === this.player);
    // A short queue per pad: enough to keep every pad busy, not so long that the money sits in it.
    if (orders.length >= (this.world.mission === null ? 2 + pads.length : 3)) {
      return false;
    }
    // The pad with the fewest orders waiting (the oldest on a tie).
    const pad = pads
      .map((item) => ({ item, waiting: orders.filter((o) => o.padId === item.id).length }))
      .sort((a, b) => a.waiting - b.waiting || a.item.id - b.item.id)[0]!.item;
    this.ore -= ore;
    this.metal -= metal;
    this.state.spent += ore + metal;
    this.commands.push({ kind: 'buy', itemId, padId: pad.id });
    return true;
  }

  /** Ore on hand as this plan sees it (after what it already bought this step). */
  get oreLeft(): number {
    return this.ore;
  }

  get metalLeft(): number {
    return this.metal;
  }

  /** Spends without a purchase command (research and upgrades are their own commands). */
  spend(ore: number, metal: number): void {
    this.ore -= ore;
    this.metal -= metal;
    this.state.spent += ore + metal;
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
    // A new landing pad goes out by the ore field picked for it (an expansion).
    const field = type.kind === 'pad' ? expansionField(planner) : undefined;
    if (field) {
      const spot = spotNear(planner, type, field, 13, 4);
      if (spot) {
        planner.commands.push({ kind: 'placeKit', kitId: kit.id, x: spot.x, z: spot.z });
        continue;
      }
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

// The first open spot for a structure on rings round a point, nearest ring first.
function spotNear(
  planner: Planner,
  type: SimStructureType,
  centre: { x: number; z: number },
  firstRadius: number,
  rings: number,
): { x: number; z: number } | undefined {
  for (let ring = 0; ring < rings; ring += 1) {
    const radius = firstRadius + ring * 4;
    for (let step = 0; step < 16; step += 1) {
      const angle = (step / 16) * Math.PI * 2;
      const x = Math.round(centre.x + Math.cos(angle) * radius);
      const z = Math.round(centre.z + Math.sin(angle) * radius);
      if (placementValidity(planner.world, planner.player, type, x, z).valid) {
        return { x, z };
      }
    }
  }
  return undefined;
}

// Where a second (or third) landing pad should go: the richest-looking ore field that is well
// away from every pad we have, not next to a known enemy building, nearest home first.
function expansionField(planner: Planner): { x: number; z: number; id: number } | undefined {
  const { world } = planner;
  const pads = planner.ownStructures().filter((s) => planner.structureKind(s) === 'pad');
  const home = pads[0];
  if (!home) {
    return undefined;
  }
  const enemy = knownEnemyStructures(world, planner.player);
  return world.deposits
    .filter(
      (d) =>
        d.kind === 'ore' &&
        d.amount >= 300 &&
        pads.every((p) => Math.hypot(p.x - d.x, p.z - d.z) > 32) &&
        enemy.every((e) => Math.hypot(e.x - d.x, e.z - d.z) > 40),
    )
    .sort((a, b) => Math.hypot(a.x - home.x, a.z - home.z) - Math.hypot(b.x - home.x, b.z - home.z) || a.id - b.id)[0];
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
    // The least worked field (miners crowding one field get in each other's way), then one near
    // a pad of ours (a short haul), then the nearest.
    const pads = planner.ownStructures().filter((s) => planner.structureKind(s) === 'pad');
    const haul = (d: { x: number; z: number }): number =>
      pads.some((p) => Math.hypot(p.x - d.x, p.z - d.z) < 45) ? 0 : 1;
    const deposit = world.deposits
      .filter((d) => d.kind === 'ore' && d.amount > 0)
      .sort(
        (a, b) =>
          (busy.get(a.id) ?? 0) - (busy.get(b.id) ?? 0) ||
          haul(a) - haul(b) ||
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

// Where to look for an enemy nobody has seen lately: the likely start positions first, then the
// four corners and the centre, then every resource site (where a side that lost its base digs
// in again). Only the corners and centre once made a hunt circle for twenty minutes past a
// rebuilt pad that stood 24 m from the nearest corner.
function waypoints(world: WorldState, home: { x: number; z: number }): Array<{ x: number; z: number }> {
  const e = world.map.size * 0.38;
  const far = (a: { x: number; z: number }, b: { x: number; z: number }): number =>
    Math.hypot(b.x - home.x, b.z - home.z) - Math.hypot(a.x - home.x, a.z - home.z);
  // Skirmish maps are symmetric: the other starts are home mirrored through the centre or turned
  // a quarter round it.
  const starts = [
    { x: -home.x, z: -home.z },
    { x: -home.z, z: home.x },
    { x: home.z, z: -home.x },
  ]
    .map((p) => clampToMap(world.map, p.x, p.z, UNIT_RADIUS * 4))
    .filter((p) => Math.hypot(p.x - home.x, p.z - home.z) > 30)
    .sort(far);
  const corners = [
    { x: e, z: e },
    { x: -e, z: e },
    { x: e, z: -e },
    { x: -e, z: -e },
    { x: 0, z: 0 },
  ].sort(far);
  const sites = world.deposits
    .filter((d) => Math.hypot(d.x - home.x, d.z - home.z) > 30)
    .map((d) => ({ x: d.x, z: d.z }))
    .sort(far);
  const out: Array<{ x: number; z: number }> = [];
  for (const point of [...starts, ...corners, ...sites]) {
    if (!out.some((p) => Math.hypot(p.x - point.x, p.z - point.z) < 20)) {
      out.push(point);
    }
  }
  return out;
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
  const data = AI_DATA[state.difficulty];
  const baseAfter = world.mission === null ? data.airBaseAfterFighters : data.missionAirBaseAfterFighters;
  if (baseAfter <= 0) {
    return;
  }
  const baseType = planner.myStructureTypes().find((t) => t.kind === 'airBase');
  const bases = planner.ownStructures().filter((s) => planner.structureKind(s) === 'airBase');
  if (
    world.mission !== null &&
    baseType &&
    bases.length === 0 &&
    !hasKit &&
    fighterCount >= baseAfter &&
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
  // Skirmish buys its aircraft in the army mix (strategic); missions buy them here.
  if (world.mission !== null && airTypes.length > 0 && queuedAir === 0 && hasFreeAirSlot(world, planner.player)) {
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
  // With nothing more coming (no income), a lone aircraft flies alone rather than wait for a pair.
  if (strikers.length < (state.allIn ? 1 : data.airStrikeSize)) {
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

// What kind of fighting unit a type is, for the army mix and for reading the enemy's army.
type UnitClass = 'light' | 'hover' | 'missile' | 'heavy' | 'artillery' | 'air' | 'scout';
const INTEL_CLASSES: readonly UnitClass[] = ['light', 'hover', 'missile', 'heavy', 'artillery', 'air', 'scout'];
/** intel[] index of enemy towers (after the unit classes). */
const INTEL_TOWERS = INTEL_CLASSES.length;

function unitClass(type: SimUnitType | undefined): UnitClass | null {
  if (!type || !type.weapon || type.workerKind !== null) {
    return null;
  }
  if (type.air) {
    return 'air';
  }
  if (type.role === 'scout') {
    return 'scout';
  }
  if (type.role === 'artillery') {
    return 'artillery';
  }
  if (type.weapon.targets?.includes('air')) {
    return 'missile';
  }
  if (type.armor >= 8) {
    return 'heavy';
  }
  if (type.movement === 'hover') {
    return 'hover';
  }
  return 'light';
}

// Remembers what the enemy has fielded: each class keeps the most seen at once, fading slowly
// while out of sight, so the mix keeps answering an army that has gone back behind the fog.
function updateIntel(planner: Planner): number[] {
  const { world, state } = planner;
  const view = perceivedUnits(world, planner.player);
  const seen = new Array<number>(INTEL_CLASSES.length + 1).fill(0);
  for (const u of view.units) {
    if (!isHostile(world, planner.player, u.owner)) {
      continue;
    }
    const cls = unitClass(world.unitTypes.get(u.typeId));
    if (cls) {
      seen[INTEL_CLASSES.indexOf(cls)]! += 1;
    }
  }
  for (const st of [...view.structures, ...view.ghosts]) {
    if (isHostile(world, planner.player, st.owner) && world.structureTypes.get(st.typeId)?.kind === 'turret') {
      seen[INTEL_TOWERS]! += 1;
    }
  }
  const old = state.intel ?? [];
  const intel = seen.map((count, i) => Math.max(count, Math.round((old[i] ?? 0) * 0.98 * 100) / 100));
  state.intel = intel;
  return intel;
}

// How much this side wants of each class: an even base mix, plus answers to what it has seen
// (missile tanks for aircraft, heavies for a tank swarm, raiders for artillery, guns for towers).
function mixWanted(planner: Planner, intel: readonly number[], counter: number, airRoom: boolean): Record<UnitClass, number> {
  const seen = (cls: UnitClass): number => intel[INTEL_CLASSES.indexOf(cls)] ?? 0;
  const towers = intel[INTEL_TOWERS] ?? 0;
  const enemy = Math.max(1, INTEL_CLASSES.reduce((sum, cls) => sum + seen(cls), 0));
  const share = (cls: UnitClass): number => seen(cls) / enemy;
  const want: Record<UnitClass, number> = {
    light: BASE_MIX.light ?? 3,
    hover: BASE_MIX.hover ?? 1,
    missile: BASE_MIX.missile ?? 1,
    heavy: BASE_MIX.heavy ?? 1,
    artillery: BASE_MIX.artillery ?? 0.5,
    air: 0,
    scout: 0,
  };
  want.missile += counter * (8 * share('air') + 2 * share('artillery'));
  want.heavy += counter * (3 * share('light') + 2 * share('hover'));
  want.hover += counter * (4 * share('artillery') + 3 * share('missile'));
  want.light += counter * (2 * share('heavy'));
  want.artillery += counter * (Math.min(3, towers) * 0.8 + 1.5 * share('heavy'));
  // Aircraft once there is an airfield with room: strikes on artillery and towers, which they fly
  // over, and on workers.
  if (airRoom) {
    want.air = AIR_MIX + counter * (2 * share('artillery') + 0.4 * Math.min(3, towers) + 3 * share('air'));
  }
  // Artillery only pays once there is a line of tanks to stand behind.
  if (planner.ownUnits().filter((u) => isFighter(planner.unitType(u))).length < ARTILLERY_AFTER_FIGHTERS) {
    want.artillery = 0;
  }
  return want;
}

// The next research step this side wants, answering what it has seen first: missiles against
// aircraft, heavy guns against towers and heavies.
function nextResearch(planner: Planner, intel: readonly number[] | null): ResearchNode | undefined {
  const { world, state } = planner;
  const data = AI_DATA[state.difficulty];
  const done = researchDone(world, planner.player);
  const prefix = `research.${faction(world, planner.player)}.`;
  let order = [...data.researchOrder];
  if (intel && data.counterWeight > 0) {
    const air = intel[INTEL_CLASSES.indexOf('air')] ?? 0;
    const heavy = intel[INTEL_CLASSES.indexOf('heavy')] ?? 0;
    const towers = intel[INTEL_TOWERS] ?? 0;
    const first: string[] = [];
    if (air > 0) {
      first.push('missiles');
    }
    if (heavy > 1 || towers > 1) {
      first.push('heavy_armor', 'missiles', 'heavy_ordnance');
    }
    order = [...first.filter((name) => order.includes(name)), ...order.filter((name) => !first.includes(name))];
  } else if (planner.varied && order.length > 1) {
    // Each side opens with one of its first two steps (its own taste, fixed for the match).
    const swap = (traitRoll(state, 'research:open') ?? 0) < 0.5;
    if (swap) {
      order = [order[1]!, order[0]!, ...order.slice(2)];
    }
  }
  return order
    .map((name) => world.researchTree.get(prefix + name))
    .find((n): n is ResearchNode => n !== undefined && !done.has(n.id) && n.requires.every((r) => done.has(r)));
}

// About what the enemy army seen lately is worth (a typical price per class).
function enemyArmyEstimate(intel: readonly number[]): number {
  const price: Record<UnitClass, number> = { light: 100, hover: 150, missile: 200, heavy: 300, artillery: 350, air: 300, scout: 70 };
  return INTEL_CLASSES.reduce((sum, cls, i) => sum + (intel[i] ?? 0) * price[cls], 0);
}

// The strength of a set of units, by their price.
function strength(planner: Planner, units: readonly UnitState[]): number {
  return units.reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
}

function centroid(units: readonly { x: number; z: number }[]): { x: number; z: number } {
  const n = Math.max(1, units.length);
  return { x: units.reduce((s, u) => s + u.x, 0) / n, z: units.reduce((s, u) => s + u.z, 0) / n };
}

// Enemy fighting strength the AI can see within a radius of a point (towers count as 150 each).
function enemyStrengthNear(planner: Planner, at: { x: number; z: number }, radius: number): number {
  const { world } = planner;
  const view = perceivedUnits(world, planner.player);
  let total = 0;
  for (const u of view.units) {
    if (isHostile(world, planner.player, u.owner) && Math.hypot(u.x - at.x, u.z - at.z) <= radius) {
      const type = world.unitTypes.get(u.typeId);
      if (unitClass(type) !== null) {
        total += valueOf(type);
      }
    }
  }
  for (const st of view.structures) {
    if (
      isHostile(world, planner.player, st.owner) &&
      world.structureTypes.get(st.typeId)?.kind === 'turret' &&
      Math.hypot(st.x - at.x, st.z - at.z) <= radius
    ) {
      total += 150;
    }
  }
  return total;
}

// Miner raids: the scout (once it has found the enemy) and, on harder levels, a few hover tanks
// go for the enemy's miners and haulers, and run home when hurt or outgunned.
function raids(planner: Planner, pad: StructureState, known: ReadonlyArray<{ x: number; z: number; kind: string; id: number }>): void {
  const { world, state } = planner;
  const data = AI_DATA[state.difficulty];
  const own = planner.ownUnits();
  let raiders = (state.raidIds ?? []).map((id) => own.find((u) => u.id === id)).filter((u): u is UnitState => u !== undefined);
  if (raiders.length > 0) {
    const at = centroid(raiders);
    const hurt = raiders.some((u) => u.hp < (planner.unitType(u)?.hp ?? 1) * RAID_RETREAT_HP);
    const outgunned = enemyStrengthNear(planner, at, 22) > strength(planner, raiders) * 1.5;
    const done = raiders.every((u) => u.order.kind === 'idle');
    if (hurt || outgunned || done) {
      planner.commands.push({ kind: 'move', unitIds: raiders.map((u) => u.id), ...homeSpot(world, pad) });
      raiders = [];
    }
  }
  state.raidIds = raiders.map((u) => u.id);
  if (raiders.length > 0 || data.raidSize <= 0 || world.tick < (state.nextRaidTick ?? 0) || known.length === 0) {
    return;
  }
  const home = homeSpot(world, pad);
  const pool = own
    .filter((u) => {
      const cls = unitClass(planner.unitType(u));
      return (
        (cls === 'scout' || cls === 'hover') &&
        u.order.kind === 'idle' &&
        u.id !== state.scoutId &&
        !state.groupIds.includes(u.id) &&
        u.hp >= (planner.unitType(u)?.hp ?? 1) * 0.8 &&
        Math.hypot(u.x - home.x, u.z - home.z) < DEFEND_RADIUS * 1.5
      );
    })
    .sort((a, b) => (planner.unitType(a)?.role === 'scout' ? 0 : 1) - (planner.unitType(b)?.role === 'scout' ? 0 : 1) || a.id - b.id)
    .slice(0, data.raidSize);
  if (pool.length === 0) {
    return;
  }
  // A visible enemy worker, or else the ore field nearest a known enemy pad (the map is known).
  const view = perceivedUnits(world, planner.player);
  const worker = view.units
    .filter((u) => isHostile(world, planner.player, u.owner) && u.job !== null)
    .sort((a, b) => Math.hypot(a.x - pad.x, a.z - pad.z) - Math.hypot(b.x - pad.x, b.z - pad.z) || a.id - b.id)[0];
  const enemyPads = known.filter((k) => k.kind === 'pad');
  const field = world.deposits
    .filter((d) => d.kind === 'ore' && d.amount > 0 && enemyPads.some((p) => Math.hypot(p.x - d.x, p.z - d.z) < 40))
    .sort((a, b) => {
      const da = Math.min(...enemyPads.map((p) => Math.hypot(p.x - a.x, p.z - a.z)));
      const db = Math.min(...enemyPads.map((p) => Math.hypot(p.x - b.x, p.z - b.z)));
      return da - db || a.id - b.id;
    });
  const target = worker ?? planner.pick(field.slice(0, 3));
  if (!target) {
    return;
  }
  const ids = pool.map((u) => u.id);
  planner.commands.push({ kind: 'attackMove', unitIds: ids, x: target.x, z: target.z });
  state.raidIds = ids;
  state.nextRaidTick = world.tick + data.raidEverySec * 20;
}

// Fire-rate, then armour, on the units that gain most (heavies, artillery, towers), once the
// research it wants is paid for.
function buyUpgrades(planner: Planner, reserve: number, metalFor: number): void {
  const { world } = planner;
  if (!planner.canAfford(UPGRADE_COST_ORE, UPGRADE_COST_METAL + metalFor, reserve, false)) {
    return;
  }
  const kinds: UpgradeKind[] = ['fireRate', 'armor'];
  const valueRank = (cls: UnitClass | null): number => (cls === 'heavy' || cls === 'artillery' ? 0 : cls === 'missile' || cls === 'hover' ? 1 : 2);
  for (const upgrade of kinds) {
    if (!isUpgradeAvailable(world, planner.player, upgrade)) {
      continue;
    }
    const unit = planner
      .ownUnits()
      .filter((u) => {
        const type = planner.unitType(u);
        return isFighter(type) && type?.upgrades.includes(upgrade) && !u.upgrades.includes(upgrade);
      })
      .sort((a, b) => valueRank(unitClass(planner.unitType(a))) - valueRank(unitClass(planner.unitType(b))) || a.id - b.id)[0];
    const tower = planner
      .ownStructures()
      .filter((st) => planner.structureKind(st) === 'turret' && world.structureTypes.get(st.typeId)?.upgrades?.includes(upgrade) && !st.upgrades.includes(upgrade))
      .sort((a, b) => a.id - b.id)[0];
    const pick = unit && valueRank(unitClass(planner.unitType(unit))) === 0 ? unit : (tower ?? unit);
    if (pick) {
      planner.commands.push({ kind: 'upgrade', targetId: pick.id, upgrade });
      planner.spend(UPGRADE_COST_ORE, UPGRADE_COST_METAL);
      return;
    }
  }
}

function strategic(planner: Planner): void {
  const { world, state } = planner;
  const data = AI_DATA[state.difficulty];
  // Missions script their own sides round the plain behaviour; the skirmish AI does more.
  const skirmish = world.mission === null;
  const units = planner.ownUnits();
  const types = planner.myTypes();
  const structures = planner.ownStructures();
  const pads = structures.filter((s) => planner.structureKind(s) === 'pad');
  const pad = pads[0];
  if (!pad) {
    return;
  }

  placeKits(planner);
  assignWorkers(planner);
  const intel = skirmish ? updateIntel(planner) : null;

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
  // Miners only fill crates at the deposit: without a Hauler no ore ever reaches the pad. The first
  // Hauler comes before another miner or a station, or the starting ore can go on a station and a
  // second miner and the side never earns a coin (missions start the AI with only a few hundred).
  const tugTypeEarly = types.find((t) => isTug(t));
  const haulersNow = units.filter((u) => isTug(planner.unitType(u))).length + (tugTypeEarly ? planner.queued(tugTypeEarly.id) : 0);
  const needHauler =
    tugTypeEarly !== undefined && haulersNow === 0 && units.some((u) => isMiner(planner.unitType(u)));
  if (needHauler && !minedOut) {
    planner.buyUnit(tugTypeEarly, 0);
  }
  const minersWanted = skirmish ? data.skirmishMiners + Math.max(0, pads.length - 1) * data.minersPerExtraPad : data.minersWanted;
  const miners = units.filter((u) => isMiner(planner.unitType(u))).length + (minerType ? planner.queued(minerType.id) : 0);
  if (minerType && miners < minersWanted && !minedOut && !needHauler) {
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
    !needHauler &&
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
  const tugsWanted = Math.min(skirmish ? 7 : 5, Math.max(1, minerCount) + (hasStation || hasKit ? 1 : 0));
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
  // Skirmish: an economy that has brought in nothing for a while (fields gone or out of reach)
  // won't build a bigger army either, so it plays its army like a broke side's, not sitting on it.
  const gathered = world.resources.find((r) => r.player === planner.player)?.oreGathered ?? 0;
  if (skirmish && (state.gathered === undefined || gathered > state.gathered)) {
    state.gathered = gathered;
    state.incomeTick = world.tick;
  }
  const stalled = skirmish && world.tick - (state.incomeTick ?? world.tick) > STALLED_INCOME_SEC * 20;
  const broke =
    (minedOut || stalled) && (!cheapest || !planner.canAfford(cheapest.oreCost, cheapest.metalCost, 0, false));
  // Skirmish: with no income left (mined out, or stalled) there is nothing to wait for: everything
  // that can fight goes in and stays in. Waiting until even the cheapest unit was out of reach let
  // two sides with a few coins each sit on their armies for the rest of the match.
  const allIn = broke || (skirmish && (minedOut || stalled));
  if (skirmish) {
    state.allIn = allIn;
  }
  let armyReserve = minedOut ? 0 : data.reserveOre;
  const desperate = minedOut || (!metalLeft && planner.canAfford(0, cheapestTankMetal, 0, false) === false);
  const fighters = units.filter((u) => isFighter(planner.unitType(u), desperate));
  const armyValue = fighters.reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
  const known = knownEnemyStructures(world, planner.player);
  // Skirmish: broke with nothing left to fight with, a side sells a building back for the ore to
  // field one more unit, rather than sitting out the rest of the match with an empty yard.
  if (skirmish && broke && fighters.length === 0 && cheapest) {
    const own = planner.ownStructures();
    if (!own.some((s) => s.work?.kind === 'dismantle')) {
      const pads = own.filter((s) => planner.structureKind(s) === 'pad');
      const order = ['lab', 'radar', 'airBase', 'metalStation'];
      const spare =
        order.map((kind) => own.find((s) => planner.structureKind(s) === kind && s.work === null)).find((s) => s) ??
        (pads.length > 1 ? pads.find((s) => s.work === null && s.id !== pads[0]?.id) : undefined);
      if (spare) {
        planner.commands.push({ kind: 'dismantle', structureId: spare.id });
      }
    }
  }

  // Scout until an enemy structure is known.
  const scoutType = types.filter((t) => t.role === 'scout').sort((a, b) => valueOf(a) - valueOf(b))[0];
  const scoutUnit = units.find((u) => planner.unitType(u)?.role === 'scout' && !(state.raidIds ?? []).includes(u.id));
  if (scoutUnit && known.length === 0) {
    state.scoutId = scoutUnit.id;
  } else if (!scoutUnit && known.length === 0 && scoutType && planner.queued(scoutType.id) === 0) {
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

  // Defend first: an enemy near our holdings gets every idle fighter (and those near home).
  const view = perceivedUnits(world, planner.player);
  const holdings = [...units.map((u) => ({ x: u.x, z: u.z })), ...structures.map((st) => ({ x: st.x, z: st.z }))];
  const threats = view.units
    .filter(
      (u) =>
        isHostile(world, planner.player, u.owner) &&
        holdings.some((h) => Math.hypot(h.x - u.x, h.z - u.z) < DEFEND_RADIUS) &&
        pads.some((p) => Math.hypot(p.x - u.x, p.z - u.z) < DEFEND_RADIUS * 2),
    )
    .sort((a, b) => Math.hypot(pad.x - a.x, pad.z - a.z) - Math.hypot(pad.x - b.x, pad.z - b.z) || a.id - b.id);
  // Easy defends in skirmish too (only missions keep a side that never does).
  const threat = data.defends || skirmish ? threats[0] : undefined;

  // Army, research and defences. Research needs no building: one step at a time once an army
  // exists. In skirmish the AI saves the ore for its next step rather than spending every coin on
  // tanks (it used to wait for a 240-ore surplus that never came, so it never researched at all).
  const sideRes = world.research.find((r) => r.player === planner.player);
  const researchIdle = !sideRes || (sideRes.active === null && sideRes.queue.length === 0);
  let metalFor = 0;
  if (skirmish) {
    const node = researchIdle && fighters.length >= data.researchAfterFighters ? nextResearch(planner, intel) : undefined;
    if (node && planner.metalLeft >= node.cost.metal) {
      if (planner.canAfford(node.cost.ore, node.cost.metal, 0, false)) {
        planner.commands.push({ kind: 'research', nodeId: node.id });
        planner.spend(node.cost.ore, node.cost.metal);
      } else if (!threat) {
        armyReserve = Math.max(armyReserve, node.cost.ore);
      }
    }
    const later = nextResearch(planner, intel);
    metalFor = later && !(researchIdle && node) ? later.cost.metal : 0;
  } else if (data.research && researchIdle && fighters.length >= 3) {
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
  const enemyAirSeen = view.units.some((u) => isHostile(world, planner.player, u.owner) && u.air !== null);
  const antiAir = turretTypes.find((t) => t.weapon?.targets?.includes('air'));
  const groundGun = turretTypes.find((t) => !t.weapon?.targets?.includes('air')) ?? turretTypes[0];
  const antiAirCount = ownTurrets.filter((s) => s.typeId === antiAir?.id).length;
  const turretType = enemyAirSeen && antiAir && antiAirCount * 2 <= turrets ? antiAir : groundGun;
  const turretQueued = turretTypes.some((t) => planner.queued(t.id) > 0);
  if (turretType && !hasKit && turrets < Math.floor(fighters.length / data.fightersPerTurret) && !turretQueued) {
    planner.buyStructure(turretType, armyReserve + 100);
  }

  // Expansion: a second landing pad out by a far ore field once the home fields run low or ore
  // piles up (more pads, more drops at once).
  const padType = planner.myStructureTypes().find((t) => t.kind === 'pad');
  if (
    skirmish &&
    padType &&
    data.expandAfterSec > 0 &&
    !minedOut &&
    !threat &&
    pads.length < data.maxPads &&
    world.tick >= data.expandAfterSec * 20 &&
    planner.queued(padType.id) === 0 &&
    !world.pendingKits.some((k) => k.owner === planner.player && k.structureTypeId === padType.id)
  ) {
    const homeOre = world.deposits
      .filter((d) => d.kind === 'ore' && pads.some((p) => Math.hypot(p.x - d.x, p.z - d.z) < 45))
      .reduce((sum, d) => sum + d.amount, 0);
    const field = expansionField(planner);
    if (field && (homeOre < 1500 || planner.oreLeft >= padType.cost.ore + 250)) {
      if (!planner.buyStructure(padType, data.reserveOre)) {
        // Save up for it rather than spending every coin on tanks.
        armyReserve = Math.max(armyReserve, padType.cost.ore + data.reserveOre);
      }
    }
  }

  // Skirmish: an airfield once Aviation is done and the army is big enough, saved up for like a pad.
  const airBaseType = planner.myStructureTypes().find((t) => t.kind === 'airBase');
  if (
    skirmish &&
    airBaseType &&
    data.airBaseAfterFighters > 0 &&
    !threat &&
    !minedOut &&
    !hasKit &&
    fighters.length >= data.airBaseAfterFighters &&
    !structures.some((st) => planner.structureKind(st) === 'airBase') &&
    planner.queued(airBaseType.id) === 0 &&
    isItemUnlocked(world, planner.player, airBaseType.id) &&
    !planner.buyStructure(airBaseType, data.reserveOre)
  ) {
    armyReserve = Math.max(armyReserve, airBaseType.cost.ore + data.reserveOre);
  }

  // Repair units ride with the army once Field Repair is done.
  const repairType = types.find((t) => t.repair !== null && t.repair !== undefined && isItemUnlocked(world, planner.player, t.id));
  const repairers = units.filter((u) => planner.unitType(u)?.repair);
  if (
    skirmish &&
    repairType &&
    repairers.length + planner.queued(repairType.id) < data.repairers &&
    fighters.length >= 5 + repairers.length * 4
  ) {
    planner.buyUnit(repairType, armyReserve);
  }

  // In skirmish aircraft are bought in the same mix as tanks (one at a time, while the airfields
  // have room); missions keep the plain behaviour, where airOps buys them.
  const queuedAir = types.filter((t) => isAircraft(t)).reduce((sum, t) => sum + planner.queued(t.id), 0);
  const airRoom = skirmish && data.airBaseAfterFighters > 0 && queuedAir === 0 && hasFreeAirSlot(world, planner.player);
  const combat = types
    .filter(
      (t) =>
        (isFighter(t, desperate) ||
          (airRoom && isAircraft(t) && (hitsGround(t) || (intel !== null && (intel[INTEL_CLASSES.indexOf('air')] ?? 0) > 0)))) &&
        (!skirmish || isItemUnlocked(world, planner.player, t.id)),
    )
    .sort((a, b) => a.id.localeCompare(b.id));
  if (combat.length > 0) {
    // Fewest of first (against what this side wants of each class in skirmish), each count scaled
    // by this side's liking for the type.
    const want = skirmish && intel ? mixWanted(planner, intel, data.counterWeight, airRoom) : null;
    const weight = (t: SimUnitType): number => {
      if (!want) {
        return 1;
      }
      const cls = unitClass(t);
      const sameClass = combat.filter((other) => unitClass(other) === cls).length;
      return Math.max(0.01, (cls ? want[cls] : 1) / Math.max(1, sameClass));
    };
    const order = combat
      .filter((t) => !want || weight(t) > 0.01 || desperate)
      .map((t) => ({ t, count: (units.filter((u) => u.typeId === t.id).length + planner.queued(t.id) + 0.5) / (mixWeight(state, t.id) * weight(t)) }))
      .sort((x, y) => x.count - y.count || x.t.id.localeCompare(y.t.id));
    // In skirmish the AI saves for the unit it wants next instead of filling up on whatever is
    // cheapest (a 300-ore heavy never came otherwise), unless it is under attack.
    const tries = skirmish && !threat && !desperate ? order.slice(0, 1) : order;
    for (const entry of tries) {
      if (planner.buyUnit(entry.t, armyReserve)) {
        break;
      }
    }
  }

  if (skirmish && data.upgrades && !threat) {
    buyUpgrades(planner, armyReserve + 100, metalFor);
  }

  airOps(planner, fighters.length, known, hasKit);
  if (skirmish) {
    raids(planner, pad, known);
  }
  const raidIds = state.raidIds ?? [];

  // Pull back a mauled attack group, or (smart retreat) one walking into a clearly stronger force.
  if (state.groupIds.length > 0) {
    const members = fighters.filter((u) => state.groupIds.includes(u.id));
    const alive = skirmish ? members : members.filter((u) => u.order.kind !== 'idle');
    const value = strength(planner, alive);
    const outmatched =
      skirmish && data.smartRetreat && alive.length > 0 && !allIn &&
      enemyStrengthNear(planner, centroid(alive), 26) > value * OUTMATCHED_RATIO;
    if (alive.length === 0) {
      state.groupIds = [];
      state.groupStartValue = 0;
    } else if ((!allIn && value < state.groupStartValue * (1 - data.retreatLossFraction)) || outmatched) {
      planner.commands.push({ kind: 'move', unitIds: alive.map((u) => u.id), ...homeSpot(world, pad) });
      state.groupIds = [];
      state.groupStartValue = 0;
      if (skirmish) {
        state.regroupUntil = world.tick + REGROUP_SEC * 20;
      }
    } else if (skirmish && alive.filter((u) => u.order.kind === 'idle').length * 2 >= alive.length) {
      // The group (most of it) reached its target and found nothing more there: on to the next known
      // building, or home to regroup when none is known. Waiting for every last member let one unit
      // still crawling about keep the rest parked in the open for the rest of the match.
      const next = attackTarget(planner, pad, known, alive);
      if (next.known) {
        orderAttack(planner, alive, next.target);
      } else {
        planner.commands.push({ kind: 'move', unitIds: alive.map((u) => u.id), ...homeSpot(world, pad) });
        state.groupIds = [];
        state.groupStartValue = 0;
      }
      return;
    }
  }

  // Repair units follow the army out (and wait at home otherwise).
  if (skirmish && repairers.length > 0) {
    const out = fighters.filter((u) => state.groupIds.includes(u.id));
    const at = out.length > 0 ? centroid(out) : homeSpot(world, pad);
    for (const mender of repairers) {
      if (Math.hypot(mender.x - at.x, mender.z - at.z) > 10 && mender.order.kind !== 'move') {
        planner.commands.push({ kind: 'move', unitIds: [mender.id], x: at.x, z: at.z });
      }
    }
  }

  // Defend, otherwise attack once the army is big enough.
  // Idle fighters at home (in skirmish a group member standing idle out in the field is the group's
  // business, above, not a fresh recruit).
  const idle = fighters.filter(
    (u) => u.order.kind === 'idle' && !raidIds.includes(u.id) && !(skirmish && state.groupIds.includes(u.id)),
  );
  if (threat) {
    const defenders = fighters.filter(
      (u) =>
        (u.order.kind === 'idle' || (u.order.kind === 'attackMove' && Math.hypot(u.x - pad.x, u.z - pad.z) < DEFEND_RADIUS * 2)) &&
        !(skirmish && state.groupIds.includes(u.id) && Math.hypot(u.x - pad.x, u.z - pad.z) > DEFEND_RADIUS * 2),
    );
    if (defenders.length > 0) {
      planner.commands.push({ kind: 'attackMove', unitIds: defenders.map((u) => u.id), x: threat.x, z: threat.z });
    }
    return;
  }
  const decay = Math.max(0.15, 1 - world.tick / (15 * 1200));
  const threshold = broke ? 0 : data.attackThresholdValue * decay * (state.attackScale ?? 1);
  const idleValue = idle.reduce((sum, u) => sum + valueOf(planner.unitType(u)), 0);
  if (skirmish) {
    if (idle.length === 0 || world.tick < (state.regroupUntil ?? 0) || (world.tick < data.firstAttackSec * 20 && !allIn)) {
      return;
    }
    const minutes = world.tick / 1200;
    const wave = allIn
      ? 0
      : data.skirmishAttackValue * Math.min(SKIRMISH_WAVE_MAX, 1 + SKIRMISH_WAVE_GROWTH * minutes) * (state.attackScale ?? 1);
    // A sharp side also waits until it is about as strong as the army it has seen.
    // (Not quite the whole of it: two sharp sides that each waited to match the other never moved.)
    const seenArmy = data.smartRetreat && intel ? enemyArmyEstimate(intel) * 0.75 : 0;
    const groupOut = state.groupIds.length > 0;
    // Fresh units join a group already out once there are a few of them (never one at a time);
    // a new attack waits for the whole wave.
    // Late on, a side that has seen only a scrap of an army goes for it rather than waiting for a
    // full wave (High Table once stalled with six tanks at home against a base with no units).
    const weakFoe = minutes >= 10 && intel !== null && idleValue >= Math.max(300, enemyArmyEstimate(intel) * 1.5);
    if (!weakFoe && (groupOut ? idleValue < wave * 0.35 : idleValue < Math.max(wave, Math.min(seenArmy, wave * 1.5)))) {
      return;
    }
    const outside = fighters.filter((u) => state.groupIds.includes(u.id));
    // Fresh units join the group by heading for its target (not its centre, which once parked a
    // group that kept walking to its own middle).
    const goal = state.lastPads[0];
    const pick =
      groupOut && outside.length > 0
        ? { target: goal ? { x: goal.x, z: goal.z } : centroid(outside), known: true }
        : attackTarget(planner, pad, known, idle);
    orderAttack(planner, idle, pick.target, pick.known && !groupOut);
    if (state.attackScale !== undefined) {
      state.attackScale = drawAttackScale(planner.roll(), state.attackScaleRange);
    }
    const group = [...outside, ...idle.filter((u) => !outside.includes(u))];
    state.groupIds = group.map((u) => u.id);
    state.groupStartValue = strength(planner, group);
    return;
  }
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

// Where the skirmish army goes next: an enemy building it knows of (production and economy
// first, towers last), or else the next corner of the map to look in.
function attackTarget(
  planner: Planner,
  pad: StructureState,
  known: ReadonlyArray<{ x: number; z: number; kind: string; id: number }>,
  group: readonly UnitState[],
): { target: { x: number; z: number }; known: boolean } {
  const { world, state } = planner;
  const rank = (kind: string): number => (kind === 'pad' || kind === 'metalStation' || kind === 'radar' || kind === 'airBase' ? 0 : 1);
  const from = group.length > 0 ? centroid(group) : pad;
  const best = Math.min(...known.map((k) => rank(k.kind)));
  const pick = planner.pick(comparable(known.filter((k) => rank(k.kind) === best), from));
  if (pick) {
    state.lastPads = [{ x: pick.x, z: pick.z }];
    return { target: { x: pick.x, z: pick.z }, known: true };
  }
  const points = waypoints(world, pad);
  const target = points[state.waypoint % points.length] ?? { x: 0, z: 0 };
  state.waypoint += 1;
  return { target, known: false };
}

// Sends a group at a target: round a flank when the route allows, with artillery stopping short
// to shell from behind the tanks.
function orderAttack(planner: Planner, group: readonly UnitState[], target: { x: number; z: number }, flank = true): void {
  const { world } = planner;
  const guns = group.filter((u) => unitClass(planner.unitType(u)) === 'artillery');
  const rest = group.filter((u) => !guns.includes(u));
  const via = flank && rest.length > 0 ? flankPoint(planner, rest, target) : null;
  if (rest.length > 0) {
    const ids = rest.map((u) => u.id);
    if (via) {
      planner.commands.push({ kind: 'attackMove', unitIds: ids, x: via.x, z: via.z });
      planner.commands.push({ kind: 'attackMove', unitIds: ids, x: target.x, z: target.z, queue: true });
    } else {
      planner.commands.push({ kind: 'attackMove', unitIds: ids, x: target.x, z: target.z });
    }
  }
  if (guns.length > 0) {
    const from = centroid(guns);
    const dx = target.x - from.x;
    const dz = target.z - from.z;
    const distance = Math.max(1, Math.hypot(dx, dz));
    const back = Math.min(ARTILLERY_STANDOFF, distance);
    const stop = clampToMap(world.map, target.x - (dx / distance) * back, target.z - (dz / distance) * back, UNIT_RADIUS * 4);
    planner.commands.push({ kind: 'attackMove', unitIds: guns.map((u) => u.id), x: stop.x, z: stop.z });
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
  const data = AI_DATA[state.difficulty];
  const view = perceivedUnits(world, planner.player);
  const enemies = view.units.filter((u) => isHostile(world, planner.player, u.owner));
  const repairer = planner.ownUnits().find((u) => planner.unitType(u)?.repair);
  const pad = planner.ownStructures().find((s) => planner.structureKind(s) === 'pad');
  const skirmish = world.mission === null;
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
    // Skirmish: a badly hurt unit out in the field limps home (to the repair unit's side when it
    // has one, above) and leaves the attack group, rather than fighting to the last hit point.
    if (
      skirmish &&
      data.woundedRetreat &&
      !state.allIn &&
      !repairer &&
      pad &&
      unit.hp < type.hp * RETREAT_HP_FRACTION &&
      unit.order.kind !== 'move' &&
      Math.hypot(unit.x - pad.x, unit.z - pad.z) > DEFEND_RADIUS
    ) {
      planner.commands.push({ kind: 'move', unitIds: [unit.id], ...homeSpot(world, pad) });
      state.groupIds = state.groupIds.filter((id) => id !== unit.id);
      continue;
    }
    // A defender that locked onto a raider stops chasing once it is well away from home: a fast
    // scout would otherwise lead it all the way into the enemy's base. The attack group (and our
    // own raiders) may chase.
    if (
      unit.order.kind === 'attack' &&
      pad &&
      !state.groupIds.includes(unit.id) &&
      !(state.raidIds ?? []).includes(unit.id) &&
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
    // Weakest first; in skirmish, weakest for its price (artillery, missile tanks and miners
    // before a fresh heavy tank).
    const priority = (e: UnitState): number => (skirmish ? e.hp / Math.max(50, valueOf(world.unitTypes.get(e.typeId))) : e.hp);
    const inRange = hittable
      .filter((e) => Math.hypot(e.x - unit.x, e.z - unit.z) <= range)
      .sort((a, b) => priority(a) - priority(b) || a.id - b.id)[0];
    if (inRange && data.focusFire) {
      planner.commands.push({ kind: 'attack', unitIds: [unit.id], targetId: inRange.id });
    }
  }
}

// One AI decision step for one side. Reads only the perception API and its own side's state and
// returns commands; the caller applies them through the normal command channel.
export function thinkAi(world: WorldState, input: AiState): { commands: Command[]; state: AiState } {
  const memory = input as BrainState;
  const state: BrainState = {
    ...memory,
    groupIds: [...input.groupIds],
    lastPads: input.lastPads.map((p) => ({ ...p })),
    ...(memory.intel ? { intel: [...memory.intel] } : {}),
    ...(memory.raidIds ? { raidIds: [...memory.raidIds] } : {}),
  };
  const planner = new Planner(world, state);
  const data = AI_DATA[state.difficulty];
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
