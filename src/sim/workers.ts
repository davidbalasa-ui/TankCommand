import { SIM_TICK_HZ } from './constants';
import {
  CRATE_REACH,
  DEPOSIT_REACH,
  LOOSE_CANISTER_MAX,
  LOOSE_CANISTER_RANGE,
  LOOSE_CANISTER_TTL_SEC,
  ORE_CRATE_SIZE,
  STATION_REACH,
  STEAL_RANGE,
  WAYPOINT_REACHED,
} from './tuning';
import { isHostile } from './diplomacy';
import { canSeePoint } from './vision';
import { approach, canStand, computePath, followPath } from './motion';
import {
  addAlert,
  crateOre,
  creditMetal,
  creditOre,
  findDeposit,
  minerDiggingStep,
  nearestPad,
  structureTypeOf,
  takeCrateOre,
} from './economy';
import {
  PAD_CARGO_LIFT_SEC,
  PAD_DOCK_REACH,
  PAD_DOCK_WAIT_COST,
  PAD_QUEUE_JOIN_DISTANCE,
  PAD_UNLOAD_SEC,
  padLayout,
  padLine,
  type PadDock,
  type PadLayout,
  padQueueSpot,
} from './pad';
import type {
  DepositState,
  LooseCanister,
  Point,
  SimUnitType,
  StructureState,
  UnitState,
  WorkerJob,
  WorldState,
} from './types';

const DT = 1 / SIM_TICK_HZ;

/** Dig slots round each ore deposit: this many miners can work one deposit at once. */
export const DIG_SLOTS = 3;
/** Slots sit on a ring this far from the deposit's centre (miners are about 1.8 m in radius). */
const DIG_SLOT_RADIUS = 2.4;
/** A miner starts digging this close to its slot, and keeps digging while it is pushed less than KEEP off it. */
const DIG_SLOT_REACH = 1;
const DIG_SLOT_KEEP = 2.5;
/** An idle miner, or one whose deposit ran out, looks for ore this far away. */
export const AUTO_MINE_RANGE = 60;
/** How often (ticks) a miner with nowhere to dig looks again. */
const MINER_RETRY_TICKS = 20;
/** A worker pulled off its job by a move or stop goes back to work after standing idle this long. */
const WORKER_RESUME_TICKS = 3 * SIM_TICK_HZ;

function stopMoving(unit: UnitState, type: SimUnitType): void {
  unit.path = [];
  unit.speed = approach(unit.speed, 0, type.accel * DT);
}

function moveWorkerTo(
  world: WorldState,
  unit: UnitState,
  type: SimUnitType,
  x: number,
  z: number,
  reach: number,
): boolean {
  if (Math.hypot(unit.x - x, unit.z - z) <= reach) {
    stopMoving(unit, type);
    return true;
  }
  // Re-plan only when the destination itself moved (e.g. a place in the pad's delivery line).
  // A path to a blocked or walled-in goal ends short of it; planning again would end in the same
  // place, so that path is kept rather than re-planned every tick.
  const last = unit.path[unit.path.length - 1];
  const goal = unit.pathGoal;
  const ownPath = !!last && !!goal && last.x === goal.endX && last.z === goal.endZ;
  const planned = ownPath && goal ? goal : last;
  if (planned && Math.hypot(planned.x - x, planned.z - z) > Math.max(reach, world.map.cellSize * 1.5)) {
    unit.path = [];
  }
  if (unit.path.length === 0) {
    const path = computePath(world, unit, x, z);
    if (!path) {
      return false;
    }
    unit.path = path;
    const end = path[path.length - 1]!;
    unit.pathGoal = { x, z, endX: end.x, endZ: end.z };
  }
  followPath(world, unit, type, { x, z });
  if (Math.hypot(unit.x - x, unit.z - z) <= reach) {
    return true;
  }
  // A goal inside a building (a metal station, a pad) can't be driven onto: the path ends on the
  // nearest open cell and followPath holds the unit once it is within WAYPOINT_REACHED of that
  // end, which can leave it just past `reach` from the centre. When the planned end itself is in
  // reach, holding there is arriving; otherwise the worker would wait beside it forever. (A path
  // to an open goal ends on the goal itself and is left to the distance check above.)
  const end = unit.path[unit.path.length - 1];
  return (
    unit.path.length <= 1 &&
    !!end &&
    (end.x !== x || end.z !== z) &&
    Math.hypot(end.x - x, end.z - z) <= reach &&
    Math.hypot(end.x - unit.x, end.z - unit.z) <= WAYPOINT_REACHED
  );
}

