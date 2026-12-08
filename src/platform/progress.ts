import type { KvStore } from './kv';

export type CampaignId = 'training' | 'human' | 'alien';

/** Campaign difficulty, chosen on the campaign screen and kept with the progress. */
export type CampaignDifficulty = 'easy' | 'normal' | 'hard';

const DIFFICULTIES: readonly CampaignDifficulty[] = ['easy', 'normal', 'hard'];

export interface MissionRecord {
  bestTimeSec: number;
  wins: number;
  /** The hardest difficulty the mission has been won on (absent in progress saved before difficulty). */
  bestDifficulty?: CampaignDifficulty;
}

export interface CampaignProgress {
  version: 1;
  completed: Record<string, MissionRecord>;
  difficulty: CampaignDifficulty;
}

export const PROGRESS_KEY = 'progress.campaign';
/** A second copy, written after every save of the main one, for when the main one is damaged. */
export const PROGRESS_BACKUP_KEY = 'progress.campaign.bak';

export function emptyProgress(): CampaignProgress {
  return { version: 1, completed: {}, difficulty: 'normal' };
}

function isDifficulty(value: unknown): value is CampaignDifficulty {
  return typeof value === 'string' && (DIFFICULTIES as readonly string[]).includes(value);
}

export function parseProgress(raw: string | null): CampaignProgress {
  return (raw ? tryParseProgress(raw) : null) ?? emptyProgress();
}

/** The progress in `raw`, or null when it is not progress at all (damaged or cut short). */
export function tryParseProgress(raw: string): CampaignProgress | null {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return null;
  }
  const completed = (value as { completed?: unknown }).completed;
  const difficulty = (value as { difficulty?: unknown }).difficulty;
  const result = emptyProgress();
  if (isDifficulty(difficulty)) {
    result.difficulty = difficulty;
  }
  if (typeof completed === 'object' && completed !== null) {
    for (const [id, entry] of Object.entries(completed)) {
      if (typeof entry !== 'object' || entry === null) {
        continue;
      }
      const e = entry as { bestTimeSec?: unknown; wins?: unknown; bestDifficulty?: unknown };
      if (typeof e.bestTimeSec === 'number' && typeof e.wins === 'number') {
        result.completed[id] = {
          bestTimeSec: e.bestTimeSec,
          wins: e.wins,
          ...(isDifficulty(e.bestDifficulty) ? { bestDifficulty: e.bestDifficulty } : {}),
        };
      }
    }
  }
  return result;
}

/** Where loaded progress came from: `unreadable` means a copy exists but could not be read. */
export type ProgressSource = 'main' | 'backup' | 'none' | 'unreadable';

export interface LoadedProgress {
  progress: CampaignProgress;
  source: ProgressSource;
}

async function readCopy(store: KvStore, key: string): Promise<{ progress: CampaignProgress | null; present: boolean; failed: boolean }> {
  let raw: string | null;
  try {
    raw = await store.get(key);
  } catch {
    return { progress: null, present: true, failed: true };
  }
  if (raw === null || raw === '') {
    return { progress: null, present: false, failed: false };
  }
  return { progress: tryParseProgress(raw), present: true, failed: false };
}

/**
 * Reads the progress: the main copy, else the backup (a damaged or half-written main copy).
 * When a copy exists but neither can be read, the source is `unreadable` and the progress is
 * empty for now: ProgressStore then reads again before it writes, and never writes an empty
 * start over a file it could not read.
 */
export async function loadProgressState(store: KvStore): Promise<LoadedProgress> {
  const main = await readCopy(store, PROGRESS_KEY);
  if (main.progress) {
    return { progress: main.progress, source: 'main' };
  }
  const backup = await readCopy(store, PROGRESS_BACKUP_KEY);
  if (backup.progress) {
    return { progress: backup.progress, source: 'backup' };
  }
  // Damaged text in both copies can never be read: only a failed read is worth waiting for.
  const unreadable = main.failed || backup.failed;
  return { progress: emptyProgress(), source: unreadable ? 'unreadable' : 'none' };
}

export async function loadProgress(store: KvStore): Promise<CampaignProgress> {
  return (await loadProgressState(store)).progress;
}

/** Writes the main copy, then the backup. A failure is thrown to the caller. */
export async function saveProgress(store: KvStore, progress: CampaignProgress): Promise<void> {
  const text = JSON.stringify(progress);
  await store.set(PROGRESS_KEY, text);
  await store.set(PROGRESS_BACKUP_KEY, text);
}

/**
 * The campaign progress on the device, kept safe: two copies, a damaged main copy recovered from
 * the backup, and no overwrite of a copy that could not be read (it is read again first, and what
 * it holds is merged in).
 */
