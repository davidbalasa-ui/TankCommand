import { SIM_TICK_HZ } from '../sim/constants';
import { isHostile } from '../sim/diplomacy';
import type { WorldState } from '../sim/types';

/** The numbers on the results screen. */
export interface MatchStats {
  timeSec: number;
  kills: number;
  lost: number;
  built: number;
  ore: number;
}

export function matchStats(world: WorldState): MatchStats {
  const own = world.resources.find((item) => item.player === 1);
  let kills = 0;
  for (const side of world.resources) {
    if (side.player !== 1 && isHostile(world, 1, side.player)) {
      kills += side.unitsLost;
    }
  }
  return {
    timeSec: Math.floor(world.tick / SIM_TICK_HZ),
    kills,
    lost: own?.unitsLost ?? 0,
    built: own?.unitsBuilt ?? 0,
    ore: own?.oreGathered ?? 0,
  };
}

/** Without a mission time limit, a win inside this long earns the time star. */
export const DEFAULT_PAR_SEC = 20 * 60;

/** The par time: 60% of a mission's time limit, else 20 minutes. */
export function parSeconds(timeLimitTicks: number | null | undefined): number {
  return timeLimitTicks ? Math.round((timeLimitTicks / SIM_TICK_HZ) * 0.6) : DEFAULT_PAR_SEC;
}

/**
 * One to three stars for a win: one for winning, one for a quick win (inside par), one for a
 * clean one (losses no more than a quarter of what was built, and never more than two otherwise).
 */
export function starsFor(won: boolean, stats: MatchStats, parSec: number): number {
  if (!won) {
    return 0;
  }
  let stars = 1;
  if (stats.timeSec <= parSec) {
    stars += 1;
  }
  if (stats.lost <= Math.max(2, Math.floor(stats.built * 0.25))) {
    stars += 1;
  }
  return stars;
}

export interface BestRecord {
  timeSec: number;
  stars: number;
}

const BEST_PREFIX = 'tc.best.';

/** The stored best win for a mission or skirmish map, or null. */
export function loadBest(key: string, storage: Pick<Storage, 'getItem'> | null = safeStorage()): BestRecord | null {
  try {
    const raw = storage?.getItem(`${BEST_PREFIX}${key}`);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw) as Partial<BestRecord>;
    return typeof parsed.timeSec === 'number' && typeof parsed.stars === 'number'
      ? { timeSec: parsed.timeSec, stars: parsed.stars }
      : null;
  } catch {
    return null;
  }
}

/**
 * Records a win. True when it beats the stored best (more stars, or the same stars faster); the
 * first win ever is a best too.
 */
export function recordBest(
  key: string,
  record: BestRecord,
  storage: Pick<Storage, 'getItem' | 'setItem'> | null = safeStorage(),
): boolean {
  const best = loadBest(key, storage);
  const better =
    best === null || record.stars > best.stars || (record.stars === best.stars && record.timeSec < best.timeSec);
  if (better) {
    try {
      storage?.setItem(`${BEST_PREFIX}${key}`, JSON.stringify(record));
    } catch {
      // No storage: nothing is kept, the screen still shows this run.
    }
  }
  return better;
}

function safeStorage(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;
  }
}