function reportEmpty(world: WorldState, unit: UnitState, depositId: number): void {
  const job = unit.job;
  if (!job || job.reportedEmpty) {
    return;
  }
  const deposit = findDeposit(world, depositId);
  const x = deposit?.x ?? unit.x;
  const z = deposit?.z ?? unit.z;
  addAlert(world, 'depositEmpty', unit.owner, x, z);
  job.reportedEmpty = true;
}

function ownPadById(world: WorldState, owner: number, id: number | null | undefined): StructureState | null {
  if (id === undefined || id === null) {
    return null;
  }
  const pad = world.structures.find((item) => item.id === id && item.owner === owner && item.hp > 0);
  return pad && structureTypeOf(world, pad)?.kind === 'pad' ? pad : null;
}

function leaveLine(job: WorkerJob): void {
  job.dockPadId = null;
  job.dockSide = undefined;
  job.queuedAt = undefined;
  job.unloadLeft = undefined;
}

/**
 * Bring a loaded worker to a landing pad's dock and unload it. Workers line up behind the dock in
 * the order they arrived and unload one at a time; the cargo then lifts off the pad. Returns true
 * on the tick the load is handed over, which is when the caller credits it.
 */
function deliverAtPad(
  world: WorldState,
  unit: UnitState,
  type: SimUnitType,
  job: WorkerJob,
  cargo: 'ore' | 'metal',
): boolean {
  let pad = ownPadById(world, unit.owner, job.dockPadId);
  if (!pad) {
    pad = nearestPad(world, unit.owner, unit.x, unit.z);
    leaveLine(job);
    job.stage = 'toPad';
    if (!pad) {
      stopMoving(unit, type);
      return false;
    }
    job.dockPadId = pad.id;
  }
  const layout = padLayout(world, pad);

  if (job.stage === 'unloading') {
    stopMoving(unit, type);
    job.unloadLeft = Math.max(0, (job.unloadLeft ?? PAD_UNLOAD_SEC) - DT);
    if (job.unloadLeft > 0) {
      return false;
    }
    const lift = layout.docks[job.dockSide ?? 0] ?? layout.docks[0]!;
    world.dropBeams.push({
      owner: unit.owner,
      x: lift.liftX,
      z: lift.liftZ,
      ttl: PAD_CARGO_LIFT_SEC,
      total: PAD_CARGO_LIFT_SEC,
      kind: cargo,
    });
    leaveLine(job);
    return true;
  }

  if (job.queuedAt === undefined) {
    // Head for the nearest open dock; on joining, settle on the one with the shortest wait.
    const near = nearestDock(layout, unit.x, unit.z);
    if (Math.hypot(unit.x - near.x, unit.z - near.z) > PAD_QUEUE_JOIN_DISTANCE) {
      moveWorkerTo(world, unit, type, near.x, near.z, PAD_DOCK_REACH);
      return false;
    }
    job.dockSide = pickDock(world, pad, layout, unit);
    job.queuedAt = world.tick;
  }
  const side = job.dockSide ?? 0;
  const dock = layout.docks[side] ?? layout.docks[0]!;
  const line = padLine(world, pad, side).filter(
    (item) => item.job?.stage === 'unloading' || item.job?.queuedAt !== undefined,
  );
  const place = line.indexOf(unit);
  if (place <= 0) {
    if (moveWorkerTo(world, unit, type, dock.x, dock.z, PAD_DOCK_REACH)) {
      job.stage = 'unloading';
      job.unloadLeft = PAD_UNLOAD_SEC;
      stopMoving(unit, type);
    }
    return false;
  }
  const spot = padQueueSpot(world, layout, place - 1, side);
  moveWorkerTo(world, unit, type, spot.x, spot.z, PAD_DOCK_REACH);
  return false;
}

function nearestDock(layout: PadLayout, x: number, z: number): PadDock {
  let best = layout.docks[0]!;
  let bestDistance = Infinity;
  for (const dock of layout.docks) {
    const distance = Math.hypot(dock.x - x, dock.z - z);
    if (dock.open && distance < bestDistance) {
      best = dock;
      bestDistance = distance;
    }
  }
  return best;
}

