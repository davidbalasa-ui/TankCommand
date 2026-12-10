// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { GameServices, type GameServicesHost } from '../../src/game/services';
import { MemoryKvStore } from '../../src/platform/kv';
import { saveFileForPlayer } from '../../src/platform/playerFiles';
import { decodeSave, encodeSave } from '../../src/platform/saves';
import { SettingsStore } from '../../src/platform/settings';
import { createWorld } from '../../src/sim/world';
import type { WorldState } from '../../src/sim/types';

const open: GameServices[] = [];

afterEach(() => {
  for (const services of open.splice(0)) {
    services.dispose();
  }
});

function harness(options: { inMatch: boolean; allows?: boolean; failAutosave?: boolean }) {
  let world: WorldState = createWorld(3);
  const files: Array<{ name: string; text: string }> = [];
  const notices: string[] = [];
  const loaded: WorldState[] = [];
  const kv = new MemoryKvStore();
  if (options.failAutosave) {
    kv.set = () => Promise.reject(new Error('disk on fire'));
  }
  const host: GameServicesHost = {
    getWorld: () => world,
    loadWorld: (next) => {
      world = next;
      loaded.push(next);
    },
    matchSetup: () => ({ map: 'kept' }),
    currentScreen: () => (options.inMatch ? 'inGame' : 'title'),
    inMatch: () => options.inMatch,
    setCameraTarget: () => undefined,
    setSimSpeed: () => undefined,
    getSimSpeed: () => 1,
    freezeReport: () => null,
    applySettings: () => undefined,
    allowsSave: () => options.allows ?? true,
  };
  const services = new GameServices(host, {
    kv,
    settings: new SettingsStore(null),
    mount: document.body,
    saveFile: (name, text) => {
      files.push({ name, text });
      return Promise.resolve({ ok: true, where: `Documents/TankCommand/${name}` });
    },
    notice: (text) => {
      notices.push(text);
    },
  });
  open.push(services);
  return {
    services,
    files,
    notices,
    loaded,
    setWorld: (next: WorldState) => {
      world = next;
    },
  };
}

describe('export a save the player can reach', () => {
  it('in a match: writes the running match with its setup and says where', async () => {
    const h = harness({ inMatch: true });
    h.services.beginMatch();
    const result = await h.services.exportSaveFile();
    expect(result.status).toBe('ok');
    expect(result.message).toMatch(/Documents\/TankCommand\/tankcommand-save-.*\.json/);
    const decoded = decodeSave(h.files[0]?.text ?? '');
    expect(decoded.ok && decoded.meta.skirmish).toEqual({ map: 'kept' });
  });

  it('on the title: exports the game Continue would load, never the title backdrop', async () => {
    const h = harness({ inMatch: false });
    expect((await h.services.exportSaveFile()).status).toBe('error');
    expect(h.files).toEqual([]);
    h.services.beginMatch();
    h.setWorld(createWorld(9));
    await h.services.quitSave();
    h.setWorld(createWorld(1));
    expect((await h.services.exportSaveFile()).status).toBe('ok');
    const decoded = decodeSave(h.files[0]?.text ?? '');
    expect(decoded.ok && decoded.world.seed).toBe(9);
  });

  it('on Android writes to Documents/TankCommand, falling back to the app folder on old Android', async () => {
    const writes: string[] = [];
    const ok = await saveFileForPlayer('a.json', '{}', {
      isNative: () => true,
      fs: {
        writeFile: (options) => {
          writes.push(`${String(options.directory)}:${options.path}:${String(options.recursive)}`);
          return Promise.resolve({ uri: '' });
        },
      },
    });
    expect(ok).toEqual({ ok: true, where: 'Documents/TankCommand/a.json' });
    expect(writes).toEqual(['DOCUMENTS:TankCommand/a.json:true']);
    const old = await saveFileForPlayer('a.json', '{}', {
      isNative: () => true,
      fs: {
        writeFile: (options) => (options.directory === 'DOCUMENTS' ? Promise.reject(new Error('permission')) : Promise.resolve({ uri: '' })),
      },
    });
    expect(old).toEqual({ ok: true, where: 'Android/data/com.davidbalasa.tankcommand/files/a.json' });
  });
});

describe('full-game saves stay locked', () => {
  it('an imported save of locked content is refused and not stored', async () => {
    const h = harness({ inMatch: false, allows: false });
    const text = encodeSave(createWorld(4), { gameVersion: '1.0.0', savedAtIso: new Date().toISOString() });
    const result = await h.services.importSave(text);
    expect(result.status).toBe('locked');
    expect(h.loaded).toEqual([]);
    expect((await h.services.listSaveSlots()).every((slot) => slot.status === 'missing')).toBe(true);
  });
});

describe('autosave failures are said', () => {
  it('a failed autosave records the error and tells the player once', async () => {
    const h = harness({ inMatch: true, failAutosave: true });
    h.services.beginMatch();
    await h.services.requestAutosave();
    await h.services.requestAutosave();
    expect(h.services.lastSaveOutcome()?.status).toBe('error');
    expect(h.notices).toHaveLength(1);
    expect(h.notices[0]).toMatch(/Autosave failed/);
  });
});
