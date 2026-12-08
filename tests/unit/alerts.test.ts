// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { AlertCenter } from '../../src/ui/alerts';
import type { StructureState, WorldState } from '../../src/sim/types';
import { ALERT_TTL_SEC } from '../../src/sim/tuning';
import { makeWorld, metalStationType, padType } from './simHelpers';

describe('alerts', () => {
  let center: AlertCenter | null = null;

  afterEach(() => {
    center?.dispose();
    center = null;
  });

  it('[ALRT-01] under-attack and unit-lost fire from world changes, are rate-limited, and a toast jumps the camera', () => {
    let now = 0;
    const jumps: Array<{ x: number; z: number }> = [];
    center = new AlertCenter({
      host: document.body,
      now: () => now,
      rateLimitMs: 1000,
      ttlMs: 100000,
      onJump: (x, z) => jumps.push({ x, z }),
    });
    center.setEnabled(true);

    const plain = makeWorld(1, [
      { owner: 1, typeId: 'unit.test.tank', x: -50, z: -50 },
      { owner: 2, typeId: 'unit.test.tank', x: -40, z: -50 },
    ]);
    const world: WorldState = {
      ...plain,
      resources: [{ player: 1, ore: 0, metal: 0, oreGathered: 0, metalGathered: 0, unitsBuilt: 0, unitsLost: 0 }],
    };
    center.update(world);

    const damaged = {
      ...world,
      units: world.units.map((unit, index) =>
        index === 0 ? { ...unit, hp: unit.hp - 20 } : unit,
      ),
    };
    center.update(damaged);
    const afterDamage = center.list();
    expect(afterDamage.some((alert) => alert.kind === 'underAttack')).toBe(true);

    now = 1200;
    // The sim counts the loss; a unit that vanishes without that (salvaged) raises nothing.
    center.update({ ...damaged, units: damaged.units.slice(1) });
    expect(center.list().some((alert) => alert.kind === 'unitLost')).toBe(false);
    center.reset(damaged);
    center.update({
      ...damaged,
      units: damaged.units.slice(1),
      resources: damaged.resources.map((entry) => (entry.player === 1 ? { ...entry, unitsLost: entry.unitsLost + 1 } : entry)),
    });
    const afterLoss = center.list();
    expect(afterLoss.some((alert) => alert.kind === 'unitLost')).toBe(true);

    now = 1300;
    const first = center.raiseAlert('depositEmpty', 10, -10);
    const second = center.raiseAlert('depositEmpty', 10, -10);
    expect(first).not.toBeNull();
    expect(second).toBeNull();

    const button = document.querySelector<HTMLButtonElement>(
      `[data-alert-id="${first?.id ?? 0}"]`,
    );
    expect(button).not.toBeNull();
    button?.click();
    expect(jumps.at(-1)).toEqual({ x: 10, z: -10 });
  });

  it('[ALRT-01] pad lost, structure lost, deposit empty and not enough resources fire from the economy state', () => {
    let now = 0;
    center = new AlertCenter({
      host: document.body,
      now: () => now,
      rateLimitMs: 1000,
      ttlMs: 100000,
      onJump: () => undefined,
    });
    center.setEnabled(true);

    const base = makeWorld(1, [{ owner: 1, typeId: 'unit.test.tank', x: -50, z: -50 }]);
    const pad: StructureState = {
      id: 900, owner: 1, typeId: padType().id, x: 5, z: 6, hp: 200, containers: 0, fill: 0, depositId: null,
      upgrades: [], reloadLeft: 0, turretHeading: 0, work: null,
    };
    const station: StructureState = {
      ...pad, id: 901, typeId: metalStationType().id, x: 20, z: 21, hp: 100,
    };
    const world: WorldState = {
      ...base,
      structureTypes: new Map([
        [padType().id, padType()],
        [metalStationType().id, metalStationType()],
      ]),
      structures: [pad, station],
      alerts: [],
      lastCommandOutcome: null,
    };
    center.update(world);
    expect(center.list()).toEqual([]);

    center.update({ ...world, structures: [station] });
    expect(center.list().at(-1)).toMatchObject({ kind: 'padLost', x: 5, z: 6 });

    now = 1100;
    center.update({ ...world, structures: [] });
    expect(center.list().at(-1)).toMatchObject({ kind: 'structureLost', x: 20, z: 21 });

    now = 2200;
    const withAlerts: WorldState = {
      ...world,
      structures: [],
      alerts: [
        { kind: 'depositEmpty', owner: 1, x: 1, z: 2, ttl: ALERT_TTL_SEC },
        { kind: 'dropArrived', owner: 1, x: 3, z: 4, ttl: ALERT_TTL_SEC },
        { kind: 'dropArrived', owner: 2, x: 9, z: 9, ttl: ALERT_TTL_SEC },
      ],
    };
    center.update(withAlerts);
    const kinds = center.list().map((alert) => alert.kind);
    expect(kinds).toContain('depositEmpty');
    // Drop arrived is good news for side 1 only.
    expect(center.list().filter((alert) => alert.kind === 'dropArrived')).toHaveLength(1);
    expect(center.list().find((alert) => alert.kind === 'dropArrived')?.message).toBe('Reinforcements landed');

    // The same sim alerts seen on a later frame are not raised again.
    now = 4000;
    const count = center.list().length;
    center.update(withAlerts);
    expect(center.list()).toHaveLength(count);

    // A refused buy may be the AI's (one outcome for every side): the HUD checks buys itself.
    now = 6000;
    const before = center.list().length;
    center.update({
      ...withAlerts,
      lastCommandOutcome: { tick: world.tick, kind: 'buy', ok: false, reason: 'unaffordable' },
    });
    expect(center.list()).toHaveLength(before);
    // Orders only the player gives say why they were refused.
    center.update({
      ...withAlerts,
      lastCommandOutcome: { tick: world.tick + 1, kind: 'dismantle', ok: false, reason: 'lastPad' },
    });
    expect(center.list().at(-1)).toMatchObject({ kind: 'refused', message: "Can't dismantle your last pad" });
  });

  it('[ALRT-04] packing or dismantling your own building is not a loss; base hits are not held back by unit hits', () => {
    let now = 0;
    center = new AlertCenter({ host: document.body, now: () => now, rateLimitMs: 2000, ttlMs: 100000, onJump: () => {} });
    center.setEnabled(true);
    const base = makeWorld(1, [{ owner: 1, typeId: 'unit.test.tank', x: -50, z: -50 }]);
    const turret: StructureState = {
      id: 950, owner: 1, typeId: metalStationType().id, x: 5, z: 6, hp: 100, containers: 0, fill: 0, depositId: null,
      upgrades: [], reloadLeft: 0, turretHeading: 0, work: null,
    };
    const world: WorldState = {
      ...base,
      structureTypes: new Map([[metalStationType().id, metalStationType()]]),
      structures: [turret],
      alerts: [],
      lastCommandOutcome: null,
    };
    center.update(world);
    // A unit is hit, then the base, inside the rate limit: both lines are raised.
    now = 100;
    center.update({ ...world, units: world.units.map((unit) => ({ ...unit, hp: unit.hp - 5 })) });
    now = 200;
    center.update({
      ...world,
      units: world.units.map((unit) => ({ ...unit, hp: unit.hp - 5 })),
      structures: [{ ...turret, hp: 90 }],
    });
    expect(center.list().map((alert) => alert.message)).toEqual(['Unit under attack', 'Base under attack']);
    // Dismantled: it goes while busy, and no "Structure lost".
    now = 5000;
    center.update({ ...world, structures: [{ ...turret, hp: 90, work: { kind: 'dismantle', left: 0 } }] });
    center.update({ ...world, structures: [] });
    expect(center.list().some((alert) => alert.kind === 'structureLost')).toBe(false);
  });

  it('[ALRT-05] research done is green good news that names the research, with no alarm', () => {
    const raised: string[] = [];
    center = new AlertCenter({ host: document.body, now: () => 0, ttlMs: 100000, onJump: () => {}, onAlert: (alert) => raised.push(alert.kind) });
    center.setEnabled(true);
    const world = makeWorld(1, [{ owner: 1, typeId: 'unit.test.tank', x: -50, z: -50 }]);
    const tree = new Map([['node.test', { id: 'node.test', name: 'Aviation' }]]) as unknown as WorldState['researchTree'];
    const research = (done: string[]): WorldState['research'] => [{ player: 1, done, active: null, queue: [] }];
    center.update({ ...world, researchTree: tree, research: research([]) });
    center.update({ ...world, researchTree: tree, research: research(['node.test']) });
    expect(center.list().at(-1)).toMatchObject({ kind: 'researchDone', message: 'Research complete: Aviation' });
    expect(raised).toEqual([]);
    const line = document.querySelector<HTMLButtonElement>('.alert-toast')!;
    expect(line.classList.contains('good')).toBe(true);
  });

  it('[ALRT-02] alerts share one line: repeats of a kind merge into a count, and the text fades to an icon', async () => {
    let now = 0;
    const jumps: Array<{ x: number; z: number }> = [];
    center = new AlertCenter({
      host: document.body,
      now: () => now,
      rateLimitMs: 1000,
      ttlMs: 50,
      onJump: (x, z) => jumps.push({ x, z }),
    });
    center.setEnabled(true);
    center.raiseAlert('unitLost', 1, 1);
    now = 400;
    center.raiseAlert('unitLost', 2, 2);
    now = 1500;
    center.raiseAlert('unitLost', 3, 3);
    const lines = document.querySelectorAll<HTMLButtonElement>('.alert-toast');
    expect(lines).toHaveLength(1);
    const line = lines[0]!;
    expect(line.hidden).toBe(false);
    expect(line.textContent).toContain('3 units lost');
    // A different kind starts a fresh line.
    now = 3000;
    center.raiseAlert('depositEmpty', 9, 9);
    expect(line.textContent).toContain('Deposit empty');
    expect(line.dataset.count).toBe('1');
    // The text fades but the icon stays, and a tap still jumps to the newest alert.
    await new Promise((resolve) => setTimeout(resolve, 80));
    expect(line.classList.contains('faded')).toBe(true);
    expect(line.hidden).toBe(false);
    line.click();
    expect(jumps.at(-1)).toEqual({ x: 9, z: 9 });
  });

  it('[ALRT-03] a merged "under attack" line counts the units hit, not the hits', () => {
    let now = 0;
    center = new AlertCenter({ host: document.body, now: () => now, rateLimitMs: 1000, ttlMs: 100000, onJump: () => {} });
    center.setEnabled(true);
    let world: WorldState = makeWorld(1, [
      { owner: 1, typeId: 'unit.test.tank', x: -50, z: -50 },
      { owner: 1, typeId: 'unit.test.tank', x: -46, z: -50 },
      { owner: 2, typeId: 'unit.test.tank', x: -40, z: -50 },
    ]);
    center.update(world);
    const hit = (index: number): void => {
      world = { ...world, units: world.units.map((unit, i) => (i === index ? { ...unit, hp: unit.hp - 5 } : unit)) };
      center?.update(world);
    };
    const line = document.querySelector<HTMLButtonElement>('.alert-toast')!;
    // One unit hit five times, some inside the rate limit: still one unit under attack.
    for (let i = 0; i < 5; i += 1) {
      now += 600;
      hit(0);
    }
    expect(line.textContent).toContain('Unit under attack');
    expect(line.textContent).not.toMatch(/\d+ units under attack/);
    // A second unit hit: two units.
    now += 600;
    hit(1);
    expect(line.textContent).toContain('2 units under attack');
    expect(line.dataset.count).toBe('2');
  });
});
