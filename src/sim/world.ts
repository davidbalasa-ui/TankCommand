import { Rng } from './rng';
import type { Command } from './commands';
import { SIM_TICK_HZ } from './constants';
import {
  clampToMap,
  generateMap,
  NO_FEATURES,
  type MapFeatures,
  heightAt,
  isBlockedAt,
  lineOfSightClear,
} from './map';
import { computePath, followPath, queuedLegs, routeThroughLegs, unitMap } from './motion';
import { separateUnits } from './avoidance';
import { obstacleMap, pushHullsOutOfStructures, pushOutOfObstacles } from './obstacles';
import {
  afterPlayerOrder,
  applyAirCommand,
  assignHome,
  freeFlight,
  isAirborne,
  unitTargetKind,
  updateAir,
  weaponCanHit,
} from './air';
import { findPath } from './pathfinding';
import {
  ATTACK_MOVE_ENGAGE_FACTOR,
  ATTACK_REPATH_TICKS,
  FIRE_MOVE_SPEED_MAX,
  FORMATION_SPACING,
  MAX_AIM_ERROR,
  MAX_REPLANS,
  MOVE_EPS,
  MUZZLE_HEIGHT,
  PROJECTILE_RANGE_OVERSHOOT,
  PROJECTILE_TTL,
  STOP_DISTANCE,
  STUCK_TICKS,
  TARGET_HEIGHT,
  TURRET_ALIGN_TOLERANCE_DEG,
  TURRET_RETURN_DELAY_SEC,
  UNIT_RADIUS,
  WRECK_TTL_SEC,
} from './tuning';
import {
  addAlert,
  applyAssignCommand,
  applyHaulCommand,
  applyMineCommand,
  applySalvageCommand,
  cloneDeposit,
  ensureSideStats,
  updateAlerts,
  updateMetalStations,
} from './economy';
import {
  applyBuyCommand,
  applyCancelCommand,
  applyPlaceKitCommand,
  setOutcome,
  updateDropQueues,
} from './drops';
import { updateMatchResult } from './match';
import { cloneMission, updateMission, type MissionState } from './triggers';
import { canPerceiveUnit, canSeePoint, updateVision } from './vision';
import {
  buildRelations,
  defaultSide,
  isAllied,
  isHostile,
  provoke,
  setRelation,
  touchProvocation,
  updateDiplomacy,
} from './diplomacy';
import {
  applyCancelResearchCommand,
  applyResearchCommand,
  loadResearchSides,
  updateResearch,
} from './research';
import { applyUpgradeCommand, unitArmor, structureArmor } from './upgrades';
import { burstSize, tickReload, afterShot, damageAfterArmor, isArcingWeapon, isLastShotOfBurst } from './weaponCycle';
import { resolveRepairCommand, updateRepair } from './repair';
import {
  applyDeployCommand,
  applyDismantleCommand,
  applyPackCommand,
  collectRubble,
  updateDeploys,
  updateRubble,
  updateStructureWork,
  updateTurrets,
} from './structures';
import { pauseWorkerJob, spillCargo, updateWorkers } from './workers';
import { updatePadClearing } from './pad';
import { addStructure, addUnit } from './spawn';
import { deployTypeOf, nearestFreeSpot, setDeployTarget, updateAutoDeploy } from './unpack';
import type {
  CommandOutcome,
  DepositDef,
  DepositState,
  DropBeamState,
  DropOrder,
  FactionAssignment,
  LooseCanister,
  Order,
  PendingKit,
  PlayerId,
  Point,
  ProjectileState,
  ResearchNode,
  ResearchSideState,
  SideState,
  RelationState,
  VisionSideState,
  AiState,
  DiplomacyRelation,
  RubbleState,
  SideStats,
  SimAlert,
  SimStructureType,
  SimUnitType,
  StartResources,
  StartStructure,
  StartUnit,
  Stance,
  StructureState,
  UnitState,
  WeaponStats,
  WorldResult,
  WorldState,
  WreckState,
} from './types';

const DT = 1 / SIM_TICK_HZ;
const DEG_TO_RAD = Math.PI / 180;
const TURRET_RETURN_TICKS = Math.round(TURRET_RETURN_DELAY_SEC * SIM_TICK_HZ);

/** Veterancy: kills needed for rank 1, 2 and 3. */
export const VETERAN_KILLS: readonly number[] = [2, 5, 9];
/** Per rank: reload this much shorter, and aim error this much smaller. */
const VETERAN_RELOAD_BONUS = 0.06;
const VETERAN_AIM_BONUS = 0.2;
/** A gun fixed to the hull (aircraft) fires when the nose is this close to the target's bearing. */
const HULL_GUN_ALIGN_DEG = 12;
/** Strafing: aircraft fly their attack runs at this share of top speed. */
const AIR_RUN_SPEED = 0.8;
/** An "under fire" alert covers this radius: no second one for the same side inside it while it lasts. */
const UNDER_FIRE_ALERT_RADIUS = 25;

export function rankForKills(kills: number): number {
  let rank = 0;
  for (const need of VETERAN_KILLS) {
    if (kills >= need) {
      rank += 1;
    }
  }
  return rank;
}

export interface CreateWorldOptions {
  unitTypes?: ReadonlyMap<string, SimUnitType>;
  structureTypes?: ReadonlyMap<string, SimStructureType>;
  researchTree?: ReadonlyMap<string, ResearchNode>;
  mapFeatures?: MapFeatures;
  mission?: MissionState | null;
  startUnits?: StartUnit[];
  startStructures?: StartStructure[];
  deposits?: DepositDef[];
  factions?: FactionAssignment[];
  fog?: boolean;
  sides?: SideState[];
  relations?: Array<{ a: PlayerId; b: PlayerId; relation: DiplomacyRelation }>;
  startResources?: StartResources[];
  size?: number;
  cellSize?: number;
  /**
   * Seed for the map's terrain noise and prop scatter. Defaults to the world seed. Missions pin it
   * so every attempt plays on the same ground while the world seed (combat, AI) changes.
   */
  mapSeed?: number;
}