/**
 * The dock a worker joining the pad's lines should use: the nearest open one, unless another
 * open dock has a shorter line by enough to make up the drive round. Ties go to the lower index.
 */
function pickDock(world: WorldState, pad: StructureState, layout: PadLayout, unit: UnitState): number {
  let best = 0;
  let bestScore = Infinity;
  layout.docks.forEach((dock, index) => {
    if (!dock.open) {
      return;
    }
    const waiting = padLine(world, pad, index).filter(
      (item) => item !== unit && (item.job?.stage === 'unloading' || item.job?.queuedAt !== undefined),
    ).length;
    const score = Math.hypot(dock.x - unit.x, dock.z - unit.z) + waiting * PAD_DOCK_WAIT_COST;
    if (score < bestScore - 1e-9) {
      best = index;
      bestScore = score;
    }
  });
  return best;
}

/** Where dig slot `index` of a deposit is (its centre, if the ring spot is on blocked ground). */
export function digSlot(world: WorldState, deposit: DepositState, index: number): Point {
  const angle = Math.PI / 2 + (index * Math.PI * 2) / DIG_SLOTS;
  const x = deposit.x + Math.cos(angle) * DIG_SLOT_RADIUS;
  const z = deposit.z + Math.sin(angle) * DIG_SLOT_RADIUS;
  return canStand(world, x, z) ? { x, z } : { x: deposit.x, z: deposit.z };
}

function slotTaken(world: WorldState, deposit: DepositState, index: number, self: UnitState): boolean {
  return world.units.some(
    (other) =>
      other !== self &&
      other.hp > 0 &&
      other.job?.kind === 'oreMiner' &&
      !other.job.paused &&
      other.job.targetId === deposit.id &&
      other.job.slot === index &&
      (other.job.stage === 'toDeposit' || other.job.stage === 'digging'),
  );
}

/** The free dig slot nearest the miner, or null when every slot is worked. */
function freeSlot(world: WorldState, deposit: DepositState, unit: UnitState): number | null {
  let best: number | null = null;
  let bestDistance = Infinity;
  for (let index = 0; index < DIG_SLOTS; index += 1) {
    if (slotTaken(world, deposit, index, unit)) {
      continue;
    }
    const spot = digSlot(world, deposit, index);
    const distance = Math.hypot(spot.x - unit.x, spot.z - unit.z);
    if (distance < bestDistance - 1e-9) {
      best = index;
      bestDistance = distance;
    }
  }
  return best;
}

/** The nearest ore deposit within AUTO_MINE_RANGE with ore left and a free dig slot. */
function findDigSite(world: WorldState, unit: UnitState): { deposit: DepositState; slot: number } | null {
  let best: { deposit: DepositState; slot: number } | null = null;
  let bestDistance = Infinity;
  for (const deposit of world.deposits) {
    if (deposit.kind !== 'ore' || deposit.amount < 1) {
      continue;
    }
    const distance = Math.hypot(deposit.x - unit.x, deposit.z - unit.z);
    if (distance > AUTO_MINE_RANGE || distance >= bestDistance - 1e-9) {
      continue;
    }
    const slot = freeSlot(world, deposit, unit);
    if (slot !== null) {
      best = { deposit, slot };
      bestDistance = distance;
    }
  }
  return best;
}

function newMinerJob(deposit: DepositState, slot: number, load: number): WorkerJob {
  return { kind: 'oreMiner', targetId: deposit.id, slot, stage: 'toDeposit', load, progress: 0, reportedEmpty: false };
}

/**
 * The player has a worker do something else (move, stop, hold): it keeps its job and load but
 * leaves any line it stood in, and obeys orders until it goes back to work (updateWorkers).
 */
export function pauseWorkerJob(unit: UnitState): void {
  const job = unit.job;
  if (!job) {
    return;
  }
  if (!job.paused) {
    leaveLine(job);
    job.slot = undefined;
    job.paused = true;
    if (job.kind === 'oreMiner') {
      job.stage = 'toDeposit';
    } else {
      job.stage = job.load > 0 ? 'toPad' : 'waiting';
    }
  }
  job.pausedTicks = 0;
}

