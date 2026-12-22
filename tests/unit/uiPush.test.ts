// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Hud, type HudContext } from '../../src/ui/hud';
import type { BuildItemView } from '../../src/ui/router';
import { InputController, type InputHost } from '../../src/ui/input';
import type { RenderView } from '../../src/render/renderer';
import { missionClock, clockText } from '../../src/ui/missionClock';
import { editionText, factionNames } from '../../src/ui/editionText';
import { loadBest, recordBest, starsFor } from '../../src/ui/results';
import { createScreens } from '../../src/ui/screens';
import { ScreenRouter, type RendererHandle, type ScreenContext } from '../../src/ui/router';
import { armConfirm } from '../../src/ui/widgets';
import type { MissionState } from '../../src/sim/triggers';
import type { WorldState } from '../../src/sim/types';
import { SIM_TICK_HZ } from '../../src/sim/constants';
import { makeWorld } from './simHelpers';

function missionWorld(tick: number, mission: Partial<MissionState> & { def: MissionState['def'] }): WorldState {
  const world = makeWorld(1, [
    { owner: 1, typeId: 'unit.test.tank', x: 0, z: 0 },
    { owner: 2, typeId: 'unit.test.tank', x: 50, z: 50 },
  ]);
  return {
    ...world,
    tick,
    mission: {
      humanSide: 1,
      fired: [],
      objectives: [{ id: 'hold', text: 'Hold the colony', kind: 'primary', status: 'active' }],
      messages: [],
      nextMessage: 1,
      tags: {},
      reveals: [],
      failReason: null,
      ...mission,
    },
  };
}

describe('mission clock', () => {
  it('[PUSH-01] a hold timer counts down to the trigger that completes the objective, with waves', () => {
    const spawn = { t: 'spawn' as const, side: 2, unitType: 'unit.test.tank', count: 2, x: 0, z: 0 };
    const def: MissionState['def'] = {
      id: 'm',
      timeLimitTicks: null,
      triggers: [
        { id: 'w1', when: { t: 'time', tick: 100 }, do: [spawn] },
        { id: 'w2', when: { t: 'time', tick: 200 }, do: [spawn] },
        { id: 'w3', when: { t: 'time', tick: 300 }, do: [spawn] },
        { id: 'held', when: { t: 'time', tick: 60 * SIM_TICK_HZ }, do: [{ t: 'setObjective', id: 'hold', status: 'done' }] },
      ] as MissionState['def']['triggers'],
    };
    const world = missionWorld(150, { def, fired: ['w1'] });
    const clock = missionClock(world);
    expect(clock?.kind).toBe('hold');
    expect(clock?.wave).toEqual({ n: 1, m: 3 });
    expect(clock?.secondsLeft).toBe(Math.ceil((60 * SIM_TICK_HZ - 150) / SIM_TICK_HZ));
    expect(clockText(clock!)).toMatch(/^Wave 1 of 3 · \d+:\d\d$/);
  });

  it('[PUSH-01] a mission time limit shows when there is no hold timer', () => {
    const def: MissionState['def'] = { id: 'm', timeLimitTicks: 120 * SIM_TICK_HZ, triggers: [] };
    const clock = missionClock(missionWorld(0, { def }));
    expect(clock).toMatchObject({ kind: 'limit', secondsLeft: 120, wave: null });
    expect(clockText(clock!)).toBe('2:00');
    expect(missionClock(missionWorld(0, { def: { ...def, timeLimitTicks: null } }))).toBeNull();
  });
});