interface TargetRef {
  id: number;
  x: number;
  z: number;
  kind: 'unit' | 'structure';
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function angleDiff(a: number, b: number): number {
  let diff = a - b;
  while (diff > Math.PI) {
    diff -= Math.PI * 2;
  }
  while (diff < -Math.PI) {
    diff += Math.PI * 2;
  }
  return diff;
}

function rotateTowards(current: number, target: number, maxStep: number): number {
  const diff = angleDiff(target, current);
  if (Math.abs(diff) <= maxStep) {
    return target;
  }
  return current + Math.sign(diff) * maxStep;
}

function approach(current: number, target: number, step: number): number {
  if (current < target) {
    return Math.min(target, current + step);
  }
  return Math.max(target, current - step);
}

function cloneOrder(order: Order): Order {
  if (order.kind === 'move') {
    return { ...order };
  }
  if (order.kind === 'attackMove') {
    return { ...order };
  }
  if (order.kind === 'attack') {
    return { ...order };
  }
  return { kind: 'idle' };
}

function normalizeStance(stance: Stance | undefined): Stance {
  return stance === 'hold' ? 'hold' : 'free';
}

function cloneStructure(structure: StructureState): StructureState {
  return {
    ...structure,
    upgrades: [...structure.upgrades],
    work: structure.work ? { ...structure.work } : null,
  };
}

function cloneResearchSide(side: ResearchSideState): ResearchSideState {
  return { ...side, done: [...side.done], active: side.active ? { ...side.active } : null, queue: [...side.queue] };
}

function cloneVision(item: VisionSideState): VisionSideState {
  return {
    ...item,
    visibleUnits: [...item.visibleUnits],
    contacts: item.contacts.map((c) => ({ ...c })),
    ghosts: item.ghosts.map((g) => ({ ...g })),
  };
}

function cloneWorld(world: WorldState): WorldState {
  return {
    ...world,
    players: [...world.players],
    factions: world.factions.map((entry) => ({ ...entry })),
    sides: world.sides.map((side) => ({ ...side })),
    relations: world.relations.map((item) => ({ ...item })),
    rubble: world.rubble.map((item) => ({ ...item })),
    research: world.research.map(cloneResearchSide),
    mission: world.mission ? cloneMission(world.mission) : null,
    vision: world.vision.map(cloneVision),
    aiStates: world.aiStates.map((item) => ({ ...item, groupIds: [...item.groupIds], lastPads: item.lastPads.map((p) => ({ ...p })) })),
    units: world.units.map((unit) => ({
      ...unit,
      order: cloneOrder(unit.order),
      path: unit.path.map((point) => ({ ...point })),
      ...(unit.legs ? { legs: unit.legs.map((point) => ({ ...point })) } : {}),
      job: unit.job ? { ...unit.job } : null,
      upgrades: [...unit.upgrades],
      transform: unit.transform ? { ...unit.transform } : null,
      deployTarget: unit.deployTarget ? { ...unit.deployTarget } : null,
      air: unit.air ? { ...unit.air, patrol: unit.air.patrol ? { ...unit.air.patrol } : null } : null,
    })),
    structures: world.structures.map(cloneStructure),
    deposits: world.deposits.map(cloneDeposit),
    pendingKits: world.pendingKits.map((kit) => ({ ...kit })),
    dropQueue: world.dropQueue.map((order) => ({ ...order })),
    dropBeams: world.dropBeams.map((beam) => ({ ...beam })),
    alerts: world.alerts.map((alert) => ({ ...alert })),
    resources: world.resources.map((stats) => ({ ...stats })),
    projectiles: world.projectiles.map((projectile) => ({ ...projectile })),
    wrecks: world.wrecks.map((wreck) => ({ ...wreck })),
    canisters: world.canisters.map((item) => ({ ...item })),
    lastCommandOutcome: world.lastCommandOutcome ? { ...world.lastCommandOutcome } : null,
    result: world.result ? { winner: world.result.winner } : null,
  };
}

export function formationOffsets(count: number): Point[] {
  const points: Point[] = [];
  if (count <= 0) {
    return points;
  }
  points.push({ x: 0, z: 0 });
  let index = 1;
  while (points.length < count) {
    const angle = index * 2.399963229728653;
    const radius = FORMATION_SPACING * Math.sqrt(index);
    points.push({ x: Math.cos(angle) * radius, z: Math.sin(angle) * radius });
    index += 1;
  }
  return points;
}

export function defaultStartUnits(): StartUnit[] {
  const playerOne = formationOffsets(4).map((offset) => ({
    owner: 1,
    typeId: 'unit.human.light_tank',
    x: -50 + offset.x,
    z: -50 + offset.z,
    heading: Math.PI / 4,
  }));
  const playerTwoHeading = Math.atan2(-100, -100);
  const playerTwo = formationOffsets(4).map((offset) => ({
    owner: 2,
    typeId: 'unit.human.light_tank',
    x: 50 + offset.x,
    z: 50 + offset.z,
    heading: playerTwoHeading,
  }));
  return [...playerOne, ...playerTwo];
}

export function createWorld(seed: number, options: CreateWorldOptions = {}): WorldState {
  const unitTypes = options.unitTypes ?? new Map<string, SimUnitType>();
  const structureTypes = options.structureTypes ?? new Map<string, SimStructureType>();
  const mapFeatures = options.mapFeatures ?? NO_FEATURES;
  const map = generateMap(options.mapSeed ?? seed, options.size, options.cellSize, mapFeatures);
  const rng = new Rng(seed);
  const deposits: DepositState[] = (options.deposits ?? []).map((def, index) => ({
    id: index + 1,
    kind: def.kind,
    x: def.x,
    z: def.z,
    amount: def.amount,
    maxAmount: def.amount,
  }));
  const world: WorldState = {
    tick: 0,
    seed,
    rngState: rng.getState(),
    counter: 0,
    nextId: 1,
    players: [],
    factions: (options.factions ?? []).map((entry) => ({ ...entry })),
    fogEnabled: options.fog ?? true,
    aiStates: [],
    vision: [],
    sides: [],
    relations: [],
    map,
    mapFeatures,
    unitTypes,
    structureTypes,
    researchTree: options.researchTree ?? new Map<string, ResearchNode>(),
    units: [],
    structures: [],
    deposits,
    pendingKits: [],
    dropQueue: [],
    dropBeams: [],
    alerts: [],
    resources: (options.startResources ?? []).map((entry) => ({
      player: entry.player,
      ore: entry.ore,
      metal: entry.metal,
      oreGathered: 0,
      metalGathered: 0,
      unitsBuilt: 0,
      unitsLost: 0,
    })),
    projectiles: [],
    wrecks: [],
    canisters: [],
    rubble: [],
    research: [],
    lastCommandOutcome: null,
    result: null,
    mission: options.mission ? cloneMission(options.mission) : null,
  };

  const starts =
    options.startUnits ??
    (unitTypes.size > 0 && structureTypes.size === 0 ? defaultStartUnits() : []);
  for (const start of starts) {
    addUnit(world, start);
  }
  for (const start of options.startStructures ?? []) {
    addStructure(world, start);
  }
  for (const unit of world.units) {
    assignHome(world, unit);
  }
  for (const faction of world.factions) {
    ensureSideStats(world, faction.player);
  }
  const owners = new Set<PlayerId>();
  for (const unit of world.units) {
    owners.add(unit.owner);
  }
  for (const structure of world.structures) {
    owners.add(structure.owner);
  }
  for (const faction of world.factions) {
    owners.add(faction.player);
  }
  for (const side of options.sides ?? []) {
    owners.add(side.player);
  }
  world.players = [...owners].sort((a, b) => a - b);
  const given = new Map((options.sides ?? []).map((side) => [side.player, side]));
  world.sides = world.players.map((player) => ({ ...(given.get(player) ?? defaultSide(player)) }));
  buildRelations(world, options.relations ?? []);
  updateVision(world, true);
  return world;
}

function ownedUnits(world: WorldState, issuer: PlayerId, ids: readonly number[]): UnitState[] {
  const set = new Set(ids);
  return world.units.filter(
    (unit) => set.has(unit.id) && unit.owner === issuer && unit.hp > 0,
  );
}


type MoveOrderKind = 'move' | 'attackMove';

function adoptPath(unit: UnitState, path: Point[], queue: boolean, kind: MoveOrderKind): void {
  unit.path = path;
  const final = path[path.length - 1];
  if (!final) {
    unit.order = { kind: 'idle' };
    unit.speed = 0;
    return;
  }
  unit.order =
    kind === 'move'
      ? { kind: 'move', x: final.x, z: final.z, queue }
      : { kind: 'attackMove', x: final.x, z: final.z, queue };
}

function planMove(
  world: WorldState,
  unit: UnitState,
  goalX: number,
  goalZ: number,
  queue: boolean,
  kind: MoveOrderKind,
): void {
  unit.stance = 'free';

  if (queue) {
    const tail = unit.path.length > 0 ? unit.path[unit.path.length - 1] : undefined;
    const pending =
      unit.order.kind === 'move' || unit.order.kind === 'attackMove'
        ? { x: unit.order.x, z: unit.order.z }
        : undefined;
    const anchor = tail ?? pending;
    if (anchor) {
      // Where the order so far ends becomes a leg end the unit must drive through before this one.
      const legs = pending ? [...queuedLegs(unit), { x: anchor.x, z: anchor.z }] : [];
      const appended = findPath(unitMap(world, unit), anchor.x, anchor.z, goalX, goalZ) ?? [
        { x: goalX, z: goalZ },
      ];
      const combined = [...unit.path, ...appended];
      const final = combined[combined.length - 1];
      if (final) {
        unit.path = combined;
        unit.legs = legs;
        unit.order =
          kind === 'move'
            ? { kind: 'move', x: final.x, z: final.z, queue: true }
            : { kind: 'attackMove', x: final.x, z: final.z, queue: true };
        unit.replans = 0;
        unit.stuckTicks = 0;
        return;
      }
    }
  }

  unit.legs = [];
  const path = computePath(world, unit, goalX, goalZ);
  if (!path) {
    unit.path = [];
    unit.order = { kind: 'idle' };
    unit.speed = 0;
    unit.stuckTicks = 0;
    unit.replans = 0;
    return;
  }
  adoptPath(unit, path, false, kind);
  unit.replans = 0;
  unit.stuckTicks = 0;
}

function applyMoveCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'move' }>,
): void {
  const units = ownedUnits(world, command.issuer, command.unitIds);
  if (units.length === 0) {
    return;
  }
  const clamped = clampToMap(world.map, command.x, command.z, UNIT_RADIUS);
  const offsets = formationOffsets(units.length);
  for (let i = 0; i < units.length; i += 1) {
    const unit = units[i];
    const offset = offsets[i];
    if (!unit || !offset) {
      continue;
    }
    const goal = clampToMap(
      world.map,
      clamped.x + offset.x,
      clamped.z + offset.z,
      UNIT_RADIUS,
    );
    const deployType = command.queue ? null : deployTypeOf(world, unit);
    if (deployType) {
      // A packed structure vehicle sent somewhere unpacks there (the nearest free spot to it).
      const spot = nearestFreeSpot(world, unit, deployType, goal.x, goal.z);
      if (spot) {
        setDeployTarget(unit, spot.x, spot.z);
        continue;
      }
    }
    unit.deployTarget = null;
    pauseWorkerJob(unit);
    planMove(world, unit, goal.x, goal.z, command.queue ?? false, 'move');
  }
}

function applyAttackMoveCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'attackMove' }>,
): void {
  const units = ownedUnits(world, command.issuer, command.unitIds);
  if (units.length === 0) {
    return;
  }
  const clamped = clampToMap(world.map, command.x, command.z, UNIT_RADIUS);
  const offsets = formationOffsets(units.length);
  for (let i = 0; i < units.length; i += 1) {
    const unit = units[i];
    const offset = offsets[i];
    if (!unit || !offset) {
      continue;
    }
    const goal = clampToMap(
      world.map,
      clamped.x + offset.x,
      clamped.z + offset.z,
      UNIT_RADIUS,
    );
    pauseWorkerJob(unit);
    planMove(world, unit, goal.x, goal.z, command.queue ?? false, 'attackMove');
  }
}

/** Shortest patrol leg (m). */
const PATROL_MIN_LEG = 6;

/** Patrol between where each unit is now and the tapped point (in formation), attack-moving. */
function applyPatrolCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'patrol' }>,
): void {
  const units = ownedUnits(world, command.issuer, command.unitIds).filter((unit) => {
    const type = world.unitTypes.get(unit.typeId);
    return !unit.air && type !== undefined && !type.workerKind && !type.deploysTo && type.weapon !== null;
  });
  if (units.length === 0) {
    return;
  }
  const clamped = clampToMap(world.map, command.x, command.z, UNIT_RADIUS);
  const offsets = formationOffsets(units.length);
  for (let i = 0; i < units.length; i += 1) {
    const unit = units[i];
    const offset = offsets[i];
    if (!unit || !offset) {
      continue;
    }
    const goal = clampToMap(world.map, clamped.x + offset.x, clamped.z + offset.z, UNIT_RADIUS);
    unit.deployTarget = null;
    // Too short a beat to be worth turning round on: just go there.
    unit.patrol =
      Math.hypot(goal.x - unit.x, goal.z - unit.z) < PATROL_MIN_LEG
        ? null
        : { ax: unit.x, az: unit.z, bx: goal.x, bz: goal.z, toB: true, fails: 0 };
    planMove(world, unit, goal.x, goal.z, false, 'attackMove');
  }
}

/** A patrolling unit that has reached one end (or lost its route) turns round for the other. */
function updatePatrol(world: WorldState, unit: UnitState): void {
  const patrol = unit.patrol;
  if (!patrol || unit.order.kind !== 'idle') {
    return;
  }
  const toB = !patrol.toB;
  const x = toB ? patrol.bx : patrol.ax;
  const z = toB ? patrol.bz : patrol.az;
  planMove(world, unit, x, z, false, 'attackMove');
  const failed = unit.order.kind === 'idle';
  const fails = failed ? patrol.fails + 1 : 0;
  unit.patrol = fails >= 3 ? null : { ...patrol, toB, fails };
}

function applyAttackCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'attack' }>,
): void {
  const targetUnit = world.units.find((other) => other.id === command.targetId && other.hp > 0);
  const targetStructure = targetUnit
    ? undefined
    : world.structures.find((structure) => structure.id === command.targetId && structure.hp > 0);
  const targetKind = targetUnit ? unitTargetKind(targetUnit) : targetStructure ? 'structure' : null;
  if (targetKind === null) {
    // The target is already gone: nobody takes the order (it would leave them with nothing to do).
    setOutcome(world, command.tick, 'attack', false, 'targetGone');
    return;
  }
  let refused = 0;
  let taken = 0;
  for (const unit of ownedUnits(world, command.issuer, command.unitIds)) {
    // Units that can't hurt the target (unarmed workers, ground guns against an aircraft in
    // flight) don't take the order: they keep their job or order instead of chasing it uselessly.
    const weapon = world.unitTypes.get(unit.typeId)?.weapon;
    if (!weapon || weapon.damage <= 0 || !weaponCanHit(weapon, targetKind)) {
      refused += 1;
      continue;
    }
    taken += 1;
    unit.stance = 'free';
    // The same order again (a second tap to confirm) changes nothing: the unit keeps driving.
    if (unit.order.kind === 'attack' && unit.order.targetId === command.targetId) {
      continue;
    }
    // A new target re-plans the route but keeps the unit's speed, as a move order does, so a
    // tank already rolling doesn't lurch to a stop.
    unit.order = { kind: 'attack', targetId: command.targetId };
    unit.path = [];
    unit.replans = 0;
    unit.stuckTicks = 0;
    unit.attackRepathTick = 0;
  }
  if (taken === 0 && refused > 0) {
    setOutcome(world, command.tick, 'attack', false, 'cannotHit');
  }
}

function applyHoldCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'hold' }>,
): void {
  for (const unit of ownedUnits(world, command.issuer, command.unitIds)) {
    pauseWorkerJob(unit);
    unit.stance = 'hold';
    unit.deployTarget = null;
    unit.order = { kind: 'idle' };
    unit.path = [];
    unit.speed = 0;
    unit.replans = 0;
    unit.stuckTicks = 0;
  }
}

function applyStopCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'stop' }>,
): void {
  for (const unit of ownedUnits(world, command.issuer, command.unitIds)) {
    pauseWorkerJob(unit);
    unit.stance = 'free';
    unit.deployTarget = null;
    unit.order = { kind: 'idle' };
    unit.path = [];
    unit.speed = 0;
    unit.replans = 0;
    unit.stuckTicks = 0;
  }
}

function canStand(world: WorldState, x: number, z: number): boolean {
  const half = world.map.size / 2;
  if (x < -half + UNIT_RADIUS || x > half - UNIT_RADIUS) {
    return false;
  }
  if (z < -half + UNIT_RADIUS || z > half - UNIT_RADIUS) {
    return false;
  }
  // Separation never shoves a unit into a building.
  return !isBlockedAt(obstacleMap(world, 'tracked', false), x, z);
}

function unitLineOfSightAt(world: WorldState, unit: UnitState, x: number, z: number): boolean {
  return lineOfSightClear(
    world.map,
    unit.x,
    unit.z,
    heightAt(world.map, unit.x, unit.z) + MUZZLE_HEIGHT,
    x,
    z,
    heightAt(world.map, x, z) + TARGET_HEIGHT,
  );
}

/**
 * A clear line to fire along. Indirect-fire weapons (artillery shells) lob over ridges, so they
 * need none: only that their side can see the target.
 */
function hasFiringLine(world: WorldState, unit: UnitState, weapon: WeaponStats | null, x: number, z: number): boolean {
  return (weapon !== null && isArcingWeapon(weapon.kind)) || unitLineOfSightAt(world, unit, x, z);
}

function selectTarget(
  world: WorldState,
  unit: UnitState,
  type: SimUnitType,
): TargetRef | null {
  if (unit.order.kind === 'attack') {
    const id = unit.order.targetId;
    const foundUnit = world.units.find(
      (other) => other.id === id && other.hp > 0 && !isAllied(world, unit.owner, other.owner),
    );
    if (foundUnit) {
      return { id: foundUnit.id, x: foundUnit.x, z: foundUnit.z, kind: 'unit' };
    }
    const foundStructure = world.structures.find(
      (structure) => structure.id === id && structure.hp > 0 && !isAllied(world, unit.owner, structure.owner),
    );
    if (foundStructure) {
      return {
        id: foundStructure.id,
        x: foundStructure.x,
        z: foundStructure.z,
        kind: 'structure',
      };
    }
    // The ordered target is gone: the order is over (updateOrderPath turns it idle). It never
    // turns into a hunt for whatever enemy is nearest anywhere on the map.
    return null;
  }

  const range =
    unit.order.kind === 'attackMove'
      ? type.sightRange * ATTACK_MOVE_ENGAGE_FACTOR
      : type.weapon?.range ?? type.sightRange;
  let best: TargetRef | null = null;
  let bestDistance = Number.POSITIVE_INFINITY;
  for (const other of world.units) {
    if (other.hp <= 0 || !isHostile(world, unit.owner, other.owner)) {
      continue;
    }
    if (type.weapon && !weaponCanHit(type.weapon, unitTargetKind(other))) {
      continue;
    }
    const distance = Math.hypot(other.x - unit.x, other.z - unit.z);
    // Fog and stealth count: only what the side can see is shot at.
    if (distance <= range && distance < bestDistance && canPerceiveUnit(world, unit.owner, other)) {
      best = { id: other.id, x: other.x, z: other.z, kind: 'unit' };
      bestDistance = distance;
    }
  }
  if (best || (type.weapon && !weaponCanHit(type.weapon, 'structure'))) {
    return best;
  }
  // No enemy unit in reach: hostile structures are fair game (see decisions.md, structure targets).
  for (const structure of world.structures) {
    if (structure.hp <= 0 || !isHostile(world, unit.owner, structure.owner)) {
      continue;
    }
    const distance = Math.hypot(structure.x - unit.x, structure.z - unit.z);
    if (distance <= range && distance < bestDistance && canSeePoint(world, unit.owner, structure.x, structure.z)) {
      best = { id: structure.id, x: structure.x, z: structure.z, kind: 'structure' };
      bestDistance = distance;
    }
  }
  return best;
}