/** A paused worker that has stood idle long enough (and is not holding) goes back to work. */
function updatePausedWorker(world: WorldState, unit: UnitState, job: WorkerJob): void {
  if (unit.stance === 'hold' || unit.order.kind !== 'idle' || unit.path.length > 0) {
    job.pausedTicks = 0;
    return;
  }
  job.pausedTicks = (job.pausedTicks ?? 0) + 1;
  if (job.pausedTicks < WORKER_RESUME_TICKS) {
    return;
  }
  job.paused = undefined;
  job.pausedTicks = undefined;
  if (job.kind === 'oreMiner') {
    // Back to work where it now stands: the nearest deposit with room.
    const site = findDigSite(world, unit);
    if (site) {
      job.targetId = site.deposit.id;
      job.slot = site.slot;
      job.stage = 'toDeposit';
      job.reportedEmpty = false;
    } else {
      job.stage = 'waiting';
    }
  } else if (job.load <= 0) {
    job.stage = 'waiting';
    retargetTug(world, unit, job);
  }
}

export function updateWorkers(world: WorldState): void {
  for (const unit of world.units) {
    if (unit.hp <= 0) {
      continue;
    }
    const type = world.unitTypes.get(unit.typeId);
    if (unit.job?.paused) {
      updatePausedWorker(world, unit, unit.job);
      continue;
    }
    if (!unit.job) {
      const idle = unit.order.kind === 'idle' && unit.path.length === 0 && unit.stance !== 'hold';
      // Miners start digging by themselves once they stand idle (fresh off the pad, at the start).
      if (type?.workerKind === 'oreMiner' && idle && (world.tick + unit.id) % MINER_RETRY_TICKS === 0) {
        const site = findDigSite(world, unit);
        if (site) {
          unit.job = newMinerJob(site.deposit, site.slot, 0);
          unit.stance = 'free';
        }
      }
      // Haulers look for work by themselves once they stand idle (fresh off the pad, say).
      if (type?.workerKind === 'tug' && idle) {
        const job: WorkerJob = {
          kind: 'tug',
          targetId: -1,
          stage: 'waiting',
          load: 0,
          progress: 0,
          reportedEmpty: false,
        };
        if (retargetTug(world, unit, job)) {
          unit.job = job;
          unit.stance = 'free';
        }
      }
      continue;
    }
    if (!type) {
      unit.job = null;
      continue;
    }
    if (unit.job.kind === 'oreMiner') {
      updateMiner(world, unit, type);
    } else {
      updateTug(world, unit, type);
    }
  }
}

function updateMiner(world: WorldState, unit: UnitState, type: SimUnitType): void {
  const job = unit.job;
  if (!job || job.kind !== 'oreMiner') {
    return;
  }
  // Miners no longer deliver; one left on its way to the pad by an older save goes back to dig.
  if (job.stage === 'toPad' || job.stage === 'unloading' || job.stage === 'loading' || job.stage === 'toStation') {
    leaveLine(job);
    job.stage = 'toDeposit';
  }
  let deposit = findDeposit(world, job.targetId);
  const spent = !deposit || deposit.kind !== 'ore' || (deposit.amount < 1 && job.load <= 0);
  if (deposit && !spent && job.stage !== 'waiting' && (job.slot === undefined || slotTaken(world, deposit, job.slot, unit))) {
    // No slot yet (a fresh order) or someone else works it: take a free one here, or look elsewhere.
    const slot = freeSlot(world, deposit, unit);
    if (slot !== null) {
      job.slot = slot;
    } else {
      job.stage = 'waiting';
      job.slot = undefined;
    }
  }
  if (spent || job.stage === 'waiting') {
    if (job.stage !== 'waiting' || (world.tick + unit.id) % MINER_RETRY_TICKS === 0) {
      // Its own deposit first (a slot may have come free), then the nearest other one with room.
      const here = deposit && !spent ? freeSlot(world, deposit, unit) : null;
      const site = deposit && here !== null ? { deposit, slot: here } : findDigSite(world, unit);
      if (site) {
        job.targetId = site.deposit.id;
        job.slot = site.slot;
        job.stage = 'toDeposit';
        job.reportedEmpty = false;
        deposit = site.deposit;
      } else {
        job.stage = 'waiting';
        job.slot = undefined;
        if (spent) {
          reportEmpty(world, unit, job.targetId);
        }
      }
    }
    if (job.stage === 'waiting' || !deposit) {
      stopMoving(unit, type);
      return;
    }
  }
  if (!deposit) {
    return;
  }
  const spot = digSlot(world, deposit, job.slot ?? 0);

  if (job.stage === 'toDeposit') {
    const arrived = moveWorkerTo(world, unit, type, spot.x, spot.z, DIG_SLOT_REACH);
    if (arrived) {
      job.stage = 'digging';
      stopMoving(unit, type);
    }
    return;
  }

  if (job.stage === 'digging') {
    stopMoving(unit, type);
    const onSpot =
      Math.hypot(unit.x - spot.x, unit.z - spot.z) <= DIG_SLOT_KEEP ||
      Math.hypot(unit.x - deposit.x, unit.z - deposit.z) <= DEPOSIT_REACH;
    if (onSpot) {
      minerDiggingStep(world, unit, type, deposit);
      // An emptied deposit is handled next tick: the miner moves on to another one if it can.
    } else {
      job.stage = 'toDeposit';
    }
  }
}

