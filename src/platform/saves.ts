import type { WorldState } from '../sim/types';
import {
  canonicalJson,
  fnv1aHex,
  payloadToWorld,
  worldToPayload,
} from '../sim/world';
import type { KvStore } from './kv';
import { StorageFullError } from './kv';

export interface SaveMeta {
  gameVersion: string;
  savedAtIso: string;
  /** Which match the save belongs to, so the saves of a finished match can be cleared. */
  matchId?: string;
  /** How a skirmish was set up (the app's own record), so Restart can rebuild it after a load. */
  skirmish?: unknown;
}

/** Extra facts stored beside the world in a save's envelope (outside the checksummed payload). */
export interface SaveExtras {
  matchId?: string;
  skirmish?: unknown;
}

function extrasOf(meta: SaveExtras): SaveExtras {
  return {
    ...(meta.matchId ? { matchId: meta.matchId } : {}),
    ...(meta.skirmish !== undefined ? { skirmish: meta.skirmish } : {}),
  };
}

export type DecodeFailureReason = 'corrupt' | 'checksum' | 'incompatible' | 'not-a-save';

export type DecodeSaveResult =
  | { ok: true; world: WorldState; meta: SaveMeta }
  | { ok: false; reason: DecodeFailureReason };

export interface LoadedSave {
  world: WorldState;
  meta: SaveMeta;
}

export type LoadSaveResult =
  | { status: 'ok'; save: LoadedSave }
  | { status: 'missing' }
  | { status: 'corrupt' }
  | { status: 'incompatible' };

export type ImportSaveResult =
  | { status: 'ok'; save: LoadedSave }
  | { status: 'invalid' }
  | { status: 'incompatible' };

export const CURRENT_SAVE_SCHEMA = 1;
export const migrations: Record<number, (payload: unknown) => unknown> = {};

const AUTO_CURSOR_KEY = 'saveMeta:autoCursor';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

export function encodeSave(world: WorldState, meta: SaveMeta): string {
  const payload = worldToPayload(world);
  const checksum = fnv1aHex(canonicalJson(payload));
  return JSON.stringify({
    format: 'tcsave',
    schema: CURRENT_SAVE_SCHEMA,
    gameVersion: meta.gameVersion,
    savedAtIso: meta.savedAtIso,
    ...extrasOf(meta),
    checksum,
    payload,
  });
}

export function decodeSave(text: string): DecodeSaveResult {
  try {
    const parsed: unknown = JSON.parse(text);
    if (!isRecord(parsed)) {
      return { ok: false, reason: 'not-a-save' };
    }
    if (parsed.format !== 'tcsave') {
      return { ok: false, reason: 'not-a-save' };
    }

    const schema = parsed.schema;
    if (typeof schema !== 'number' || !Number.isInteger(schema)) {
      return { ok: false, reason: 'corrupt' };
    }
    if (schema > CURRENT_SAVE_SCHEMA) {
      return { ok: false, reason: 'incompatible' };
    }

    // The checksum was taken over the payload as written, so check it before any migration.
    let payload: unknown = parsed.payload;
    const checksum = parsed.checksum;
    if (typeof checksum !== 'string') {
      return { ok: false, reason: 'corrupt' };
    }
    if (fnv1aHex(canonicalJson(payload)) !== checksum) {
      return { ok: false, reason: 'checksum' };
    }

    let version = schema;
    while (version < CURRENT_SAVE_SCHEMA) {
      const migrate = migrations[version];
      if (!migrate) {
        return { ok: false, reason: 'incompatible' };
      }
      payload = migrate(payload);
      version += 1;
    }

    const world = payloadToWorld(payload);
    if (!world) {
      return { ok: false, reason: 'corrupt' };
    }

    const gameVersion = parsed.gameVersion;
    const savedAtIso = parsed.savedAtIso;
    if (typeof gameVersion !== 'string' || typeof savedAtIso !== 'string') {
      return { ok: false, reason: 'corrupt' };
    }

    const matchId = typeof parsed.matchId === 'string' ? parsed.matchId : undefined;
    return {
      ok: true,
      world,
      meta: { gameVersion, savedAtIso, ...extrasOf({ matchId, skirmish: isRecord(parsed.skirmish) ? parsed.skirmish : undefined }) },
    };
  } catch {
    return { ok: false, reason: 'corrupt' };
  }
}

export interface SaveManagerOptions {
  maxBytes?: number;
  gameVersion?: string;
  now?: () => Date;
}

const encoder = new TextEncoder();

function byteLength(text: string): number {
  return encoder.encode(text).byteLength;
}

export class SaveManager {
  private readonly kv: KvStore;
  private readonly maxBytes: number;
  private readonly gameVersion: string;
  private readonly now: () => Date;
  private readonly bytes = new Map<string, number>();
  private totalBytes = 0;
  private loading: Promise<void> | null = null;
  private autoCursor = 0;
  private lastAutoSlot: string | null = null;

  constructor(kv: KvStore, options: SaveManagerOptions = {}) {
    this.kv = kv;
    this.maxBytes = options.maxBytes ?? 5 * 1024 * 1024;
    this.gameVersion = options.gameVersion ?? '0.1.0';
    this.now = options.now ?? (() => new Date());
  }