// An ordered target can stop being one the weapon can reach (an aircraft hit on the ground takes
// off): the unit follows the order but never fires. Orders it could never carry out are refused
// in applyAttackCommand.
function canHitTarget(world: WorldState, weapon: WeaponStats, target: TargetRef): boolean {
  if (target.kind === 'structure') {
    return weaponCanHit(weapon, 'structure');
  }
  const unit = world.units.find((other) => other.id === target.id);
  return unit !== undefined && weaponCanHit(weapon, unitTargetKind(unit));
}

function isHoldingFirePosition(
  world: WorldState,
  unit: UnitState,
  type: SimUnitType,
  target: TargetRef | null,
): boolean {
  if (unit.order.kind !== 'attack' && unit.order.kind !== 'attackMove') {
    return false;
  }
  const weapon = type.weapon;
  if (!weapon || !target) {
    return false;
  }
  if (isAirborne(unit)) {
    // Aircraft keep flying their passes: that is fighting, not being stuck.
    return true;
  }
  const distance = Math.hypot(target.x - unit.x, target.z - unit.z);
  return distance <= weapon.range && hasFiringLine(world, unit, weapon, target.x, target.z);
}

function fireProjectile(
  world: WorldState,
  shooter: { owner: PlayerId; x: number; z: number; id?: number; burstLeft?: number; rank?: number },
  targetX: number,
  targetZ: number,
  weapon: WeaponStats,
  rng: Rng,
  targetStructureId?: number,
): void {
  const startY = heightAt(world.map, shooter.x, shooter.z) + MUZZLE_HEIGHT;
  const targetY = heightAt(world.map, targetX, targetZ) + TARGET_HEIGHT;
  const dx = targetX - shooter.x;
  const dz = targetZ - shooter.z;
  const distance = Math.hypot(dx, dz);
  if (distance < 0.001) {
    return;
  }
  const baseAngle = Math.atan2(dz, dx);
  // Veterans aim a little truer.
  const steady = 1 - VETERAN_AIM_BONUS * Math.min(3, shooter.rank ?? 0);
  const error = (1 - weapon.accuracy) * MAX_AIM_ERROR * steady * (rng.next() * 2 - 1);
  const angle = baseAngle + error;
  const travelTime = distance / weapon.projectileSpeed;

  const projectile: ProjectileState = {
    id: world.nextId,
    owner: shooter.owner,
    x: shooter.x,
    y: startY,
    z: shooter.z,
    vx: Math.cos(angle) * weapon.projectileSpeed,
    vy: (targetY - startY) / travelTime,
    vz: Math.sin(angle) * weapon.projectileSpeed,
    damage: weapon.damage,
    // A miss doesn't fly on for the full TTL: an indirect shell bursts on the aimed point, a
    // direct shot a little past its weapon's range (one tick added so it gets all the way there).
    ttl: Math.min(
      PROJECTILE_TTL,
      (isArcingWeapon(weapon.kind) ? distance : Math.max(distance, weapon.range) * PROJECTILE_RANGE_OVERSHOOT) /
        weapon.projectileSpeed +
        DT,
    ),
    splashRadius: weapon.splashRadius,
  };
  if (targetStructureId !== undefined) {
    projectile.targetStructureId = targetStructureId;
  }
  if (weapon.kind !== undefined) {
    projectile.kind = weapon.kind;
  }
  const burst = burstSize(weapon);
  if (burst > 1) {
    const left = shooter.burstLeft ?? 0;
    projectile.burstShot = left > 0 ? burst - left : 0;
  }
  if (shooter.id !== undefined) {
    projectile.shooterId = shooter.id;
    projectile.aimDistance = distance;
  }
  world.projectiles.push(projectile);
  world.nextId += 1;
}

function closestPointT(
  ax: number,
  ay: number,
  az: number,
  bx: number,
  by: number,
  bz: number,
  px: number,
  py: number,
  pz: number,
): number {
  const dx = bx - ax;
  const dy = by - ay;
  const dz = bz - az;
  const lengthSq = dx * dx + dy * dy + dz * dz;
  if (lengthSq <= 0.000001) {
    return 0;
  }
  const t = ((px - ax) * dx + (py - ay) * dy + (pz - az) * dz) / lengthSq;
  return Math.min(1, Math.max(0, t));
}

function structureRadius(world: WorldState, type: SimStructureType): number {
  return (
    (Math.max(type.footprint.cellsX, type.footprint.cellsZ) * world.map.cellSize) / 2
  );
}

/** A kill goes on the shooter's record (veterancy). Turrets and dead shooters keep none. */
function creditKill(world: WorldState, shooterId: number | undefined): void {
  if (shooterId === undefined) {
    return;
  }
  const shooter = world.units.find((unit) => unit.id === shooterId);
  if (!shooter) {
    return;
  }
  shooter.kills = (shooter.kills ?? 0) + 1;
  shooter.rank = rankForKills(shooter.kills);
}

/** Tell the side it is being hit here, once per area while the alert lasts. */
function raiseUnderFire(world: WorldState, owner: PlayerId, x: number, z: number): void {
  for (const alert of world.alerts) {
    if (
      alert.kind === 'underAttack' &&
      alert.owner === owner &&
      Math.hypot(alert.x - x, alert.z - z) <= UNDER_FIRE_ALERT_RADIUS
    ) {
      return;
    }
  }
  addAlert(world, 'underAttack', owner, x, z);
}

function applySplash(
  world: WorldState,
  x: number,
  y: number,
  z: number,
  projectile: ProjectileState,
  directUnitId?: number,
  directStructureId?: number,
): void {
  const radius = Math.max(0.001, projectile.splashRadius);
  for (const unit of world.units) {
    if (unit.hp <= 0 || isAllied(world, projectile.owner, unit.owner)) {
      continue;
    }
    const unitY = heightAt(world.map, unit.x, unit.z) + TARGET_HEIGHT;
    const distance = Math.hypot(unit.x - x, unitY - y, unit.z - z);
    if (unit.id === directUnitId || distance <= radius + UNIT_RADIUS) {
      const type = world.unitTypes.get(unit.typeId);
      const armor = unitArmor(unit, type);
      const damage = damageAfterArmor(projectile.damage, armor);
      unit.hp = Math.max(0, unit.hp - damage);
      if (projectile.shooterId !== undefined) {
        unit.lastAttackerId = projectile.shooterId;
        unit.lastHitTick = world.tick;
      }
      raiseUnderFire(world, unit.owner, unit.x, unit.z);
      if (unit.hp <= 0) {
        creditKill(world, projectile.shooterId);
      }
      provoke(world, unit.owner, projectile.owner);
      touchProvocation(world, unit.owner, projectile.owner);
    }
  }
  // A shot fired at a unit must not splash a structure: the pad that sits next
  // to the target unit would otherwise eat every shot aimed at that unit and
  // the unit could never be damaged at all (see ProjectileState.targetStructureId).
  if (projectile.targetStructureId === undefined) {
    return;
  }
  for (const structure of world.structures) {
    if (structure.hp <= 0 || isAllied(world, projectile.owner, structure.owner)) {
      continue;
    }
    const type = world.structureTypes.get(structure.typeId);
    if (!type) {
      continue;
    }
    const structY = heightAt(world.map, structure.x, structure.z) + TARGET_HEIGHT;
    const structureHitRadius = structureRadius(world, type);
    const distance = Math.hypot(structure.x - x, structY - y, structure.z - z);
    if (structure.id === directStructureId || distance <= radius + structureHitRadius) {
      const damage = damageAfterArmor(projectile.damage, structureArmor(structure.upgrades, type));
      structure.hp = Math.max(0, structure.hp - damage);
      raiseUnderFire(world, structure.owner, structure.x, structure.z);
      if (structure.hp <= 0) {
        creditKill(world, projectile.shooterId);
      }
      provoke(world, structure.owner, projectile.owner);
      touchProvocation(world, structure.owner, projectile.owner);
    }
  }
}

