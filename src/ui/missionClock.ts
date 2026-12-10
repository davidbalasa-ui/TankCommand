import { SIM_TICK_HZ } from '../sim/constants';
import { isHostile } from '../sim/diplomacy';
import type { Action, Condition } from '../sim/missionSchema';
import type { WorldState } from '../sim/types';

/**
 * The clock a mission runs against, for the objective line: a hold or survive timer (the active
 * objective is completed by a plain time trigger), else the mission's fail time limit. Waves are
 * time triggers that spawn units hostile to the player; "wave N of M" counts the ones fired.
 */
export interface MissionClock {
  kind: 'hold' | 'limit';
  secondsLeft: number;
  wave: { n: number; m: number } | null;
}

/** The last minute is shown in red. */
export const CLOCK_URGENT_SEC = 60;

function timeTick(cond: Condition): number | null {
  if (cond.t === 'time') {
    return cond.tick;
  }
  if (cond.t === 'and') {
    let latest: number | null = null;
    for (const part of cond.conds) {
      const tick = part.t === 'time' ? part.tick : null;
      if (tick !== null) {
        latest = Math.max(latest ?? 0, tick);
      } else if (part.t !== 'objectiveDone') {
        // Waits on something other than the clock: not a plain timer.
        return null;
      }
    }
    return latest;
  }
  return null;
}

function completes(actions: readonly Action[], objectiveId: string | null): boolean {
  return actions.some(
    (action) =>
      action.t === 'win' ||
      (action.t === 'setObjective' && action.status === 'done' && (objectiveId === null || action.id === objectiveId)),
  );
}

export function missionClock(world: WorldState): MissionClock | null {
  const mission = world.mission;
  if (!mission || world.result) {
    return null;
  }
  const active =
    mission.objectives.find((objective) => objective.kind === 'primary' && objective.status === 'active') ?? null;
  let holdTick: number | null = null;
  for (const trigger of mission.def.triggers) {
    if (mission.fired.includes(trigger.id) || !completes(trigger.do, active?.id ?? null)) {
      continue;
    }
    const tick = timeTick(trigger.when);
    if (tick !== null && tick > world.tick && (holdTick === null || tick < holdTick)) {
      holdTick = tick;
    }
  }
  const limit = mission.def.timeLimitTicks;
  let kind: MissionClock['kind'];
  let endTick: number;
  if (holdTick !== null) {
    kind = 'hold';
    endTick = holdTick;
  } else if (limit !== null && limit > world.tick) {
    kind = 'limit';
    endTick = limit;
  } else {
    return null;
  }
  // Waves: timed triggers that bring in enemies.
  let m = 0;
  let n = 0;
  for (const trigger of mission.def.triggers) {
    if (trigger.when.t !== 'time' || trigger.when.tick <= 0) {
      continue;
    }
    const spawnsEnemies = trigger.do.some(
      (action) => action.t === 'spawn' && isHostile(world, mission.humanSide, action.side),
    );
    if (!spawnsEnemies) {
      continue;
    }
    m += 1;
    if (mission.fired.includes(trigger.id)) {
      n += 1;
    }
  }
  return {
    kind,
    secondsLeft: Math.max(0, Math.ceil((endTick - world.tick) / SIM_TICK_HZ)),
    wave: kind === 'hold' && m >= 2 ? { n, m } : null,
  };
}

export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
}

/** "4:12" or "Wave 2 of 5 · 4:12". */
export function clockText(clock: MissionClock): string {
  const time = formatClock(clock.secondsLeft);
  return clock.wave && clock.wave.n > 0 ? `Wave ${clock.wave.n} of ${clock.wave.m} · ${time}` : time;
}