describe('edition text', () => {
  it('[PUSH-02] Fun edition says Xylos wherever Classic says Terran', () => {
    expect(editionText('A Terran outpost. The Terrans crept back.', 'fun')).toBe('A Xylos outpost. The Xylos crept back.');
    expect(editionText('Terran Coalition', 'fun')).toBe('Xylos');
    expect(editionText('A Terran outpost.', 'classic')).toBe('A Terran outpost.');
    expect(editionText('Lancer down! Send an Outrider past the Bastion Guns.', 'fun')).toBe(
      'Manta down! Send a Shade past the Lance Bulbs.',
    );
    expect(editionText('The Coalition pad burns. Terran Coalition!', 'fun')).toBe('The Xylos pad burns. Xylos!');
    expect(editionText('Lancer down!', 'classic')).toBe('Lancer down!');
    expect(factionNames('fun').human).toBe('Xylos');
    expect(factionNames('classic').humanShort).toBe('Terran');
  });
});

describe('results', () => {
  it('[PUSH-03] stars come from winning, time and losses; a better run is a new best', () => {
    const quickClean = { timeSec: 300, kills: 10, lost: 1, built: 8, ore: 500 };
    expect(starsFor(true, quickClean, 600)).toBe(3);
    expect(starsFor(true, { ...quickClean, timeSec: 900 }, 600)).toBe(2);
    expect(starsFor(true, { ...quickClean, timeSec: 900, lost: 9 }, 600)).toBe(1);
    expect(starsFor(false, quickClean, 600)).toBe(0);
    const store = new Map<string, string>();
    const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
    expect(recordBest('m1', { timeSec: 500, stars: 2 }, storage)).toBe(true);
    expect(recordBest('m1', { timeSec: 600, stars: 2 }, storage)).toBe(false);
    expect(recordBest('m1', { timeSec: 400, stars: 2 }, storage)).toBe(true);
    expect(recordBest('m1', { timeSec: 900, stars: 3 }, storage)).toBe(true);
    expect(loadBest('m1', storage)).toEqual({ timeSec: 900, stars: 3 });
  });
});

describe('two-step confirm', () => {
  it('[PUSH-04] the first tap asks in place, the second does it', () => {
    const node = document.createElement('button');
    node.textContent = 'Dismantle';
    const done = vi.fn();
    node.addEventListener('click', done);
    armConfirm(node, 'Sure?');
    node.click();
    expect(done).not.toHaveBeenCalled();
    expect(node.textContent).toBe('Sure?');
    node.click();
    expect(done).toHaveBeenCalledTimes(1);
    expect(node.textContent).toBe('Dismantle');
  });
});

describe('router', () => {
  it('[PUSH-05] the results screen takes over from Pause, so a finished match is never skipped', () => {
    const root = document.createElement('div');
    document.body.append(root);
    const ctx = (router: ScreenRouter): ScreenContext => ({
      router,
      go: (id) => {
        router.go(id);
      },
      pauseSim: () => undefined,
      attachRenderer: () => Promise.resolve<RendererHandle>({ error: null, dispose: () => undefined }),
    });
    const router = new ScreenRouter(root, createScreens(), ctx);
    router.start('title');
    router.go('skirmishSetup');
    router.go('loading');
    router.go('inGame');
    router.go('pause');
    router.go('results');
    expect(router.current()).toBe('results');
    expect(root.querySelectorAll('[data-screen-id]')).toHaveLength(1);
    root.remove();
  });
});

// ---------- Touch input ----------

interface FakeUnit {
  id: number;
  owner: number;
  sx: number;
  sy: number;
}

function touch(canvas: HTMLElement, type: string, id: number, x: number, y: number): void {
  const event = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0 });
  Object.defineProperty(event, 'pointerId', { value: id });
  Object.defineProperty(event, 'pointerType', { value: 'touch' });
  canvas.dispatchEvent(event);
}