function updateProjectiles(world: WorldState): void {
  const remaining: ProjectileState[] = [];
  for (const projectile of world.projectiles) {
    projectile.ttl -= DT;
    if (projectile.ttl <= 0) {
      applySplash(world, projectile.x, projectile.y, projectile.z, projectile);
      continue;
    }

    const ox = projectile.x;
    const oy = projectile.y;
    const oz = projectile.z;
    const nx = projectile.x + projectile.vx * DT;
    const ny = projectile.y + projectile.vy * DT;
    const nz = projectile.z + projectile.vz * DT;

    let hitUnit: UnitState | null = null;
    let hitStructure: StructureState | null = null;
    let hitT = Number.POSITIVE_INFINITY;
    // An indirect-fire shell arcs over ridges and anything in between: it bursts on the aimed point
    // when its time is up (the ttl check above), so in flight it hits nothing.
    if (isArcingWeapon(projectile.kind)) {
      projectile.x = nx;
      projectile.y = ny;
      projectile.z = nz;
      remaining.push(projectile);
      continue;
    }
    for (const unit of world.units) {
      if (unit.hp <= 0 || isAllied(world, projectile.owner, unit.owner)) {
        continue;
      }
      // A shot at a building flies under aircraft passing overhead.
      if (projectile.targetStructureId !== undefined && isAirborne(unit)) {
        continue;
      }
      const unitY = heightAt(world.map, unit.x, unit.z) + TARGET_HEIGHT;
      const t = closestPointT(ox, oy, oz, nx, ny, nz, unit.x, unitY, unit.z);
      const px = ox + (nx - ox) * t;
      const py = oy + (ny - oy) * t;
      const pz = oz + (nz - oz) * t;
      const distance = Math.hypot(px - unit.x, py - unitY, pz - unit.z);
      if (distance <= (world.unitTypes.get(unit.typeId)?.radius ?? UNIT_RADIUS) && t < hitT) {
        hitT = t;
        hitUnit = unit;
        hitStructure = null;
      }
    }
    if (projectile.targetStructureId !== undefined) {
      for (const structure of world.structures) {
        if (structure.hp <= 0 || isAllied(world, projectile.owner, structure.owner)) {
          continue;
        }
        const type = world.structureTypes.get(structure.typeId);
        if (!type) {
          continue;
        }
        const structY = heightAt(world.map, structure.x, structure.z) + TARGET_HEIGHT;
        const structRadius = structureRadius(world, type);
        const t = closestPointT(ox, oy, oz, nx, ny, nz, structure.x, structY, structure.z);
        const px = ox + (nx - ox) * t;
        const py = oy + (ny - oy) * t;
        const pz = oz + (nz - oz) * t;
        const distance = Math.hypot(px - structure.x, py - structY, pz - structure.z);
        if (distance <= structRadius && t < hitT) {
          hitT = t;
          hitUnit = null;
          hitStructure = structure;
        }
      }
    }

    if (hitUnit) {
      const hx = ox + (nx - ox) * hitT;
      const hy = oy + (ny - oy) * hitT;
      const hz = oz + (nz - oz) * hitT;
      applySplash(world, hx, hy, hz, projectile, hitUnit.id);
      continue;
    }
    if (hitStructure) {
      const hx = ox + (nx - ox) * hitT;
      const hy = oy + (ny - oy) * hitT;
      const hz = oz + (nz - oz) * hitT;
      applySplash(world, hx, hy, hz, projectile, undefined, hitStructure.id);
      continue;
    }

    const half = world.map.size / 2;
    const outside = nx < -half || nx > half || nz < -half || nz > half;
    if (outside || ny <= heightAt(world.map, nx, nz)) {
      applySplash(world, nx, ny, nz, projectile);
      continue;
    }

    projectile.x = nx;
    projectile.y = ny;
    projectile.z = nz;
    remaining.push(projectile);
  }
  world.projectiles = remaining;
}

/**
 * An aircraft's attack run: it flies at the target nose first (its gun is fixed to the hull),
 * passes over it, flies on until it has room, then turns round for the next pass.
 */
function flyAttackRun(world: WorldState, unit: UnitState, type: SimUnitType, target: TargetRef): void {
  const air = unit.air;
  if (!air) {
    return;
  }
  const range = type.weapon?.range ?? 6;
  const close = Math.min(4, range * 0.5);
  const distance = Math.hypot(target.x - unit.x, target.z - unit.z);
  if (air.runOut) {
    if (distance >= Math.max(close + 3, range * 0.8)) {
      air.runOut = false;
    }
  } else if (distance <= close) {
    air.runOut = true;
  }
  if (!air.runOut) {
    const bearing = Math.atan2(target.z - unit.z, target.x - unit.x);
    unit.heading = rotateTowards(unit.heading, bearing, type.turnDegPerSec * DEG_TO_RAD * DT);
  }
  unit.path = [];
  unit.speed = approach(unit.speed, type.topSpeed * AIR_RUN_SPEED, type.accel * DT);
  const nextX = unit.x + Math.cos(unit.heading) * unit.speed * DT;
  const nextZ = unit.z + Math.sin(unit.heading) * unit.speed * DT;
  const clamped = clampToMap(world.map, nextX, nextZ, UNIT_RADIUS);
  if (clamped.x !== nextX || clamped.z !== nextZ) {
    // At the map edge: turn back now.
    air.runOut = false;
  }
  unit.x = clamped.x;
  unit.z = clamped.z;
}

function updateOrderPath(
  world: WorldState,
  unit: UnitState,
  type: SimUnitType,
  target: TargetRef | null,
): void {
  if (unit.stance === 'hold') {
    unit.path = [];
    unit.speed = approach(unit.speed, 0, type.accel * DT);
    return;
  }

  // Aircraft with something to shoot (an ordered target, or one met on an attack-move or while
  // idle) fly strafing passes at it instead of hovering in place.
  if (target && isAirborne(unit) && type.weapon && unit.order.kind !== 'move') {
    flyAttackRun(world, unit, type, target);
    return;
  }

  if (unit.order.kind === 'move') {
    if (queuedLegs(unit).length === 0 && Math.hypot(unit.order.x - unit.x, unit.order.z - unit.z) <= STOP_DISTANCE) {
      unit.order = { kind: 'idle' };
      unit.path = [];
      unit.speed = 0;
      return;
    }
    if (unit.path.length === 0) {
      const path = routeThroughLegs(world, unit, unit.order.x, unit.order.z);
      if (!path) {
        unit.order = { kind: 'idle' };
        unit.speed = 0;
        return;
      }
      adoptPath(unit, path, unit.order.queue, 'move');
    }
    if (unit.order.kind === 'move') {
      followPath(world, unit, type, { x: unit.order.x, z: unit.order.z });
    }
    return;
  }

  if (unit.order.kind === 'attackMove') {
    const weapon = type.weapon;
    const distance = target ? Math.hypot(target.x - unit.x, target.z - unit.z) : 0;
    const inRange =
      target !== null &&
      weapon !== null &&
      distance <= weapon.range &&
      hasFiringLine(world, unit, weapon, target.x, target.z);
    if (inRange) {
      unit.path = [];
      unit.speed = approach(unit.speed, 0, type.accel * DT);
      return;
    }

    if (queuedLegs(unit).length === 0 && Math.hypot(unit.order.x - unit.x, unit.order.z - unit.z) <= STOP_DISTANCE) {
      unit.order = { kind: 'idle' };
      unit.path = [];
      unit.speed = 0;
      return;
    }

    if (unit.path.length === 0) {
      const path = routeThroughLegs(world, unit, unit.order.x, unit.order.z);
      if (!path) {
        unit.order = { kind: 'idle' };
        unit.speed = 0;
        return;
      }
      adoptPath(unit, path, unit.order.queue, 'attackMove');
    }
    if (unit.order.kind === 'attackMove') {
      followPath(world, unit, type, { x: unit.order.x, z: unit.order.z });
    }
    return;
  }

  if (unit.order.kind === 'attack') {
    if (!target) {
      unit.order = { kind: 'idle' };
      unit.path = [];
      unit.speed = 0;
      return;
    }
    const weapon = type.weapon;
    const distance = Math.hypot(target.x - unit.x, target.z - unit.z);
    const inRange = weapon ? distance <= weapon.range : false;
    const los = weapon ? hasFiringLine(world, unit, weapon, target.x, target.z) : false;
    if (inRange && los) {
      unit.path = [];
      unit.speed = approach(unit.speed, 0, type.accel * DT);
      return;
    }
    if (unit.attackRepathTick <= 0 || unit.path.length === 0) {
      const path = computePath(world, unit, target.x, target.z);
      unit.path = path ?? [];
      unit.attackRepathTick = ATTACK_REPATH_TICKS;
    }
    unit.attackRepathTick -= 1;
    followPath(world, unit, type, { x: target.x, z: target.z });
    return;
  }

  unit.speed = approach(unit.speed, 0, type.accel * DT);
}

