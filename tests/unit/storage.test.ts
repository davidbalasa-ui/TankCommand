import { describe, expect, it, vi } from 'vitest';

// Settings keys go to Preferences; nothing here uses them, but the import must load.
vi.mock('@capacitor/preferences', () => ({
  Preferences: {
    get: () => Promise.resolve({ value: null }),
    set: () => Promise.resolve(),
    remove: () => Promise.resolve(),
    keys: () => Promise.resolve({ keys: [] }),
  },
}));

import { MemoryKvStore, NativeKvStore, type KvStore, type NativeFs } from '../../src/platform/kv';
import {
  PROGRESS_BACKUP_KEY,
  PROGRESS_KEY,
  ProgressStore,
  emptyProgress,
  loadProgressState,
  missionStatus,
  recordWin,
} from '../../src/platform/progress';
import { medalFor, parTimeSec } from '../../src/platform/medals';
import { emptyRecords, parseRecords, recordSkirmish } from '../../src/platform/skirmishRecords';

/**
 * A stand-in for @capacitor/filesystem 8 on Android, with the behaviour that matters: writeFile
 * fails without `recursive: true` when the folder is missing (the plugin's "Missing parent
 * directory" error), and rename will not replace an existing file.
 */
class FakeFs {
  readonly files = new Map<string, string>();
  readonly dirs = new Set<string>();
  failWrites = false;
  failReadOf: string | null = null;

  private parent(path: string): string {
    return path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : '';
  }

  readFile = (options: { path: string }): Promise<{ data: string }> => {
    const data = this.files.get(options.path);
    if (data === undefined || options.path === this.failReadOf) {
      return Promise.reject(new Error('File does not exist'));
    }
    return Promise.resolve({ data });
  };

  writeFile = (options: { path: string; data: string; recursive?: boolean }): Promise<{ uri: string }> => {
    if (this.failWrites) {
      return Promise.reject(new Error('No space left on device'));
    }
    const dir = this.parent(options.path);
    if (dir && !this.dirs.has(dir)) {
      if (!options.recursive) {
        return Promise.reject(new Error('Missing parent directory – possibly recursive=false was passed'));
      }
      this.dirs.add(dir);
    }
    this.files.set(options.path, options.data);
    return Promise.resolve({ uri: options.path });
  };

  rename = (options: { from: string; to: string }): Promise<void> => {
    const data = this.files.get(options.from);
    if (data === undefined || this.files.has(options.to)) {
      return Promise.reject(new Error('Destination exists'));
    }
    this.files.delete(options.from);
    this.files.set(options.to, data);
    return Promise.resolve();
  };

  deleteFile = (options: { path: string }): Promise<void> => {
    if (!this.files.delete(options.path)) {
      return Promise.reject(new Error('File does not exist'));
    }
    return Promise.resolve();
  };

  stat = (options: { path: string }): Promise<{ type: string }> =>
    this.files.has(options.path) ? Promise.resolve({ type: 'file' }) : Promise.reject(new Error('File does not exist'));

  readdir = (): Promise<{ files: Array<{ name: string }> }> =>
    Promise.resolve({ files: [...this.files.keys()].map((path) => ({ name: path.slice(path.lastIndexOf('/') + 1) })) });
}

function nativeStore(fs: FakeFs): NativeKvStore {
  return new NativeKvStore(fs as unknown as NativeFs);
}

describe('Android save files', () => {
  it('the first write on a fresh install creates the saves folder', async () => {
    const fs = new FakeFs();
    const kv = nativeStore(fs);
    await kv.set('save:manual-1', 'hello');
    expect(await kv.get('save:manual-1')).toBe('hello');
    expect(fs.files.has('saves/save:manual-1.json')).toBe(true);
    expect(fs.files.has('saves/save:manual-1.json.tmp')).toBe(false);
  });

  it('a second write replaces the file through the temp copy', async () => {
    const fs = new FakeFs();
    const kv = nativeStore(fs);
    await kv.set('progress.campaign', 'one');
    await kv.set('progress.campaign', 'two');
    expect(await kv.get('progress.campaign')).toBe('two');
    expect([...fs.files.keys()].filter((key) => key.endsWith('.tmp'))).toEqual([]);
  });

  it('a failed write is thrown (never silent) and leaves the old file whole', async () => {
    const fs = new FakeFs();
    const kv = nativeStore(fs);
    await kv.set('progress.campaign', 'kept');
    fs.failWrites = true;
    await expect(kv.set('progress.campaign', 'lost')).rejects.toThrow();
    expect(await kv.get('progress.campaign')).toBe('kept');
  });

  it('a missing file reads as null; a file that exists but cannot be read throws', async () => {
    const fs = new FakeFs();
    const kv = nativeStore(fs);
    expect(await kv.get('nothing')).toBeNull();
    await kv.set('progress.campaign', 'x');
    fs.failReadOf = 'saves/progress.campaign.json';
    await expect(kv.get('progress.campaign')).rejects.toThrow();
  });

  it('a write cut off after the old file went reads the temp copy', async () => {
    const fs = new FakeFs();
    fs.dirs.add('saves');
    fs.files.set('saves/progress.campaign.json.tmp', 'newest');
    expect(await nativeStore(fs).get('progress.campaign')).toBe('newest');
  });
});

