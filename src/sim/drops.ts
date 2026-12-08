import { flyNewAircraftHome, hasFreeAirSlot } from './air';
import { missionAllows } from './triggers';
import { PAD_CLEAR_TIMEOUT_SEC, PAD_LAND_SEC, padLayout, padOccupied, padRallySpot } from './pad';
import { SIM_TICK_HZ } from './constants';
import { addStructure, addUnit, placementValidity, unitCount } from './spawn';
import { addAlert, ensureSideStats } from './economy';
import { isItemUnlocked } from './research';
import { packedUnitFor, setDeployTarget, suggestDeploySpot } from './unpack';
import {
  DROP_BEAM_TTL_SEC,
  UNIT_CAP,
} from './tuning';
import type { Command } from './commands';
import type {
  CommandOutcome,
  DropOrder,
  PendingKit,
  PlayerId,
  StructureState,
  SimStructureType,
  SimUnitType,
  WorldState,
} from './types';

const DT = 1 / SIM_TICK_HZ;

type ResolvedItem =
  | { kind: 'unit'; unit: SimUnitType }
  | { kind: 'structure'; structure: SimStructureType };

type BuyReason =
  | 'ok'
  | 'unknownItem'
  | 'notInRoster'
  | 'padGone'
  | 'unaffordable'
  | 'locked'
  | 'notInMission'
  | 'cap'
  | 'noAirBase';

export function setOutcome(
  world: WorldState,
  tick: number,
  kind: string,
  ok: boolean,
  reason: string,
): void {
  const outcome: CommandOutcome = { tick, kind, ok, reason };
  world.lastCommandOutcome = outcome;
}

function factionOf(world: WorldState, player: PlayerId): 'human' | 'alien' | null {
  return world.factions.find((entry) => entry.player === player)?.faction ?? null;
}

function resolveItem(
  world: WorldState,
  player: PlayerId,
  itemId: string,
): { item: ResolvedItem | null; reason: BuyReason } {
  const unit = world.unitTypes.get(itemId);
  const structure = world.structureTypes.get(itemId);
  if (!unit && !structure) {
    return { item: null, reason: 'unknownItem' };
  }
  const faction = factionOf(world, player);
  if (faction) {
    if (unit && unit.faction !== faction) {
      return { item: null, reason: 'notInRoster' };
    }
    if (!unit && structure && structure.faction !== faction) {
      return { item: null, reason: 'notInRoster' };
    }
  }
  if ((unit && unit.deploysTo !== null) || (!unit && structure && !structure.buyable)) {
    return { item: null, reason: 'notInRoster' };
  }
  if (!missionAllows(world, player, itemId)) {
    return { item: null, reason: 'notInMission' };
  }
  if (!isItemUnlocked(world, player, itemId)) {
    return { item: null, reason: 'locked' };
  }
  if (unit) {
    return { item: { kind: 'unit', unit }, reason: 'ok' };
  }
  if (structure) {
    return { item: { kind: 'structure', structure }, reason: 'ok' };
  }
  return { item: null, reason: 'unknownItem' };
}

function ownPad(world: WorldState, player: PlayerId, padId: number): boolean {
  const structure = world.structures.find(
    (item) => item.id === padId && item.owner === player && item.hp > 0,
  );
  if (!structure) {
    return false;
  }
  const type = world.structureTypes.get(structure.typeId);
  return type?.kind === 'pad';
}

function queuedUnits(world: WorldState, player: PlayerId): number {
  return world.dropQueue.filter(
    (order) => order.owner === player && order.itemKind === 'unit',
  ).length;
}

function queuedAircraft(world: WorldState, player: PlayerId): number {
  return world.dropQueue.filter(
    (order) => order.owner === player && order.itemKind === 'unit' && world.unitTypes.get(order.itemId)?.air,
  ).length;
}

function itemCost(item: ResolvedItem): { ore: number; metal: number; deliverySec: number } {
  if (item.kind === 'unit') {
    return {
      ore: item.unit.oreCost,
      metal: item.unit.metalCost,
      deliverySec: item.unit.deliverySec,
    };
  }
  return {
    ore: item.structure.cost.ore,
    metal: item.structure.cost.metal,
    deliverySec: item.structure.deliverySec,
  };
}

function rejection(
  world: WorldState,
  player: PlayerId,
  itemId: string,
  padId: number,
): { item: ResolvedItem | null; reason: BuyReason } {
  const resolved = resolveItem(world, player, itemId);
  if (!resolved.item) {
    return resolved;
  }
  if (!ownPad(world, player, padId)) {
    return { item: resolved.item, reason: 'padGone' };
  }
  const stats = ensureSideStats(world, player);
  const cost = itemCost(resolved.item);
  if (stats.ore < cost.ore || stats.metal < cost.metal) {
    return { item: resolved.item, reason: 'unaffordable' };
  }
  if (
    resolved.item.kind === 'unit' &&
    unitCount(world, player) + queuedUnits(world, player) >= UNIT_CAP
  ) {
    return { item: resolved.item, reason: 'cap' };
  }
  if (resolved.item.kind === 'unit' && resolved.item.unit.air && !hasFreeAirSlot(world, player, queuedAircraft(world, player))) {
    return { item: resolved.item, reason: 'noAirBase' };
  }
  return { item: resolved.item, reason: 'ok' };
}