// A station that has nothing to hand over now and never will again.
function stationDry(world: WorldState, station: StructureState): boolean {
  if (station.containers > 0) {
    return false;
  }
  const deposit = world.deposits.find((item) => item.id === station.depositId);
  return !deposit || deposit.amount <= 1e-6;
}

// An ore deposit has work for a side's haulers while crates are stacked there or one of its
// miners is still digging it.
function oreSiteMinedBy(world: WorldState, deposit: DepositState, owner: number): boolean {
  if (deposit.amount < 1) {
    return false;
  }
  return world.units.some(
    (unit) =>
      unit.owner === owner &&
      unit.hp > 0 &&
      unit.job?.kind === 'oreMiner' &&
      unit.job.targetId === deposit.id &&
      unit.job.stage !== 'waiting',
  );
}

function oreSiteDry(world: WorldState, deposit: DepositState, owner: number): boolean {
  return (
    crateOre(deposit, owner) <= 1e-6 &&
    stealableOre(world, deposit, owner) <= 1e-6 &&
    !oreSiteMinedBy(world, deposit, owner)
  );
}

/** Canistered ore that hostile sides have left stacked at a deposit: fair game for a raid. */
function stealableOre(world: WorldState, deposit: DepositState, owner: number): number {
  let total = 0;
  for (const pile of deposit.crates ?? []) {
    if (pile.owner !== owner && isHostile(world, owner, pile.owner)) {
      total += pile.ore;
    }
  }
  return total;
}

/** Take own canisters first, then raid hostile piles, up to `max` ore in all. */
function takeSiteOre(world: WorldState, deposit: DepositState, owner: number, max: number): number {
  let taken = takeCrateOre(deposit, owner, max);
  for (const pile of [...(deposit.crates ?? [])]) {
    if (taken >= max - 1e-6) {
      break;
    }
    if (pile.owner !== owner && isHostile(world, owner, pile.owner)) {
      taken += takeCrateOre(deposit, pile.owner, max - taken);
    }
  }
  return taken;
}

/**
 * A destroyed miner or hauler spills what it carried as sealed canisters on the ground, one per
 * hauler load-unit (ORE_CRATE_SIZE), for anyone's haulers to grab.
 */
export function spillCargo(world: WorldState, unit: UnitState): void {
  const job = unit.job;
  if (!job || job.load <= 1e-6) {
    return;
  }
  const cargo: 'ore' | 'metal' = job.kind === 'oreMiner' ? 'ore' : job.cargo ?? 'ore';
  let left = job.load;
  job.load = 0;
  let index = 0;
  while (left > 1e-6) {
    const amount = Math.min(ORE_CRATE_SIZE, left);
    left -= amount;
    const angle = unit.id * 2.39996 + index * 2.1;
    const radius = 1.2 + (index % 3) * 0.6;
    let x = unit.x + Math.cos(angle) * radius;
    let z = unit.z + Math.sin(angle) * radius;
    if (!canStand(world, x, z)) {
      // Never into a rock or the water: it lands where the wreck is instead.
      x = unit.x;
      z = unit.z;
    }
    world.canisters.push({
      id: world.nextId,
      x,
      z,
      cargo,
      amount,
      ttl: LOOSE_CANISTER_TTL_SEC,
    });
    world.nextId += 1;
    index += 1;
  }
  // Too many lying about: the oldest crumble away.
  if (world.canisters.length > LOOSE_CANISTER_MAX) {
    world.canisters.sort((a, b) => b.ttl - a.ttl || a.id - b.id);
    world.canisters.length = LOOSE_CANISTER_MAX;
    world.canisters.sort((a, b) => a.id - b.id);
  }
}

