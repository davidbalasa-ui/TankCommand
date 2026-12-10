import { Capacitor } from '@capacitor/core';
import { Directory, Encoding, Filesystem } from '@capacitor/filesystem';
import { Preferences } from '@capacitor/preferences';

export interface KvStore {
  get(key: string): Promise<string | null>;
  set(key: string, value: string): Promise<void>;
  remove(key: string): Promise<void>;
  keys(): Promise<string[]>;
}

export class StorageFullError extends Error {
  constructor(message = 'Storage is full') {
    super(message);
    this.name = 'StorageFullError';
  }
}

function toError(error: unknown): Error {
  if (error instanceof Error) {
    return error;
  }
  return new Error(String(error));
}

export class MemoryKvStore implements KvStore {
  private readonly data = new Map<string, string>();

  get(key: string): Promise<string | null> {
    return Promise.resolve(this.data.get(key) ?? null);
  }

  set(key: string, value: string): Promise<void> {
    this.data.set(key, value);
    return Promise.resolve();
  }

  remove(key: string): Promise<void> {
    this.data.delete(key);
    return Promise.resolve();
  }

  keys(): Promise<string[]> {
    return Promise.resolve([...this.data.keys()].sort());
  }
}

function isQuotaError(error: unknown): boolean {
  if (error instanceof DOMException && (error.name === 'QuotaExceededError' || error.code === 22)) {
    return true;
  }
  if (error instanceof Error) {
    return (
      error.name === 'QuotaExceededError' || error.message.toLowerCase().includes('quota')
    );
  }
  return false;
}

export class WebKvStore implements KvStore {
  private readonly storage: Storage;

  constructor(storage?: Storage) {
    this.storage = storage ?? globalThis.localStorage;
  }

  get(key: string): Promise<string | null> {
    try {
      return Promise.resolve(this.storage.getItem(key));
    } catch (error) {
      return Promise.reject(toError(error));
    }
  }

  set(key: string, value: string): Promise<void> {
    try {
      this.storage.setItem(key, value);
      return Promise.resolve();
    } catch (error) {
      if (isQuotaError(error)) {
        return Promise.reject(new StorageFullError());
      }
      return Promise.reject(toError(error));
    }
  }

  remove(key: string): Promise<void> {
    try {
      this.storage.removeItem(key);
      return Promise.resolve();
    } catch (error) {
      return Promise.reject(toError(error));
    }
  }

  keys(): Promise<string[]> {
    try {
      const result: string[] = [];
      for (let i = 0; i < this.storage.length; i += 1) {
        const key = this.storage.key(i);
        if (key !== null) {
          result.push(key);
        }
      }
      return Promise.resolve(result);
    } catch (error) {
      return Promise.reject(toError(error));
    }
  }
}

const SETTINGS_PREFIX = 'setting.';

const TEMP_SUFFIX = '.tmp';

/** The part of the Filesystem plugin the store uses (injectable for tests). */
export type NativeFs = Pick<typeof Filesystem, 'readFile' | 'writeFile' | 'rename' | 'deleteFile' | 'readdir' | 'stat'>;

function nativeWriteError(error: unknown): Error {
  const failure = toError(error);
  return /no space|ENOSPC|disk full|storage full/i.test(failure.message) ? new StorageFullError() : failure;
}

export class NativeKvStore implements KvStore {
  private readonly fs: NativeFs;

  constructor(fs: NativeFs = Filesystem) {
    this.fs = fs;
  }

  /**
   * Null only when the file is not there. A file that exists but cannot be read throws, so the
   * caller can tell "nothing saved yet" from "could not read it" and never overwrites real data
   * with an empty start.
   */
  async get(key: string): Promise<string | null> {
    if (key.startsWith(SETTINGS_PREFIX)) {
      const result = await Preferences.get({ key });
      return result.value;
    }
    const path = `saves/${key}.json`;
    try {
      const result = await this.fs.readFile({ path, directory: Directory.Data, encoding: Encoding.UTF8 });
      return typeof result.data === 'string' ? result.data : null;
    } catch (error) {
      if (!(await this.exists(path))) {
        // A write that stopped between removing the old file and the rename left only the temp copy.
        return this.readTemp(path);
      }
      throw toError(error);
    }
  }