export class ProgressStore {
  private readonly store: KvStore;
  private unreadable = false;
  /** Saves run one after another, so an older copy never lands after a newer one. */
  private queue: Promise<unknown> = Promise.resolve();

  constructor(store: KvStore) {
    this.store = store;
  }

  async load(): Promise<LoadedProgress> {
    const loaded = await loadProgressState(this.store);
    this.unreadable = loaded.source === 'unreadable';
    return loaded;
  }

  /** Saves `progress` and returns what was written (with anything recovered merged in). */
  save(progress: CampaignProgress): Promise<CampaignProgress> {
    const job = async (): Promise<CampaignProgress> => {
      let next = progress;
      if (this.unreadable) {
        const again = await this.load();
        if (this.unreadable) {
          throw new Error('The saved progress could not be read, so it was not overwritten.');
        }
        next = mergeProgress(progress, again.progress);
      }
      await saveProgress(this.store, next);
      return next;
    };
    const run = this.queue.then(job, job);
    this.queue = run.catch(() => undefined);
    return run;
  }
}

function harder(a: CampaignDifficulty | undefined, b: CampaignDifficulty): CampaignDifficulty {
  return a !== undefined && DIFFICULTIES.indexOf(a) > DIFFICULTIES.indexOf(b) ? a : b;
}

export function recordWin(
  progress: CampaignProgress,
  missionId: string,
  timeSec: number,
  difficulty: CampaignDifficulty = 'normal',
): CampaignProgress {
  const previous = progress.completed[missionId];
  return {
    ...progress,
    completed: {
      ...progress.completed,
      [missionId]: {
        bestTimeSec: previous ? Math.min(previous.bestTimeSec, timeSec) : timeSec,
        wins: (previous?.wins ?? 0) + 1,
        // A win recorded before difficulty existed was a Normal win.
        bestDifficulty: harder(previous ? (previous.bestDifficulty ?? 'normal') : undefined, difficulty),
      },
    },
  };
}

export function setCampaignDifficulty(progress: CampaignProgress, difficulty: CampaignDifficulty): CampaignProgress {
  return { ...progress, difficulty };
}

// A mission is open when it is first in its campaign or the one before it has been won.
export function missionStatus(
  progress: CampaignProgress,
  missions: ReadonlyArray<{ id: string; order: number }>,
  id: string,
): 'locked' | 'open' | 'done' {
  if (progress.completed[id]) {
    return 'done';
  }
  const index = missions.findIndex((mission) => mission.id === id);
  if (index < 0) {
    return 'locked';
  }
  if (index === 0) {
    return 'open';
  }
  const before = missions[index - 1];
  return before && progress.completed[before.id] ? 'open' : 'locked';
}

/**
 * Combines two copies of the campaign progress (this device and the cloud) so nothing is lost:
 * every mission won on either side stays won, with the best time, the most wins and the hardest
 * difficulty of the two. The chosen difficulty follows `preferred` (this device).
 */
export function mergeProgress(preferred: CampaignProgress, other: CampaignProgress): CampaignProgress {
  const completed: Record<string, MissionRecord> = { ...other.completed };
  for (const [id, mine] of Object.entries(preferred.completed)) {
    const theirs = completed[id];
    if (!theirs) {
      completed[id] = mine;
      continue;
    }
    const best = harder(theirs.bestDifficulty ?? 'normal', mine.bestDifficulty ?? 'normal');
    completed[id] = {
      bestTimeSec: Math.min(mine.bestTimeSec, theirs.bestTimeSec),
      wins: Math.max(mine.wins, theirs.wins),
      ...(mine.bestDifficulty !== undefined || theirs.bestDifficulty !== undefined ? { bestDifficulty: best } : {}),
    };
  }
  return { version: 1, completed, difficulty: preferred.difficulty };
}

/** How far the progress goes: missions won (used to settle cloud save conflicts). */
export function progressScore(progress: CampaignProgress): number {
  return Object.keys(progress.completed).length;
}

/** Same progress (order of missions does not matter). */
export function sameProgress(a: CampaignProgress, b: CampaignProgress): boolean {
  const ids = new Set([...Object.keys(a.completed), ...Object.keys(b.completed)]);
  if (a.difficulty !== b.difficulty) {
    return false;
  }
  for (const id of ids) {
    const x = a.completed[id];
    const y = b.completed[id];
    if (!x || !y || x.bestTimeSec !== y.bestTimeSec || x.wins !== y.wins || x.bestDifficulty !== y.bestDifficulty) {
      return false;
    }
  }
  return true;
}