function makeInput(units: FakeUnit[], selection: number[]) {
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  const camera = { distance: 40, yaw: 0, targetX: 0, targetZ: 0, rotate: vi.fn(), zoomBy: vi.fn(), pan: vi.fn(), clampTarget: vi.fn() };
  const world = makeWorld(1, [
    { owner: 1, typeId: 'unit.test.tank', x: 0, z: 0 },
    { owner: 2, typeId: 'unit.test.tank', x: 5, z: 0 },
  ]);
  const ids = world.units.map((unit) => unit.id);
  const fakeUnits = units.map((unit, index) => ({ ...unit, id: ids[index] ?? unit.id }));
  const view = {
    getCamera: () => camera,
    applyCamera: vi.fn(),
    pickGround: (x: number, y: number) => ({ x: x / 10, z: y / 10 }),
    pickUnit: (x: number, y: number, preferOwn: boolean) => {
      const near = fakeUnits
        .map((unit) => ({ unit, d: Math.hypot(unit.sx - x, unit.sy - y) }))
        .filter((entry) => entry.d <= 36)
        .sort((a, b) => a.d - b.d);
      const pool = near.filter((entry) => (preferOwn ? entry.unit.owner === 1 : entry.unit.owner !== 1));
      return (pool[0] ?? near[0])?.unit.id ?? null;
    },
    unitScreenCentre: (id: number) => {
      const unit = fakeUnits.find((item) => item.id === id);
      return unit ? { x: unit.sx, y: unit.sy } : null;
    },
    worldToScreen: (x: number, z: number) => ({ x: x * 10, y: z * 10 }),
    unitIsOnScreen: () => true,
  } as unknown as RenderView;
  let current = selection.map((index) => fakeUnits[index]?.id ?? -1);
  const commands: Array<Record<string, unknown>> = [];
  const host: InputHost = {
    canvas,
    renderView: view,
    getWorld: () => world,
    getSelection: () => current,
    setSelection: (next) => {
      current = next;
    },
    sendCommand: (command) => {
      commands.push(command as Record<string, unknown>);
      return true;
    },
  };
  const input = new InputController(host);
  return { input, canvas, camera, commands, ids: fakeUnits.map((unit) => unit.id), selection: () => current };
}

describe('touch input', () => {
  let dispose: (() => void) | null = null;
  afterEach(() => {
    dispose?.();
    dispose = null;
  });

  it('[PUSH-06] with units selected, tapping an enemy beside your own unit attacks it', () => {
    const rig = makeInput(
      [
        { id: 1, owner: 1, sx: 100, sy: 100 },
        { id: 2, owner: 2, sx: 115, sy: 100 },
      ],
      [0],
    );
    dispose = () => rig.input.dispose();
    touch(rig.canvas, 'pointerdown', 7, 104, 100);
    touch(rig.canvas, 'pointerup', 7, 104, 100);
    expect(rig.commands.at(-1)).toMatchObject({ kind: 'attack', targetId: rig.ids[1] });
    expect(rig.selection()).toEqual([rig.ids[0]]);
  });

  it('[PUSH-07] a cancelled touch is never a tap', () => {
    const rig = makeInput([{ id: 1, owner: 1, sx: 100, sy: 100 }], [0]);
    dispose = () => rig.input.dispose();
    touch(rig.canvas, 'pointerdown', 7, 400, 300);
    touch(rig.canvas, 'pointercancel', 7, 400, 300);
    expect(rig.commands).toHaveLength(0);
  });

  it('[PUSH-08] a finger that lifts and lands again mid-pinch does not jump the zoom', () => {
    const rig = makeInput([], []);
    dispose = () => rig.input.dispose();
    touch(rig.canvas, 'pointerdown', 1, 100, 200);
    touch(rig.canvas, 'pointerdown', 2, 300, 200);
    touch(rig.canvas, 'pointermove', 2, 310, 200);
    const zooms = rig.camera.zoomBy.mock.calls.length;
    // Finger 2 lifts and lands far away: no zoom from comparing with the old pair.
    touch(rig.canvas, 'pointerup', 2, 310, 200);
    touch(rig.canvas, 'pointerdown', 3, 700, 200);
    expect(rig.camera.zoomBy.mock.calls.length).toBe(zooms);
    // A plain spread does not turn the map.
    touch(rig.canvas, 'pointermove', 3, 720, 203);
    expect(rig.camera.rotate).not.toHaveBeenCalled();
    // Nor does the quick two-finger touch clear the selection.
    touch(rig.canvas, 'pointerup', 1, 100, 200);
    touch(rig.canvas, 'pointerup', 3, 720, 203);
  });

  it('[PUSH-20] one quick, clear twist turns the map (the turn past the dead zone is not lost)', () => {
    const rig = makeInput([], []);
    dispose = () => rig.input.dispose();
    touch(rig.canvas, 'pointerdown', 4, 350, 300);
    touch(rig.canvas, 'pointerdown', 5, 450, 300);
    // One move of 45 degrees (finger 5 swings up round finger 4).
    touch(rig.canvas, 'pointermove', 5, 400, 250);
    expect(rig.camera.rotate).toHaveBeenCalledTimes(1);
    const turned = Math.abs(rig.camera.rotate.mock.calls[0]?.[0] as number);
    expect(turned).toBeGreaterThan(0.3);
    expect(turned).toBeLessThan(Math.PI / 4);
    touch(rig.canvas, 'pointerup', 4, 350, 300);
    touch(rig.canvas, 'pointerup', 5, 400, 250);
  });
});