function updateStuckUnits(world: WorldState, startPositions: ReadonlyMap<number, Point>): void {
  for (const unit of world.units) {
    if (unit.hp <= 0) {
      continue;
    }
    const start = startPositions.get(unit.id);
    if (!start) {
      continue;
    }
    if (
      unit.order.kind !== 'move' &&
      unit.order.kind !== 'attackMove' &&
      unit.order.kind !== 'attack'
    ) {
      unit.stuckTicks = 0;
      unit.replans = 0;
      unit.yieldTicks = 0;
      continue;
    }

    const type = world.unitTypes.get(unit.typeId);
    if (type) {
      const target = selectTarget(world, unit, type);
      if (isHoldingFirePosition(world, unit, type, target)) {
        unit.stuckTicks = 0;
        unit.replans = 0;
        continue;
      }
    }

    const moved = Math.hypot(unit.x - start.x, unit.z - start.z);
    // Waiting its turn at a narrow spot is not being stuck.
    if ((unit.yieldTicks ?? 0) > 0) {
      unit.stuckTicks = 0;
      continue;
    }
    if (moved < MOVE_EPS) {
      unit.stuckTicks += 1;
    } else {
      unit.stuckTicks = 0;
    }
    if (unit.stuckTicks < STUCK_TICKS) {
      continue;
    }

    unit.stuckTicks = 0;
    unit.replans += 1;
    unit.speed = 0;
    if (unit.replans >= MAX_REPLANS) {
      unit.order = { kind: 'idle' };
      unit.path = [];
      continue;
    }

    if (unit.order.kind === 'move') {
      const path = routeThroughLegs(world, unit, unit.order.x, unit.order.z);
      unit.path = path ?? [];
      const end = path && path.length > 0 ? path[path.length - 1] : undefined;
      if (end) {
        unit.order = { kind: 'move', x: end.x, z: end.z, queue: unit.order.queue };
      }
      continue;
    }

    if (unit.order.kind === 'attackMove') {
      const path = routeThroughLegs(world, unit, unit.order.x, unit.order.z);
      unit.path = path ?? [];
      const end = path && path.length > 0 ? path[path.length - 1] : undefined;
      if (end) {
        unit.order = { kind: 'attackMove', x: end.x, z: end.z, queue: unit.order.queue };
      }
      continue;
    }

    const liveTarget = type ? selectTarget(world, unit, type) : null;
    if (liveTarget) {
      unit.path = computePath(world, unit, liveTarget.x, liveTarget.z) ?? [];
    } else {
      unit.order = { kind: 'idle' };
      unit.path = [];
    }
  }
}

/**
 * An ordered target that has slipped out of sight (into fog, or a stealthed unit): the unit drives
 * on to where it was seen last, fighting what it meets. A target that is gone ends the order.
 */
function loseSightOfOrderedTarget(world: WorldState, unit: UnitState): void {
  if (unit.order.kind !== 'attack') {
    return;
  }
  const id = unit.order.targetId;
  const other = world.units.find((item) => item.id === id && item.hp > 0);
  if (!other || canPerceiveUnit(world, unit.owner, other)) {
    return;
  }
  unit.order = { kind: 'attackMove', x: other.x, z: other.z, queue: false };
  unit.path = [];
  unit.legs = [];
}

/**
 * An idle unit just hit by something it can't reach from where it stands (artillery, a turret,
 * a sniper out in the fog) goes after it, attack-moving to where the shot came from.
 */
function retaliate(world: WorldState, unit: UnitState, type: SimUnitType): void {
  const weapon = type.weapon;
  if (
    !weapon ||
    weapon.damage <= 0 ||
    unit.order.kind !== 'idle' ||
    unit.stance !== 'free' ||
    unit.lastAttackerId === undefined ||
    unit.lastHitTick === undefined ||
    world.tick - unit.lastHitTick > 2 ||
    unit.deployTarget ||
    unit.job
  ) {
    return;
  }
  const id = unit.lastAttackerId;
  const attackerUnit = world.units.find((item) => item.id === id && item.hp > 0);
  const attackerStructure = attackerUnit ? undefined : world.structures.find((item) => item.id === id && item.hp > 0);
  const attacker = attackerUnit ?? attackerStructure;
  if (!attacker || !isHostile(world, unit.owner, attacker.owner)) {
    return;
  }
  if (!weaponCanHit(weapon, attackerUnit ? unitTargetKind(attackerUnit) : 'structure')) {
    return;
  }
  const distance = Math.hypot(attacker.x - unit.x, attacker.z - unit.z);
  const visible = attackerUnit
    ? canPerceiveUnit(world, unit.owner, attackerUnit)
    : canSeePoint(world, unit.owner, attacker.x, attacker.z);
  if (distance <= weapon.range && visible) {
    return; // it can answer from here
  }
  planMove(world, unit, attacker.x, attacker.z, false, 'attackMove');
}

function updateUnits(world: WorldState, rng: Rng): void {
  const startPositions = new Map<number, Point>();
  for (const unit of world.units) {
    startPositions.set(unit.id, { x: unit.x, z: unit.z });
  }

  for (const unit of world.units) {
    if (unit.hp <= 0) {
      continue;
    }
    const type = world.unitTypes.get(unit.typeId);
    if (!type) {
      unit.speed = 0;
      continue;
    }

    // A worker with a job owns its speed, heading and path through
    // `updateWorkers`; the military tick must not touch it. Otherwise
    // `updateOrderPath` runs the idle deceleration on the same `unit.speed` the
    // worker step just raised, and the worker never crawls faster than one
    // `accel * DT` step per tick.
    if (unit.job && !unit.job.paused) {
      continue;
    }
    // Deploying units stand still and can't fire; updateDeploys finishes the job.
    if (unit.transform) {
      unit.speed = 0;
      continue;
    }
    // Aircraft on the ground (parked or rearming) neither move nor shoot.
    if (unit.air && !isAirborne(unit)) {
      unit.speed = 0;
      continue;
    }

    unit.reloadLeft = tickReload(unit.reloadLeft);
    loseSightOfOrderedTarget(world, unit);
    retaliate(world, unit, type);
    const target = selectTarget(world, unit, type);
    // A gun with no turret (aircraft) points where the hull points.
    const hullGun = type.turretTurnDegPerSec <= 0;

    if (hullGun) {
      if (target && !isAirborne(unit) && unit.speed <= FIRE_MOVE_SPEED_MAX) {
        const bearing = Math.atan2(target.z - unit.z, target.x - unit.x);
        unit.heading = rotateTowards(unit.heading, bearing, type.turnDegPerSec * DEG_TO_RAD * DT);
      }
      unit.turretHeading = unit.heading;
    } else if (target) {
      const bearing = Math.atan2(target.z - unit.z, target.x - unit.x);
      unit.turretHeading = rotateTowards(
        unit.turretHeading,
        bearing,
        type.turretTurnDegPerSec * DEG_TO_RAD * DT,
      );
      unit.turretIdleTicks = 0;
    } else if (type.turretTurnDegPerSec > 0) {
      // After a few quiet seconds the turret swings back to the front, so a tank doesn't drive
      // around with its gun pointing sideways long after a fight.
      const idle = Math.min(TURRET_RETURN_TICKS, (unit.turretIdleTicks ?? 0) + 1);
      unit.turretIdleTicks = idle;
      if (idle >= TURRET_RETURN_TICKS) {
        unit.turretHeading = rotateTowards(
          unit.turretHeading,
          unit.heading,
          type.turretTurnDegPerSec * DEG_TO_RAD * DT,
        );
      }
    }

    updateOrderPath(world, unit, type, target);
    updatePatrol(world, unit);
    if (hullGun) {
      unit.turretHeading = unit.heading;
    }

    const free = unit.air !== null && freeFlight(world, unit);
    if (target && type.weapon && unit.reloadLeft <= 0 && (!unit.air || unit.air.ammo > 0 || free)) {
      const weapon = type.weapon;
      const distance = Math.hypot(target.x - unit.x, target.z - unit.z);
      const bearing = Math.atan2(target.z - unit.z, target.x - unit.x);
      const tolerance = hullGun ? HULL_GUN_ALIGN_DEG : TURRET_ALIGN_TOLERANCE_DEG;
      const aligned =
        Math.abs(angleDiff(unit.turretHeading, bearing)) <=
        tolerance * DEG_TO_RAD + 0.000001;
      // Aircraft always fire on the move: that is what an attack run is.
      const canFire =
        canHitTarget(world, weapon, target) &&
        aligned &&
        distance <= weapon.range &&
        (type.fireOnMove || isAirborne(unit) || unit.speed <= FIRE_MOVE_SPEED_MAX) &&
        hasFiringLine(world, unit, weapon, target.x, target.z);
      if (canFire) {
        fireProjectile(
          world,
          unit,
          target.x,
          target.z,
          weapon,
          rng,
          target.kind === 'structure' ? target.id : undefined,
        );
        // Aircraft spend one ammo per attack run: the burst's last shot uses it.
        if (unit.air && !free && isLastShotOfBurst(unit, weapon)) {
          unit.air.ammo -= 1;
        }
        afterShot(unit, weapon, unit.upgrades.includes('fireRate'));
        if ((unit.burstLeft ?? 0) === 0 && (unit.rank ?? 0) > 0) {
          // Veterans reload a little faster (the pause between bursts only).
          unit.reloadLeft *= 1 - VETERAN_RELOAD_BONUS * Math.min(3, unit.rank ?? 0);
        }
      }
    }
  }

  separateUnits(world, (x, z) => canStand(world, x, z));
  pushOutOfObstacles(world);
  pushHullsOutOfStructures(world);
  updateStuckUnits(world, startPositions);
}

function cleanupDead(world: WorldState): void {
  const dead = world.units.filter((unit) => unit.hp <= 0);
  for (const unit of dead) {
    world.wrecks.push({ x: unit.x, z: unit.z, ttl: WRECK_TTL_SEC });
    spillCargo(world, unit);
    const stats = ensureSideStats(world, unit.owner);
    stats.unitsLost += 1;
  }
  world.units = world.units.filter((unit) => unit.hp > 0);
  world.structures = world.structures.filter((structure) => structure.hp > 0);
}