  async save(slot: string, world: WorldState, extras: SaveExtras = {}): Promise<void> {
    await this.ensureLoaded();
    const text = encodeSave(world, {
      gameVersion: this.gameVersion,
      savedAtIso: this.now().toISOString(),
      ...extrasOf(extras),
    });
    const key = this.key(slot);
    const size = byteLength(text);
    const previous = this.bytes.get(key) ?? 0;

    if (this.totalBytes - previous + size > this.maxBytes) {
      throw new StorageFullError();
    }

    await this.kv.set(key, text);
    this.bytes.set(key, size);
    this.totalBytes = this.totalBytes - previous + size;
  }

  async load(slot: string): Promise<LoadSaveResult> {
    let text: string | null;
    try {
      text = await this.kv.get(this.key(slot));
    } catch {
      // The file is there but cannot be read.
      return { status: 'corrupt' };
    }
    if (text === null) {
      return { status: 'missing' };
    }
    const decoded = decodeSave(text);
    if (!decoded.ok) {
      return decoded.reason === 'incompatible'
        ? { status: 'incompatible' }
        : { status: 'corrupt' };
    }
    return {
      status: 'ok',
      save: {
        world: decoded.world,
        meta: decoded.meta,
      },
    };
  }

  async listSlots(): Promise<string[]> {
    await this.ensureLoaded();
    return [...this.bytes.keys()]
      .filter((key) => key.startsWith('save:'))
      .map((key) => key.slice('save:'.length))
      .sort();
  }

  /** Deletes a slot; a missing slot is not an error. */
  async remove(slot: string): Promise<void> {
    await this.ensureLoaded();
    const key = this.key(slot);
    await this.kv.remove(key);
    this.totalBytes -= this.bytes.get(key) ?? 0;
    this.bytes.delete(key);
    if (this.lastAutoSlot === slot) {
      this.lastAutoSlot = null;
    }
  }

  /** Writes the next slot of the autosave rotation and returns which one it was. */
  async autosave(world: WorldState, extras: SaveExtras = {}): Promise<string> {
    await this.ensureLoaded();
    const slot = `auto-${this.autoCursor % 3}`;
    await this.save(slot, world, extras);
    this.lastAutoSlot = slot;
    this.autoCursor = (this.autoCursor + 1) % 3;
    await this.kv.set(AUTO_CURSOR_KEY, String(this.autoCursor));
    return slot;
  }

  async latestAutosaveSlot(): Promise<string | null> {
    await this.ensureLoaded();
    const slots = (await this.listSlots()).filter((slot) => slot.startsWith('auto-'));
    if (slots.length === 0) {
      return null;
    }

    if (this.lastAutoSlot && slots.includes(this.lastAutoSlot)) {
      return this.lastAutoSlot;
    }

    let latestSlot: string | null = null;
    let latestIso = '';
    for (const slot of slots) {
      const loaded = await this.load(slot);
      if (loaded.status !== 'ok') {
        continue;
      }
      if (loaded.save.meta.savedAtIso > latestIso) {
        latestIso = loaded.save.meta.savedAtIso;
        latestSlot = slot;
      }
    }
    return latestSlot;
  }

  async latestAutosave(): Promise<LoadedSave | null> {
    const slot = await this.latestAutosaveSlot();
    if (!slot) {
      return null;
    }
    const loaded = await this.load(slot);
    return loaded.status === 'ok' ? loaded.save : null;
  }

  async exportSlot(slot: string): Promise<string | null> {
    return this.kv.get(this.key(slot));
  }

  async importText(slot: string, text: string): Promise<ImportSaveResult> {
    const decoded = decodeSave(text);
    if (!decoded.ok) {
      return decoded.reason === 'incompatible'
        ? { status: 'incompatible' }
        : { status: 'invalid' };
    }
    await this.save(slot, decoded.world, extrasOf(decoded.meta));
    return {
      status: 'ok',
      save: { world: decoded.world, meta: decoded.meta },
    };
  }

  private key(slot: string): string {
    return `save:${slot}`;
  }

  /** Reads the sizes once; callers during that read wait for the same read. */
  private ensureLoaded(): Promise<void> {
    this.loading ??= this.readSizes();
    return this.loading;
  }

  private async readSizes(): Promise<void> {
    this.totalBytes = 0;
    this.bytes.clear();
    const keys = await this.kv.keys();
    for (const key of keys) {
      let text: string | null;
      try {
        text = await this.kv.get(key);
      } catch {
        // An unreadable file: it shows as corrupt when loaded; its size is unknown.
        continue;
      }
      if (text !== null) {
        const size = byteLength(text);
        this.bytes.set(key, size);
        this.totalBytes += size;
      }
    }
    let cursorText: string | null = null;
    try {
      cursorText = await this.kv.get(AUTO_CURSOR_KEY);
    } catch {
      cursorText = null;
    }
    if (cursorText !== null) {
      const cursor = Number(cursorText);
      if (Number.isInteger(cursor) && cursor >= 0 && cursor < 3) {
        this.autoCursor = cursor;
      }
    }
  }
}