export function buyRejectionReason(
  world: WorldState,
  player: PlayerId,
  itemId: string,
  padId: number,
): string | null {
  const result = rejection(world, player, itemId, padId);
  return result.reason === 'ok' ? null : result.reason;
}

export function applyBuyCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'buy' }>,
): void {
  const result = rejection(world, command.issuer, command.itemId, command.padId);
  if (!result.item || result.reason !== 'ok') {
    setOutcome(world, command.tick, 'buy', false, result.reason);
    return;
  }
  const stats = ensureSideStats(world, command.issuer);
  const item = result.item;
  const cost = itemCost(item);
  stats.ore -= cost.ore;
  stats.metal -= cost.metal;
  const order: DropOrder = {
    id: world.nextId,
    owner: command.issuer,
    itemId: command.itemId,
    itemKind: item.kind,
    padId: command.padId,
    remainingSec: cost.deliverySec,
    totalSec: cost.deliverySec,
    costOre: cost.ore,
    costMetal: cost.metal,
  };
  world.nextId += 1;
  world.dropQueue.push(order);
  setOutcome(world, command.tick, 'buy', true, 'ok');
}

export function applyCancelCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'cancel' }>,
): void {
  const order = world.dropQueue.find(
    (item) => item.id === command.orderId && item.owner === command.issuer,
  );
  if (!order) {
    setOutcome(world, command.tick, 'cancel', false, 'unknownOrder');
    return;
  }
  if (order.landingSec !== undefined) {
    setOutcome(world, command.tick, 'cancel', false, 'landing');
    return;
  }
  const stats = ensureSideStats(world, command.issuer);
  stats.ore += order.costOre;
  stats.metal += order.costMetal;
  world.dropQueue = world.dropQueue.filter((item) => item.id !== order.id);
  setOutcome(world, command.tick, 'cancel', true, 'ok');
}

export function applyPlaceKitCommand(
  world: WorldState,
  command: Extract<Command, { kind: 'placeKit' }>,
): void {
  const kit = world.pendingKits.find(
    (item) => item.id === command.kitId && item.owner === command.issuer,
  );
  if (!kit) {
    setOutcome(world, command.tick, 'placeKit', false, 'unknownKit');
    return;
  }
  const type = world.structureTypes.get(kit.structureTypeId);
  if (!type) {
    setOutcome(world, command.tick, 'placeKit', false, 'unknownStructure');
    return;
  }
  const validity = placementValidity(world, command.issuer, type, command.x, command.z);
  if (!validity.valid) {
    setOutcome(world, command.tick, 'placeKit', false, validity.reason);
    return;
  }
  let x = command.x;
  let z = command.z;
  if (type.buildOnMetalDeposit && validity.depositId !== null) {
    const deposit = world.deposits.find((item) => item.id === validity.depositId);
    if (deposit) {
      x = deposit.x;
      z = deposit.z;
    }
  }
  const structure = addStructure(world, {
    owner: command.issuer,
    typeId: kit.structureTypeId,
    x,
    z,
    depositId: validity.depositId,
  });
  if (!structure) {
    setOutcome(world, command.tick, 'placeKit', false, 'unknownStructure');
    return;
  }
  world.pendingKits = world.pendingKits.filter((item) => item.id !== kit.id);
  setOutcome(world, command.tick, 'placeKit', true, 'ok');
}

export function addBeam(world: WorldState, owner: PlayerId, x: number, z: number): void {
  world.dropBeams.push({ owner, x, z, ttl: DROP_BEAM_TTL_SEC });
}

// The descent is over: the delivery is on the pad.
function touchDown(
  world: WorldState,
  player: PlayerId,
  pad: StructureState,
  item: ResolvedItem,
): boolean {
  if (item.kind === 'unit') {
    if (unitCount(world, player) >= UNIT_CAP) {
      return false;
    }
    const layout = padLayout(world, pad);
    const spawned = addUnit(world, {
      owner: player,
      typeId: item.unit.id,
      x: pad.x,
      z: pad.z,
      heading: layout.facing,
    });
    if (!spawned) {
      return false;
    }
    if (spawned.air) {
      flyNewAircraftHome(world, spawned);
    } else {
      // Park beside earlier arrivals rather than on top of them.
      const spot = padRallySpot(world, pad, spawned.id);
      spawned.order = { kind: 'move', x: spot.x, z: spot.z, queue: false };
    }
    pad.padUnitId = spawned.id;
    pad.padClearLeft = PAD_CLEAR_TIMEOUT_SEC;
    const stats = ensureSideStats(world, player);
    stats.unitsBuilt += 1;
    addBeam(world, player, pad.x, pad.z);
    addAlert(world, 'dropArrived', player, pad.x, pad.z);
    return true;
  }
  // Every structure but a landing pad comes down packed and drives out to unpack by itself.
  const packedId = packedUnitFor(world, item.structure.id);
  if (packedId) {
    const layout = padLayout(world, pad);
    const spawned = addUnit(world, { owner: player, typeId: packedId, x: pad.x, z: pad.z, heading: layout.facing });
    if (!spawned) {
      return false;
    }
    const spot = suggestDeploySpot(world, spawned, pad);
    if (spot) {
      setDeployTarget(spawned, spot.x, spot.z);
    } else {
      const rally = padRallySpot(world, pad, spawned.id);
      spawned.order = { kind: 'move', x: rally.x, z: rally.z, queue: false };
    }
    pad.padUnitId = spawned.id;
    pad.padClearLeft = PAD_CLEAR_TIMEOUT_SEC;
    addBeam(world, player, pad.x, pad.z);
    addAlert(world, 'dropArrived', player, pad.x, pad.z);
    return true;
  }
  const kit: PendingKit = {
    id: world.nextId,
    owner: player,
    structureTypeId: item.structure.id,
  };
  world.nextId += 1;
  world.pendingKits.push(kit);
  addBeam(world, player, pad.x, pad.z);
  addAlert(world, 'dropArrived', player, pad.x, pad.z);
  return true;
}