class FailingReads extends MemoryKvStore {
  failing = true;
  override get(key: string): Promise<string | null> {
    return this.failing ? Promise.reject(new Error('I/O error')) : super.get(key);
  }
}

describe('campaign progress kept safe', () => {
  const won = recordWin(emptyProgress(), 'mission.human.1', 300, 'hard');

  it('writes a backup copy and recovers from a damaged main copy', async () => {
    const kv: KvStore = new MemoryKvStore();
    const store = new ProgressStore(kv);
    await store.save(won);
    expect(await kv.get(PROGRESS_BACKUP_KEY)).toBe(await kv.get(PROGRESS_KEY));
    await kv.set(PROGRESS_KEY, '{"completed": {"mission.hu');
    const loaded = await loadProgressState(kv);
    expect(loaded.source).toBe('backup');
    expect(loaded.progress.completed['mission.human.1']?.wins).toBe(1);
  });

  it('never writes an empty start over a copy it could not read', async () => {
    const kv = new FailingReads();
    kv.failing = false;
    await new ProgressStore(kv).save(won);
    kv.failing = true;
    const store = new ProgressStore(kv);
    const loaded = await store.load();
    expect(loaded.source).toBe('unreadable');
    const another = recordWin(emptyProgress(), 'mission.human.2', 400);
    await expect(store.save(another)).rejects.toThrow(/not overwritten/);
    kv.failing = false;
    // The next save reads again and merges in what was there.
    const saved = await store.save(another);
    expect(Object.keys(saved.completed).sort()).toEqual(['mission.human.1', 'mission.human.2']);
  });

  it('an unknown mission id is locked, not open', () => {
    expect(missionStatus(emptyProgress(), [{ id: 'a', order: 1 }], 'nope')).toBe('locked');
    expect(missionStatus(emptyProgress(), [{ id: 'a', order: 1 }], 'a')).toBe('open');
  });
});

describe('mission medals', () => {
  const story = { campaign: 'human' as const, order: 1 };
  it('follow difficulty, and beating par lifts one step', () => {
    const par = parTimeSec(story);
    expect(medalFor(undefined, story)).toBeNull();
    expect(medalFor({ wins: 1, bestTimeSec: par + 60, bestDifficulty: 'easy' }, story)).toBe('bronze');
    expect(medalFor({ wins: 1, bestTimeSec: par - 60, bestDifficulty: 'easy' }, story)).toBe('silver');
    expect(medalFor({ wins: 1, bestTimeSec: par + 60, bestDifficulty: 'normal' }, story)).toBe('silver');
    expect(medalFor({ wins: 1, bestTimeSec: par - 60 }, story)).toBe('gold');
    expect(medalFor({ wins: 1, bestTimeSec: par * 3, bestDifficulty: 'hard' }, story)).toBe('gold');
  });
  it('training: a win is silver, under par is gold; a time limit sets par', () => {
    const lesson = { campaign: 'training' as const, order: 2 };
    expect(medalFor({ wins: 1, bestTimeSec: 1000 }, lesson)).toBe('silver');
    expect(medalFor({ wins: 1, bestTimeSec: 100 }, lesson)).toBe('gold');
    expect(parTimeSec({ campaign: 'human', order: 9, timeLimitSec: 1000 })).toBe(600);
  });
});

describe('skirmish records', () => {
  it('count wins, fastest win and streaks per map', () => {
    let records = emptyRecords();
    let step = recordSkirmish(records, 'map.a', true, 600);
    records = step.records;
    expect(step.outcome.newFastest).toBe(false);
    step = recordSkirmish(records, 'map.a', true, 500);
    records = step.records;
    expect(step.outcome).toMatchObject({ newFastest: true, newBestStreak: true });
    step = recordSkirmish(records, 'map.a', false, 900);
    records = step.records;
    expect(records.maps['map.a']).toEqual({ played: 3, wins: 2, fastestWinSec: 500, streak: 0, bestStreak: 2 });
    expect(parseRecords(JSON.stringify(records))).toEqual(records);
    expect(parseRecords('garbage')).toEqual(emptyRecords());
  });
});