function updateWrecks(world: WorldState): void {
  for (const wreck of world.wrecks) {
    wreck.ttl -= DT;
  }
  world.wrecks = world.wrecks.filter((wreck) => wreck.ttl > 0);
  for (const canister of world.canisters) {
    canister.ttl -= DT;
  }
  world.canisters = world.canisters.filter((canister) => canister.ttl > 0 && canister.amount > 1e-6);
}

function updateDropBeams(world: WorldState): void {
  for (const beam of world.dropBeams) {
    beam.ttl -= DT;
  }
  world.dropBeams = world.dropBeams.filter((beam) => beam.ttl > 0);
}

export function step(world: WorldState, commands: readonly Command[]): WorldState {
  const next = cloneWorld(world);
  const nextTick = next.tick + 1;
  const rng = new Rng(next.seed);
  rng.setState(next.rngState);

  if (!world.result) {
    for (const command of commands) {
      if (command.tick !== nextTick) {
        continue;
      }
      // Any other order to a unit ends its patrol.
      if (command.kind !== 'patrol' && 'unitIds' in command) {
        for (const unit of ownedUnits(next, command.issuer, command.unitIds)) {
          unit.patrol = null;
        }
      }
      switch (command.kind) {
        case 'debug.addCounter':
          next.counter += command.amount;
          break;
        case 'move':
          applyMoveCommand(next, command);
          break;
        case 'attackMove':
          applyAttackMoveCommand(next, command);
          break;
        case 'patrol':
          applyPatrolCommand(next, command);
          break;
        case 'attack':
          applyAttackCommand(next, command);
          break;
        case 'hold':
          applyHoldCommand(next, command);
          break;
        case 'stop':
          applyStopCommand(next, command);
          break;
        case 'buy':
          applyBuyCommand(next, command);
          break;
        case 'cancel':
          applyCancelCommand(next, command);
          break;
        case 'placeKit':
          applyPlaceKitCommand(next, command);
          break;
        case 'mine':
          applyMineCommand(next, command);
          break;
        case 'assign':
          applyAssignCommand(next, command);
          break;
        case 'haul':
          applyHaulCommand(next, command);
          break;
        case 'salvage':
          applySalvageCommand(next, command);
          break;
        case 'diplomacy.set':
          setRelation(next, command.a, command.b, command.relation, command.oneWay === true);
          break;
        case 'pack':
          applyPackCommand(next, command);
          break;
        case 'deploy':
          applyDeployCommand(next, command);
          break;
        case 'dismantle':
          applyDismantleCommand(next, command);
          break;
        case 'research':
          applyResearchCommand(next, command);
          break;
        case 'cancelResearch':
          applyCancelResearchCommand(next, command);
          break;
        case 'upgrade':
          applyUpgradeCommand(next, command);
          break;
        case 'repair': {
          const resolved = resolveRepairCommand(next, command);
          if (resolved) {
            applyMoveCommand(next, {
              kind: 'move',
              tick: command.tick,
              issuer: command.issuer,
              unitIds: resolved.unitIds,
              x: resolved.x,
              z: resolved.z,
            });
          }
          break;
        }
        case 'air':
          applyAirCommand(next, command);
          break;
        case 'noop':
          break;
      }
      if (
        command.kind === 'move' ||
        command.kind === 'attackMove' ||
        command.kind === 'attack' ||
        command.kind === 'patrol' ||
        command.kind === 'stop' ||
        command.kind === 'hold'
      ) {
        afterPlayerOrder(next, ownedUnits(next, command.issuer, command.unitIds));
      }
    }
  }

  updateUnits(next, rng);
  updateAir(next);
  updateTurrets(next, rng, (shooter, x, z, weapon, shotRng, structureId) => {
    fireProjectile(next, shooter, x, z, weapon, shotRng, structureId);
  });
  updateStructureWork(next);
  updateAutoDeploy(next);
  updateDeploys(next);
  updateDiplomacy(next);
  updateRepair(next);
  updateResearch(next);
  updateWorkers(next);
  updatePadClearing(next, DT);
  updateMetalStations(next);
  updateDropQueues(next);
  updateProjectiles(next);
  collectRubble(next);
  cleanupDead(next);
  updateWrecks(next);
  updateRubble(next);
  updateDropBeams(next);
  updateAlerts(next);
  if (next.mission) {
    updateMission(next, {
      attackMove: (target, side, unitIds, x, z) => {
        applyAttackMoveCommand(target, { kind: 'attackMove', tick: target.tick + 1, issuer: side, unitIds, x, z });
        // Mission aircraft waiting on the ground take off for it.
        afterPlayerOrder(target, ownedUnits(target, side, unitIds));
      },
    });
  } else {
    updateMatchResult(next);
  }

  next.tick = nextTick;
  updateVision(next);
  next.rngState = rng.getState();
  next.counter += rng.int(0, 3);
  return next;
}

export function snapshot(world: WorldState): Readonly<WorldState> {
  return Object.freeze({ ...world });
}

export function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJson(item)).join(',')}]`;
  }
  if (value !== null && typeof value === 'object') {
    const record = value as Record<string, unknown>;
    // Keys holding `undefined` are skipped, the same as JSON does, so a save/load round trip
    // (which drops them) keeps the hash.
    const keys = Object.keys(record)
      .filter((key) => record[key] !== undefined)
      .sort();
    return `{${keys
      .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`)
      .join(',')}}`;
  }
  return JSON.stringify(value) ?? 'null';
}