// ---------- HUD ----------

function makeHud(world: WorldState, overrides: Partial<HudContext> = {}) {
  const host = document.createElement('div');
  document.body.append(host);
  const notes: string[] = [];
  let selection: number[] = [];
  let attack = false;
  let queue = false;
  const items: BuildItemView[] = [
    { id: 'unit.test.tank', name: 'Tank', kind: 'unit', ore: 100, metal: 0, deliverySec: 10, disabledReason: null },
  ];
  const bought: string[] = [];
  const ctx: HudContext = {
    getWorld: () => world,
    getSelection: () => selection,
    setSelection: (ids) => {
      selection = ids;
    },
    sendCommand: () => true,
    getCamera: () => ({ targetX: 0, targetZ: 0, distance: 40, yaw: 0, pitch: 0 }),
    cameraFootprint: () => [],
    setCameraTarget: () => undefined,
    isLeftHanded: () => false,
    setLeftHanded: () => undefined,
    isQueueMode: () => queue,
    setQueueMode: (value) => {
      queue = value;
    },
    isAttackMoveArmed: () => attack,
    setAttackMoveArmed: (value) => {
      attack = value;
    },
    assignGroup: () => undefined,
    selectGroup: () => undefined,
    centerGroup: () => undefined,
    groupMembers: () => [],
    pause: () => undefined,
    getBuildItems: () => items,
    getOwnPads: () => [{ id: 99, x: 0, z: 0 }],
    getSelectedPadId: () => 99,
    buyItem: (id) => {
      bought.push(id);
      return true;
    },
    notify: (message) => {
      notes.push(message);
    },
    ...overrides,
  };
  const hud = new Hud(host, ctx);
  return {
    hud,
    host,
    notes,
    bought,
    select: (ids: number[]) => {
      selection = ids;
      hud.refresh();
    },
    armAttack: () => {
      attack = true;
      hud.refresh();
    },
    attack: () => attack,
    setQueue: (value: boolean) => {
      queue = value;
    },
    queue: () => queue,
  };
}

function withOre(world: WorldState, ore: number): WorldState {
  return { ...world, resources: [{ player: 1, ore, metal: 0, oreGathered: 0, metalGathered: 0, unitsBuilt: 0, unitsLost: 0 }] };
}