function canisterById(world: WorldState, id: number): LooseCanister | undefined {
  return world.canisters.find((item) => item.id === id && item.amount > 1e-6);
}

function haulersOn(
  world: WorldState,
  self: UnitState,
  source: 'station' | 'deposit' | 'canister',
  id: number,
): number {
  let count = 0;
  for (const unit of world.units) {
    if (
      unit !== self &&
      unit.owner === self.owner &&
      unit.hp > 0 &&
      unit.job?.kind === 'tug' &&
      (unit.job.source ?? 'station') === source &&
      unit.job.targetId === id
    ) {
      count += 1;
    }
  }
  return count;
}

/**
 * Point an empty-handed hauler at the best place to collect from: an own metal station or an ore
 * deposit where own miners stack crates. Cargo waiting now counts in a site's favour, other
 * haulers already working it count against it, then distance decides.
 */
function retargetTug(world: WorldState, unit: UnitState, job: WorkerJob): boolean {
  type Source = 'station' | 'deposit' | 'canister';
  let best: { source: Source; id: number; score: number } | null = null;
  const consider = (source: Source, id: number, x: number, z: number, ready: boolean): void => {
    const others = haulersOn(world, unit, source, id);
    // An unserved metal station counts extra: its containers stop filling once they are full.
    const score =
      Math.hypot(x - unit.x, z - unit.z) +
      others * 30 -
      (ready ? 20 : 0) -
      (source === 'station' && others === 0 ? 40 : 0);
    if (!best || score < best.score - 1e-9) {
      best = { source, id, score };
    }
  };
  for (const candidate of world.structures) {
    if (candidate.owner !== unit.owner || candidate.hp <= 0) {
      continue;
    }
    if (structureTypeOf(world, candidate)?.kind !== 'metalStation' || stationDry(world, candidate)) {
      continue;
    }
    consider('station', candidate.id, candidate.x, candidate.z, candidate.containers > 0);
  }
  for (const deposit of world.deposits) {
    if (deposit.kind !== 'ore') {
      continue;
    }
    const own = crateOre(deposit, unit.owner) > 1e-6 || oreSiteMinedBy(world, deposit, unit.owner);
    // Raids only on piles the side can see right now: haulers don't drive off blind into the fog.
    const raid =
      stealableOre(world, deposit, unit.owner) > 1e-6 &&
      Math.hypot(deposit.x - unit.x, deposit.z - unit.z) <= STEAL_RANGE &&
      canSeePoint(world, unit.owner, deposit.x, deposit.z);
    if (own || raid) {
      consider('deposit', deposit.id, deposit.x, deposit.z, crateOre(deposit, unit.owner) > 1e-6 || raid);
    }
  }
  for (const canister of world.canisters) {
    if (
      canister.amount > 1e-6 &&
      Math.hypot(canister.x - unit.x, canister.z - unit.z) <= LOOSE_CANISTER_RANGE &&
      haulersOn(world, unit, 'canister', canister.id) === 0
    ) {
      // Spilled canisters go first: they crumble away if nobody grabs them.
      consider('canister', canister.id, canister.x, canister.z, true);
    }
  }
  const pick = best as { source: Source; id: number } | null;
  if (!pick) {
    return false;
  }
  job.source = pick.source;
  job.targetId = pick.id;
  job.stage = 'toStation';
  job.progress = 0;
  return true;
}

interface TugSource {
  x: number;
  z: number;
  reach: number;
  dry: boolean;
  station?: StructureState;
  containerSize?: number;
  deposit?: DepositState;
  canister?: LooseCanister;
}

function tugSource(world: WorldState, unit: UnitState, job: WorkerJob): TugSource | null {
  if (job.source === 'canister') {
    const canister = canisterById(world, job.targetId);
    return canister ? { x: canister.x, z: canister.z, reach: CRATE_REACH, dry: false, canister } : null;
  }
  if (job.source === 'deposit') {
    const deposit = findDeposit(world, job.targetId);
    if (!deposit || deposit.kind !== 'ore') {
      return null;
    }
    return {
      x: deposit.x,
      z: deposit.z,
      reach: CRATE_REACH,
      dry: oreSiteDry(world, deposit, unit.owner),
      deposit,
    };
  }
  const station = world.structures.find(
    (structure) => structure.id === job.targetId && structure.hp > 0 && structure.owner === unit.owner,
  );
  const stationType = station ? structureTypeOf(world, station) : undefined;
  if (!station || !stationType || stationType.kind !== 'metalStation') {
    return null;
  }
  return {
    x: station.x,
    z: station.z,
    reach: STATION_REACH,
    dry: stationDry(world, station),
    station,
    containerSize: stationType.containerSize,
  };
}