function ownPads(world: WorldState, player: PlayerId): StructureState[] {
  return world.structures
    .filter(
      (structure) =>
        structure.owner === player && structure.hp > 0 && world.structureTypes.get(structure.typeId)?.kind === 'pad',
    )
    .sort((a, b) => a.id - b.id);
}

/** An order that can no longer be delivered (its item left the roster) is dropped and paid back. */
function dropAndRefund(world: WorldState, order: DropOrder): void {
  const stats = ensureSideStats(world, order.owner);
  stats.ore += order.costOre;
  stats.metal += order.costMetal;
  world.dropQueue = world.dropQueue.filter((item) => item.id !== order.id);
}

// Each landing pad is its own production line: its deliveries come down one at a time, in the
// order they were bought, while every other pad works through its own. A pad with nothing to do
// takes over the oldest order still waiting its turn at a busy pad. When an order's timer runs out
// it waits for its pad to be clear, then descends onto the pad's landing circle (PAD_LAND_SEC). A
// unit then drives off the exit edge to the rally point; the pad stays busy until it has left, so
// arrivals never stack up on top of each other.
export function updateDropQueues(world: WorldState): void {
  const players = [...world.players].sort((a, b) => a - b);
  for (const player of players) {
    const waiting = world.dropQueue
      .filter((order) => order.owner === player)
      .sort((a, b) => a.id - b.id);
    if (waiting.length === 0) {
      continue;
    }
    const pads = ownPads(world, player);
    if (pads.length === 0) {
      for (const order of waiting) {
        order.landingSec = undefined;
      }
      continue;
    }
    const padIds = new Set(pads.map((pad) => pad.id));
    // Orders for a pad that is gone move to the pad with the shortest line.
    for (const order of waiting) {
      if (!padIds.has(order.padId)) {
        let best = pads[0]!;
        let bestCount = Infinity;
        for (const pad of pads) {
          const count = waiting.filter((item) => item.padId === pad.id).length;
          if (count < bestCount) {
            best = pad;
            bestCount = count;
          }
        }
        order.padId = best.id;
        order.landingSec = undefined;
      }
    }
    // An idle pad takes the oldest order waiting behind another one.
    for (const pad of pads) {
      if (waiting.some((order) => order.padId === pad.id)) {
        continue;
      }
      const heads = new Set<number>();
      const queued = waiting.find((order) => {
        if (heads.has(order.padId)) {
          return true;
        }
        heads.add(order.padId);
        return false;
      });
      if (queued) {
        queued.padId = pad.id;
      }
    }
    for (const pad of pads) {
      const first = waiting.find((order) => order.padId === pad.id);
      if (first) {
        advanceDelivery(world, player, pad, first);
      }
    }
  }
}

function advanceDelivery(world: WorldState, player: PlayerId, pad: StructureState, first: DropOrder): void {
  if (first.landingSec === undefined) {
    first.remainingSec = Math.max(0, first.remainingSec - DT);
    if (first.remainingSec > 0) {
      return;
    }
    const ready = resolveItem(world, player, first.itemId).item;
    if (!ready) {
      dropAndRefund(world, first);
      return;
    }
    if (padOccupied(world, pad)) {
      return;
    }
    if (ready.kind === 'unit' && unitCount(world, player) >= UNIT_CAP) {
      return;
    }
    first.landingSec = 0;
    return;
  }

  first.landingSec = Math.min(PAD_LAND_SEC, first.landingSec + DT);
  if (first.landingSec < PAD_LAND_SEC) {
    return;
  }
  const item = resolveItem(world, player, first.itemId).item;
  if (!item) {
    dropAndRefund(world, first);
    return;
  }
  if (!touchDown(world, player, pad, item)) {
    return;
  }
  world.dropQueue = world.dropQueue.filter((order) => order.id !== first.id);
}

export function itemName(world: WorldState, itemId: string): string {
  return world.unitTypes.get(itemId)?.id ?? world.structureTypes.get(itemId)?.name ?? itemId;
}