describe('hud', () => {
  beforeEach(() => {
    // jsdom has no 2D canvas: the minimap simply skips drawing.
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });
  it('[PUSH-09] Build is always on screen, glows when a unit is affordable, and a short buy says why', () => {
    const base = makeWorld(1, [{ owner: 1, typeId: 'unit.test.tank', x: 0, z: 0 }]);
    let world = withOre(base, 150);
    const rig = makeHud(base, { getWorld: () => world });
    rig.hud.refresh();
    const build = rig.host.querySelector<HTMLButtonElement>('[data-control-id="inGame.build"]')!;
    expect(build).not.toBeNull();
    expect(build.classList.contains('ready')).toBe(true);
    build.click();
    expect(rig.hud.snapshot().buildMenuOpen).toBe(true);
    world = withOre(base, 40);
    rig.hud.refresh();
    const card = rig.host.querySelector<HTMLButtonElement>('[data-control-id="build.item.unit.test.tank"]')!;
    // Short of ore, the card stays the same node and stays tappable; the tap says what is missing.
    expect(card.disabled).toBe(false);
    card.click();
    expect(rig.notes.at(-1)).toBe('Need 60 more ore');
    expect(rig.bought).toEqual([]);
    expect(rig.host.querySelector('[data-control-id="build.item.unit.test.tank"]')).toBe(card);
    rig.hud.dispose();
  });

  it('[PUSH-21] the unit panel shows a veteran rank with its kills, and "Under fire" just after a hit', () => {
    const world = makeWorld(1, [{ owner: 1, typeId: 'unit.test.tank', x: 0, z: 0 }]);
    const unit = world.units[0]!;
    unit.kills = 4;
    unit.rank = 1;
    unit.lastAttackerId = 77;
    unit.lastHitTick = world.tick;
    vi.useFakeTimers();
    const rig = makeHud(world);
    rig.select([unit.id]);
    // The unit panel is filled by the HUD's own update timer.
    vi.advanceTimersByTime(1000);
    const panel = rig.host.querySelector('.hud-selection')!;
    expect(panel.querySelector('.selection-rank')?.textContent).toBe('Veteran (4)');
    expect(panel.querySelector('.selection-status .under-fire')?.textContent).toBe('Under fire');
    // Long after the hit it reads as usual again.
    unit.lastHitTick = world.tick - 10 * SIM_TICK_HZ;
    vi.advanceTimersByTime(1000);
    expect(panel.querySelector('.under-fire')).toBeNull();
    rig.hud.dispose();
    vi.useRealTimers();
  });

  it('[PUSH-10] armed Attack and Waypoints turn off when the selection changes', () => {
    const world = makeWorld(1, [
      { owner: 1, typeId: 'unit.test.tank', x: 0, z: 0 },
      { owner: 1, typeId: 'unit.test.tank', x: 4, z: 0 },
    ]);
    const [a, b] = world.units.map((unit) => unit.id);
    const rig = makeHud(world);
    rig.select([a!]);
    rig.armAttack();
    rig.setQueue(true);
    rig.hud.refresh();
    expect(rig.attack()).toBe(true);
    rig.select([b!]);
    expect(rig.attack()).toBe(false);
    expect(rig.queue()).toBe(false);
    rig.hud.dispose();
  });

  it('[PUSH-11] two mission messages on one tick are both shown, one after the other', () => {
    vi.useFakeTimers();
    try {
      const def: MissionState['def'] = { id: 'm', timeLimitTicks: null, triggers: [] };
      const world = missionWorld(10, {
        def,
        messages: [
          { seq: 1, tick: 10, speaker: null, text: 'Nicely driven.' },
          { seq: 2, tick: 10, speaker: null, text: 'Command has topped up your ore.' },
        ],
      });
      const rig = makeHud(world);
      rig.hud.reveal();
      const text = (): string => rig.host.querySelector('.hud-objective-text')?.textContent ?? '';
      expect(text()).toContain('Nicely driven.');
      vi.advanceTimersByTime(5000);
      expect(text()).toContain('Command has topped up your ore.');
      rig.hud.dispose();
    } finally {
      vi.useRealTimers();
    }
  });
});