function updateTug(world: WorldState, unit: UnitState, type: SimUnitType): void {
  const job = unit.job;
  if (!job || job.kind !== 'tug') {
    return;
  }
  if (job.load > 0 && (job.stage === 'waiting' || job.stage === 'toStation' || job.stage === 'loading')) {
    job.stage = 'toPad';
  }
  const source = tugSource(world, unit, job);

  if (job.stage === 'waiting') {
    stopMoving(unit, type);
    if (!source || source.dry) {
      retargetTug(world, unit, job);
    } else {
      job.stage = 'toStation';
    }
    return;
  }

  if (job.stage === 'toStation' || job.stage === 'loading') {
    if (!source || source.dry) {
      if (!retargetTug(world, unit, job)) {
        job.stage = 'waiting';
        stopMoving(unit, type);
      }
      return;
    }
    if (job.stage === 'toStation') {
      if (moveWorkerTo(world, unit, type, source.x, source.z, source.reach)) {
        job.stage = 'loading';
        job.progress = 0;
        stopMoving(unit, type);
      } else if (source.canister) {
        // A spilled canister nobody can get to within half a minute is given up on (it crumbles).
        job.progress += DT;
        if (job.progress > 30) {
          source.canister.ttl = 0;
          job.progress = 0;
        }
      }
      return;
    }
    stopMoving(unit, type);
    // Load as many containers or crates as the hauler holds (at least one) and leave at once.
    if (source.station && source.station.containers > 0) {
      const size = source.containerSize ?? 0;
      const fits = Math.max(1, Math.floor(type.carryCapacity / Math.max(1, size)));
      const count = Math.min(fits, source.station.containers);
      source.station.containers -= count;
      job.load = count * size;
      job.cargo = 'metal';
      job.stage = 'toPad';
    } else if (source.canister) {
      // Grab the canister, and any others of the same kind lying right beside it that still fit.
      const room = Math.max(ORE_CRATE_SIZE, type.carryCapacity);
      const cargo = source.canister.cargo;
      let load = 0;
      for (const canister of world.canisters) {
        if (load >= room - 1e-6) {
          break;
        }
        if (
          canister.cargo !== cargo ||
          canister.amount <= 1e-6 ||
          (canister !== source.canister &&
            Math.hypot(canister.x - source.canister.x, canister.z - source.canister.z) > CRATE_REACH)
        ) {
          continue;
        }
        const take = Math.min(canister.amount, room - load);
        canister.amount -= take;
        load += take;
      }
      world.canisters = world.canisters.filter((canister) => canister.amount > 1e-6);
      job.load = load;
      job.cargo = cargo;
      job.stage = 'toPad';
    } else if (source.deposit) {
      const taken = takeSiteOre(world, source.deposit, unit.owner, Math.max(ORE_CRATE_SIZE, type.carryCapacity));
      if (taken > 0) {
        job.load = taken;
        job.cargo = 'ore';
        job.stage = 'toPad';
      }
    }
    return;
  }

  if (job.stage === 'toPad' || job.stage === 'unloading') {
    const cargo = job.cargo ?? (job.source === 'deposit' ? 'ore' : 'metal');
    if (!deliverAtPad(world, unit, type, job, cargo)) {
      return;
    }
    if (cargo === 'ore') {
      creditOre(world, unit.owner, job.load);
    } else {
      creditMetal(world, unit.owner, job.load);
    }
    job.load = 0;
    job.cargo = undefined;
    stopMoving(unit, type);
    job.stage = 'waiting';
    // Look again after every delivery: two haulers that both started on the metal station (before
    // any miner had dug a crate) used to stay there for good while the ore piled up unhauled.
    if (!retargetTug(world, unit, job)) {
      const back = tugSource(world, unit, job);
      if (back && !back.dry) {
        job.stage = 'toStation';
      }
    }
  }
}