  private async exists(path: string): Promise<boolean> {
    try {
      await this.fs.stat({ path, directory: Directory.Data });
      return true;
    } catch {
      return false;
    }
  }

  private async readTemp(path: string): Promise<string | null> {
    try {
      const result = await this.fs.readFile({ path: `${path}${TEMP_SUFFIX}`, directory: Directory.Data, encoding: Encoding.UTF8 });
      return typeof result.data === 'string' ? result.data : null;
    } catch {
      return null;
    }
  }

  /**
   * Writes the whole file to `<key>.json.tmp` first (creating the saves folder on the first write:
   * the plugin does not make parent folders unless asked), then renames it over `<key>.json`, so
   * a kill or a full disk mid-write leaves the old file whole. Where the rename cannot replace an
   * existing file, the old file is removed first; the temp copy is then the safe one until the
   * rename lands. A failure is thrown to the caller, never swallowed.
   */
  async set(key: string, value: string): Promise<void> {
    if (key.startsWith(SETTINGS_PREFIX)) {
      await Preferences.set({ key, value });
      return;
    }
    const path = `saves/${key}.json`;
    const temp = `${path}${TEMP_SUFFIX}`;
    try {
      await this.fs.writeFile({
        path: temp,
        directory: Directory.Data,
        data: value,
        encoding: Encoding.UTF8,
        recursive: true,
      });
    } catch (error) {
      throw nativeWriteError(error);
    }
    try {
      await this.fs.rename({ from: temp, to: path, directory: Directory.Data, toDirectory: Directory.Data });
      return;
    } catch {
      // Some Android versions will not rename over an existing file: remove it and try again.
    }
    try {
      await this.fs.deleteFile({ path, directory: Directory.Data });
    } catch {
      // Not there: nothing to remove.
    }
    try {
      await this.fs.rename({ from: temp, to: path, directory: Directory.Data, toDirectory: Directory.Data });
    } catch (error) {
      throw nativeWriteError(error);
    }
  }

  async remove(key: string): Promise<void> {
    if (key.startsWith(SETTINGS_PREFIX)) {
      await Preferences.remove({ key });
      return;
    }
    try {
      await this.fs.deleteFile({
        path: `saves/${key}.json`,
        directory: Directory.Data,
      });
    } catch {
      return;
    }
  }

  async keys(): Promise<string[]> {
    if (!Capacitor.isNativePlatform()) {
      return [];
    }

    const result: string[] = [];
    try {
      const listing = await this.fs.readdir({
        path: 'saves',
        directory: Directory.Data,
      });
      const entries = listing.files as unknown as Array<string | { name: string }>;
      for (const entry of entries) {
        const name = typeof entry === 'string' ? entry : entry.name;
        if (name.endsWith('.json')) {
          result.push(name.slice(0, -5));
        }
      }
    } catch {
      // The saves directory may not exist yet.
    }

    const preferences = await Preferences.keys();
    result.push(...preferences.keys);
    return result;
  }
}

/** localStorage, or null where the browser blocks it (all cookies blocked, a sandboxed frame). */
function usableLocalStorage(): Storage | null {
  try {
    const storage = globalThis.localStorage;
    storage.getItem('setting.probe');
    return storage;
  } catch {
    return null;
  }
}

export function createKvStore(): KvStore {
  if (Capacitor.isNativePlatform()) {
    return new NativeKvStore();
  }
  // Blocked storage: play on with memory only rather than hang on the boot logo.
  const storage = usableLocalStorage();
  return storage ? new WebKvStore(storage) : new MemoryKvStore();
}
