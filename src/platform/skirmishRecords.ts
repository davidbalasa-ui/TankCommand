import type { KvStore } from './kv';

/** One skirmish map's record on this device. */
export interface SkirmishMapRecord {
  played: number;
  wins: number;
  /** Fastest win in seconds of game time, or null before the first win. */
  fastestWinSec: number | null;
  /** Wins in a row, up to the last match (a loss or a draw ends it). */
  streak: number;
  bestStreak: number;
}

export interface SkirmishRecords {
  version: 1;
  maps: Record<string, SkirmishMapRecord>;
}

/** What one finished match adds, and what it beat, for the results screen. */
export interface SkirmishOutcome {
  record: SkirmishMapRecord;
  /** This win was faster than every earlier win on the map (false for the first win). */
  newFastest: boolean;
  /** This win made the longest streak yet on the map (from two wins in a row). */
  newBestStreak: boolean;
}

export const SKIRMISH_RECORDS_KEY = 'records.skirmish';

export function emptyRecords(): SkirmishRecords {
  return { version: 1, maps: {} };
}

function emptyMapRecord(): SkirmishMapRecord {
  return { played: 0, wins: 0, fastestWinSec: null, streak: 0, bestStreak: 0 };
}

function count(value: unknown): number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : 0;
}

export function parseRecords(raw: string | null): SkirmishRecords {
  const result = emptyRecords();
  if (!raw) {
    return result;
  }
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return result;
  }
  const maps = typeof value === 'object' && value !== null ? (value as { maps?: unknown }).maps : null;
  if (typeof maps !== 'object' || maps === null) {
    return result;
  }
  for (const [id, entry] of Object.entries(maps)) {
    if (typeof entry !== 'object' || entry === null) {
      continue;
    }
    const e = entry as Record<string, unknown>;
    const fastest = e.fastestWinSec;
    result.maps[id] = {
      played: count(e.played),
      wins: count(e.wins),
      fastestWinSec: typeof fastest === 'number' && Number.isFinite(fastest) && fastest >= 0 ? fastest : null,
      streak: count(e.streak),
      bestStreak: count(e.bestStreak),
    };
  }
  return result;
}

/** Adds one finished match on `mapId`: a win (with its time), or a loss or draw. */
export function recordSkirmish(
  records: SkirmishRecords,
  mapId: string,
  won: boolean,
  timeSec: number,
): { records: SkirmishRecords; outcome: SkirmishOutcome } {
  const before = records.maps[mapId] ?? emptyMapRecord();
  const streak = won ? before.streak + 1 : 0;
  const newFastest = won && before.fastestWinSec !== null && timeSec < before.fastestWinSec;
  const record: SkirmishMapRecord = {
    played: before.played + 1,
    wins: before.wins + (won ? 1 : 0),
    fastestWinSec: won ? Math.min(before.fastestWinSec ?? timeSec, timeSec) : before.fastestWinSec,
    streak,
    bestStreak: Math.max(before.bestStreak, streak),
  };
  return {
    records: { version: 1, maps: { ...records.maps, [mapId]: record } },
    outcome: { record, newFastest, newBestStreak: streak >= 2 && streak > before.bestStreak },
  };
}

/** The stored records, or null when the file is there but could not be read (then leave it be). */
export async function loadRecords(store: KvStore): Promise<SkirmishRecords | null> {
  try {
    return parseRecords(await store.get(SKIRMISH_RECORDS_KEY));
  } catch {
    return null;
  }
}

export async function saveRecords(store: KvStore, records: SkirmishRecords): Promise<void> {
  await store.set(SKIRMISH_RECORDS_KEY, JSON.stringify(records));
}