export function fnv1aHex(input: string): string {
  let hash = 0x811c9dc5;
  for (let i = 0; i < input.length; i += 1) {
    hash ^= input.charCodeAt(i) & 0xff;
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash.toString(16).padStart(8, '0');
}

export function hashWorld(world: WorldState): string {
  return fnv1aHex(
    canonicalJson({
      tick: world.tick,
      seed: world.seed,
      rngState: world.rngState,
      counter: world.counter,
      nextId: world.nextId,
      players: world.players,
      factions: world.factions,
      sides: world.sides,
      relations: world.relations,
      fogEnabled: world.fogEnabled,
      vision: world.vision,
      mapFeatures: world.mapFeatures,
      aiStates: world.aiStates,
      units: world.units.map((unit) => ({
        id: unit.id,
        owner: unit.owner,
        typeId: unit.typeId,
        x: unit.x,
        z: unit.z,
        heading: unit.heading,
        turretHeading: unit.turretHeading,
        hp: unit.hp,
        order: unit.order,
        stance: unit.stance,
        path: unit.path,
        ...(unit.legs && unit.legs.length > 0 ? { legs: unit.legs } : {}),
        reloadLeft: unit.reloadLeft,
        ...(unit.burstLeft !== undefined ? { burstLeft: unit.burstLeft } : {}),
        stuckTicks: unit.stuckTicks,
        yieldTicks: unit.yieldTicks ?? 0,
        ...(unit.turretIdleTicks ? { turretIdleTicks: unit.turretIdleTicks } : {}),
        speed: unit.speed,
        replans: unit.replans,
        attackRepathTick: unit.attackRepathTick,
        job: unit.job,
        upgrades: unit.upgrades,
        transform: unit.transform,
        deployTarget: unit.deployTarget ?? null,
        ...(unit.patrol ? { patrol: unit.patrol } : {}),
        air: unit.air,
        ...(unit.kills ? { kills: unit.kills, rank: unit.rank ?? 0 } : {}),
        ...(unit.lastAttackerId !== undefined ? { lastAttackerId: unit.lastAttackerId, lastHitTick: unit.lastHitTick } : {}),
      })),
      structures: world.structures,
      deposits: world.deposits,
      pendingKits: world.pendingKits,
      dropQueue: world.dropQueue,
      dropBeams: world.dropBeams,
      alerts: world.alerts,
      resources: world.resources,
      projectiles: world.projectiles,
      wrecks: world.wrecks,
      canisters: world.canisters,
      rubble: world.rubble,
      research: world.research,
      lastCommandOutcome: world.lastCommandOutcome,
      result: world.result,
      mission: world.mission,
    }),
  );
}

export function worldToPayload(world: WorldState): unknown {
  const unitTypes = [...world.unitTypes.entries()]
    .map(([id, type]) => ({ id, type }))
    .sort((a, b) => a.id.localeCompare(b.id));
  const structureTypes = [...world.structureTypes.entries()]
    .map(([id, type]) => ({ id, type }))
    .sort((a, b) => a.id.localeCompare(b.id));
  return {
    tick: world.tick,
    seed: world.seed,
    rngState: world.rngState,
    counter: world.counter,
    nextId: world.nextId,
    players: [...world.players],
    factions: world.factions.map((entry) => ({ ...entry })),
    sides: world.sides.map((side) => ({ ...side })),
    relations: world.relations.map((item) => ({ ...item })),
    mission: world.mission ? cloneMission(world.mission) : null,
    mapSpec: { size: world.map.size, cellSize: world.map.cellSize, seed: world.map.seed, features: world.mapFeatures },
    fogEnabled: world.fogEnabled,
    vision: world.vision.map(cloneVision),
    aiStates: world.aiStates.map((item) => ({ ...item, groupIds: [...item.groupIds], lastPads: item.lastPads.map((p) => ({ ...p })) })),
    units: world.units.map((unit) => ({
      ...unit,
      order: cloneOrder(unit.order),
      path: unit.path.map((point) => ({ ...point })),
      ...(unit.legs ? { legs: unit.legs.map((point) => ({ ...point })) } : {}),
      job: unit.job ? { ...unit.job } : null,
      upgrades: [...unit.upgrades],
      transform: unit.transform ? { ...unit.transform } : null,
      deployTarget: unit.deployTarget ? { ...unit.deployTarget } : null,
      air: unit.air ? { ...unit.air, patrol: unit.air.patrol ? { ...unit.air.patrol } : null } : null,
    })),
    structures: world.structures.map(cloneStructure),
    deposits: world.deposits.map(cloneDeposit),
    pendingKits: world.pendingKits.map((kit) => ({ ...kit })),
    dropQueue: world.dropQueue.map((order) => ({ ...order })),
    dropBeams: world.dropBeams.map((beam) => ({ ...beam })),
    alerts: world.alerts.map((alert) => ({ ...alert })),
    resources: world.resources.map((stats) => ({ ...stats })),
    projectiles: world.projectiles.map((projectile) => ({ ...projectile })),
    wrecks: world.wrecks.map((wreck) => ({ ...wreck })),
    canisters: world.canisters.map((item) => ({ ...item })),
    rubble: world.rubble.map((item) => ({ ...item })),
    research: world.research.map(cloneResearchSide),
    lastCommandOutcome: world.lastCommandOutcome ? { ...world.lastCommandOutcome } : null,
    result: world.result ? { winner: world.result.winner } : null,
    unitTypes,
    structureTypes,
    researchTree: [...world.researchTree.values()].sort((a, b) => a.id.localeCompare(b.id)),
  };
}

export function payloadToWorld(input: unknown): WorldState | null {
  if (!isRecord(input)) {
    return null;
  }
  const tick = input.tick;
  const seed = input.seed;
  const rngState = input.rngState;
  const counter = input.counter;
  const nextId = input.nextId;
  if (
    typeof tick !== 'number' ||
    !Number.isInteger(tick) ||
    typeof seed !== 'number' ||
    !Number.isFinite(seed) ||
    typeof rngState !== 'number' ||
    !Number.isFinite(rngState) ||
    typeof counter !== 'number' ||
    !Number.isFinite(counter) ||
    typeof nextId !== 'number' ||
    !Number.isInteger(nextId)
  ) {
    return null;
  }

  let mission: MissionState | null = null;
  if (isRecord(input.mission)) {
    const m = input.mission;
    if (!Array.isArray(m.fired) || !Array.isArray(m.objectives) || !Array.isArray(m.messages) || !Array.isArray(m.reveals) || !isRecord(m.tags) || !isRecord(m.def)) {
      return null;
    }
    mission = cloneMission(input.mission as unknown as MissionState);
  }
  const spec = isRecord(input.mapSpec) ? input.mapSpec : null;
  const mapFeatures: MapFeatures =
    spec && isRecord(spec.features) ? (spec.features as unknown as MapFeatures) : NO_FEATURES;
  // Saves from before the map had its own seed generated it from the world seed.
  const map = generateMap(
    spec && typeof spec.seed === 'number' && Number.isFinite(spec.seed) ? spec.seed : seed,
    spec && typeof spec.size === 'number' ? spec.size : undefined,
    spec && typeof spec.cellSize === 'number' ? spec.cellSize : undefined,
    mapFeatures,
  );
  const unitTypes = new Map<string, SimUnitType>();
  if (Array.isArray(input.unitTypes)) {
    for (const entry of input.unitTypes) {
      if (!isRecord(entry) || typeof entry.id !== 'string' || !isRecord(entry.type)) {
        continue;
      }
      unitTypes.set(entry.id, entry.type as unknown as SimUnitType);
    }
  }
  const structureTypes = new Map<string, SimStructureType>();
  if (Array.isArray(input.structureTypes)) {
    for (const entry of input.structureTypes) {
      if (!isRecord(entry) || typeof entry.id !== 'string' || !isRecord(entry.type)) {
        continue;
      }
      structureTypes.set(entry.id, entry.type as unknown as SimStructureType);
    }
  }

  const units: UnitState[] = Array.isArray(input.units)
    ? (input.units as UnitState[]).map((unit) => ({
        ...unit,
        stance: normalizeStance(unit.stance),
        job: unit.job ?? null,
        upgrades: Array.isArray(unit.upgrades) ? [...unit.upgrades] : [],
        transform: unit.transform ?? null,
        deployTarget: unit.deployTarget ?? null,
        air: unit.air ?? null,
      }))
    : [];
  const structures: StructureState[] = Array.isArray(input.structures)
    ? (input.structures as StructureState[]).map((structure) => ({
        ...structure,
        upgrades: Array.isArray(structure.upgrades) ? [...structure.upgrades] : [],
        reloadLeft: structure.reloadLeft ?? 0,
        turretHeading: structure.turretHeading ?? 0,
        work: structure.work ?? null,
      }))
    : [];
  const researchTree = new Map<string, ResearchNode>();
  if (Array.isArray(input.researchTree)) {
    for (const node of input.researchTree as ResearchNode[]) {
      researchTree.set(node.id, node);
    }
  }
  const rubble: RubbleState[] = Array.isArray(input.rubble) ? (input.rubble as RubbleState[]) : [];
  const research = loadResearchSides(input.research, input.structures);
  const deposits: DepositState[] = Array.isArray(input.deposits)
    ? (input.deposits as DepositState[])
    : [];
  const pendingKits: PendingKit[] = Array.isArray(input.pendingKits)
    ? (input.pendingKits as PendingKit[])
    : [];
  const dropQueue: DropOrder[] = Array.isArray(input.dropQueue)
    ? (input.dropQueue as DropOrder[])
    : [];
  const dropBeams: DropBeamState[] = Array.isArray(input.dropBeams)
    ? (input.dropBeams as DropBeamState[])
    : [];
  const alerts: SimAlert[] = Array.isArray(input.alerts)
    ? (input.alerts as SimAlert[])
    : [];
  const resources: SideStats[] = Array.isArray(input.resources)
    ? (input.resources as SideStats[])
    : [];
  const factions: FactionAssignment[] = Array.isArray(input.factions)
    ? (input.factions as FactionAssignment[])
    : [];
  const vision: VisionSideState[] = Array.isArray(input.vision)
    ? (input.vision as VisionSideState[])
    : [];
  const fogEnabled = input.fogEnabled !== false;
  const aiStates: AiState[] = Array.isArray(input.aiStates) ? (input.aiStates as AiState[]) : [];
  const projectiles: ProjectileState[] = Array.isArray(input.projectiles)
    ? (input.projectiles as ProjectileState[])
    : [];
  const wrecks: WreckState[] = Array.isArray(input.wrecks)
    ? (input.wrecks as WreckState[])
    : [];
  const canisters: LooseCanister[] = Array.isArray(input.canisters)
    ? (input.canisters as LooseCanister[])
    : [];
  const players: PlayerId[] = Array.isArray(input.players)
    ? input.players.filter((player): player is number => typeof player === 'number')
    : [];

  const sides: SideState[] =
    Array.isArray(input.sides) && input.sides.length > 0
      ? (input.sides as SideState[])
      : players.map((player) => defaultSide(player));
  const relations: RelationState[] = Array.isArray(input.relations)
    ? (input.relations as RelationState[])
    : [];

  let result: WorldResult | null = null;
  if (isRecord(input.result)) {
    const winner = input.result.winner;
    if (winner === null || typeof winner === 'number') {
      result = { winner };
    }
  }

  let lastCommandOutcome: CommandOutcome | null = null;
  if (isRecord(input.lastCommandOutcome)) {
    const outcome = input.lastCommandOutcome;
    if (
      typeof outcome.tick === 'number' &&
      typeof outcome.kind === 'string' &&
      typeof outcome.ok === 'boolean' &&
      typeof outcome.reason === 'string'
    ) {
      lastCommandOutcome = {
        tick: outcome.tick,
        kind: outcome.kind,
        ok: outcome.ok,
        reason: outcome.reason,
      };
    }
  }

  return {
    tick,
    seed,
    rngState,
    counter,
    nextId,
    players,
    factions,
    fogEnabled,
    aiStates,
    vision,
    sides,
    relations,
    map,
    mapFeatures,
    unitTypes,
    structureTypes,
    researchTree,
    units,
    structures,
    deposits,
    pendingKits,
    dropQueue,
    dropBeams,
    alerts,
    resources,
    projectiles,
    wrecks,
    canisters,
    rubble,
    research,
    lastCommandOutcome,
    result,
    mission,
  };
}
