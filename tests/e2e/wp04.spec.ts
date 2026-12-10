import { expect, test, type Page, type TestInfo } from '@playwright/test';
import { enterGame, openBuildMenu, tapUnit, tapWorldPoint, winSkirmish } from './helpers';

const PHONE_ONLY = 'phone-only touch flow';

test('[HUD-05] build menu, live resources, queue and cancel work by touch', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'phone', PHONE_ONLY);
  // The open Build drawer over the detailed models renders slowly in software (about 40 s on CI,
  // up to 60 s on its slower runners).
  test.setTimeout(90_000);
  await enterGame(page);
  // Money that did not come from gathering: miners keep delivering while a slow runner works
  // through this test, so every check compares ore minus everything gathered.
  const unearnedOre = (): Promise<number> =>
    page.evaluate(() => {
      const side = window.__TC_TEST__?.snapshot().resources.find((stats) => stats.player === 1);
      return side ? side.ore - side.oreGathered : -1;
    });
  await expect.poll(unearnedOre).toBe(600);
  const scoutOre = await page.evaluate(
    () => window.__TC_TEST__?.buildItems().find((item) => item.id === 'unit.human.scout')?.ore ?? 0,
  );
  expect(scoutOre).toBeGreaterThan(0);

  await openBuildMenu(page);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.hud()?.buildMenuOpen ?? false))
    .toBe(true);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.hud()?.selectedPadId ?? null))
    .not.toBeNull();

  await page.locator('[data-control-id="build.item.unit.human.scout"]').tap();
  await expect.poll(unearnedOre).toBe(600 - scoutOre);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.hud()?.queue.length ?? 0))
    .toBeGreaterThanOrEqual(1);
  // Deliveries land one at a time, and taps on the open drawer can take many seconds on a slow
  // runner, so the order to cancel goes at the back of a queue of four. Half sim speed gives it
  // well over a minute before it can start landing (an order that is landing can't be cancelled).
  await page.evaluate(() => window.__TC_TEST__?.setSimSpeed(0.1));
  for (let count = 2; count <= 4; count += 1) {
    await page.locator('[data-control-id="build.item.unit.human.scout"]').tap();
    await expect.poll(unearnedOre).toBe(600 - count * scoutOre);
  }
  const orderId = await page.evaluate(() => window.__TC_TEST__?.hud()?.queue.at(-1)?.id ?? null);
  expect(orderId).not.toBeNull();
  if (orderId === null) {
    return;
  }
  const queued = (): Promise<boolean> =>
    page.evaluate((id) => window.__TC_TEST__?.hud()?.queue.some((order) => order.id === id) ?? true, orderId);
  // The queue strip re-renders whenever an order lands, which can swallow a tap that arrives
  // mid-render on a slow runner: tap again while the order is still there.
  await expect(async () => {
    if (await queued()) {
      await page.locator(`[data-control-id="build.cancel.${orderId}"]`).tap({ timeout: 5_000 });
    }
    expect(await queued()).toBe(false);
  }).toPass({ timeout: 60_000 });
  await expect.poll(unearnedOre).toBe(600 - 3 * scoutOre);
});

test('[HUD-05] miner deposit tap, mine command and salvage button work by touch', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'phone', PHONE_ONLY);
  // Full models from the first frame make software rendering slow: about 40 s on CI, up to 60 s on
  // its slower runners.
  test.setTimeout(120_000);
  await enterGame(page);
  const miner = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.units().find((unit) => unit.owner === 1 && unit.workerKind === 'oreMiner') ?? null;
  });
  const deposit = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.deposits().find((item) => item.kind === 'ore') ?? null;
  });
  expect(miner).not.toBeNull();
  expect(deposit).not.toBeNull();
  if (!miner || !deposit) {
    return;
  }
  // Miners now start digging by themselves, so this one may be driving: tap again (at its new
  // position) until it is selected.
  await expect(async () => {
    await tapUnit(page, miner.id);
    expect(await page.evaluate(() => window.__TC_TEST__?.selection() ?? [])).toContain(miner.id);
  }).toPass({ timeout: 45_000 });
  // No Mine / Haul button: with the worker selected, a tap on the field or station is the order.
  await tapWorldPoint(page, deposit.x, deposit.z);
  await expect
    .poll(async () =>
      page.evaluate((id) => window.__TC_TEST__?.units().find((unit) => unit.id === id)?.jobKind ?? null, miner.id),
    )
    .toBe('oreMiner');

  const tug = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.units().find((unit) => unit.owner === 1 && unit.workerKind === 'tug') ?? null;
  });
  expect(tug).not.toBeNull();
  if (!tug) {
    return;
  }
  // Ore that did not come from gathering: the miner and tug keep delivering while this test runs,
  // so the refund is measured against ore minus everything gathered, which a delivery leaves alone.
  const unearnedOre = (): Promise<number> =>
    page.evaluate(() => {
      const side = window.__TC_TEST__?.snapshot().resources.find((stats) => stats.player === 1);
      return side ? side.ore - side.oreGathered : 0;
    });
  const oreBefore = await unearnedOre();
  // Salvage refunds half the tug's ore price (read from the build list so price changes don't break this).
  const tugOre = await page.evaluate(
    (typeId) => window.__TC_TEST__?.buildItems().find((item) => item.id === typeId)?.ore ?? null,
    tug.typeId,
  );
  expect(tugOre).not.toBeNull();
  // The tug drives between the pad and the miner, and software rendering is slow, so a tap can
  // land just behind it: tap again (at its new position) until it is selected.
  await expect(async () => {
    await tapUnit(page, tug.id);
    expect(await page.evaluate((id) => window.__TC_TEST__?.selection().includes(id) ?? false, tug.id)).toBe(true);
  }).toPass({ timeout: 45_000 });
  // The salvage button is enabled for *any* selected worker, so a tap that
  // missed the tug would leave the earlier miner selected and still satisfy the
  // enabled check. Verify the tug actually became the selection before
  // salvaging.
  await expect
    .poll(async () =>
      page.evaluate((id) => window.__TC_TEST__?.selection().includes(id) ?? false, tug.id),
    )
    .toBe(true);
  await expect
    .poll(async () =>
      page.evaluate(
        () => document.querySelector<HTMLButtonElement>('[data-control-id="inGame.salvage"]')?.disabled ?? true,
      ),
    )
    .toBe(false);
  // Scrapping can't be undone: the first tap asks ("Sure?"), the second scraps.
  await page.locator('[data-control-id="inGame.salvage"]').tap();
  await page.locator('[data-control-id="inGame.salvage"]').tap();
  // Both sides start with a tug, so `some(workerKind === 'tug')` is never false
  // even after the player's tug has been salvaged. The requirement is about
  // *own* workers, so filter by owner.
  await expect
    .poll(async () =>
      page.evaluate(
        () =>
          window.__TC_TEST__?.units().some(
            (unit) => unit.owner === 1 && unit.workerKind === 'tug',
          ) ?? false,
      ),
    )
    .toBe(false);
  await expect
    .poll(unearnedOre)
    .toBe(oreBefore + Math.floor(((tugOre ?? 0) * 50) / 100));
});

test('[HUD-05] tug assign button works by touch after a station is placed', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'phone', PHONE_ONLY);
  // The station drives out and unpacks, and the tap on a moving hauler may need a retry.
  test.setTimeout(120_000);
  await enterGame(page);
  await page.evaluate(() => window.__TC_TEST__?.setSimSpeed(8));
  const padId = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.structures().find((item) => item.owner === 1 && item.kind === 'pad')?.id ?? null;
  });
  expect(padId).not.toBeNull();
  if (padId === null) {
    return;
  }
  await page.evaluate((id) => {
    const hook = window.__TC_TEST__;
    if (hook) {
      hook.sendCommand({
        kind: 'buy',
        itemId: 'structure.human.metal_station',
        padId: id,
        tick: hook.snapshot().tick + 1,
        issuer: 1,
      });
    }
  }, padId);
  // The station lands packed and drives to the nearest free metal site to unpack by itself.
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.structures().some((s) => s.owner === 1 && s.kind === 'metalStation') ?? false), {
      timeout: 60_000,
    })
    .toBe(true);
  const station = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.structures().find((s) => s.owner === 1 && s.kind === 'metalStation') ?? null;
  });
  const tug = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.units().find((unit) => unit.owner === 1 && unit.workerKind === 'tug') ?? null;
  });
  expect(station).not.toBeNull();
  expect(tug).not.toBeNull();
  if (!station || !tug) {
    return;
  }
  // Haulers drive off to work by themselves: slow the sim right down and tap again until the tap
  // lands on this one. (The sim is not paused: orders given while it is paused are refused.)
  await page.evaluate(() => window.__TC_TEST__?.setSimSpeed(0.5));
  await expect(async () => {
    await tapUnit(page, tug.id);
    expect(await page.evaluate((id) => window.__TC_TEST__?.selection().includes(id) ?? false, tug.id)).toBe(true);
  }).toPass({ timeout: 45_000 });
  // No Mine / Haul button: with the worker selected, a tap on the field or station is the order.
  await tapWorldPoint(page, station.x, station.z);
  await expect
    .poll(async () =>
      page.evaluate((id) => {
        const unit = window.__TC_TEST__?.units().find((item) => item.id === id);
        return unit ? `${unit.jobSource}:${unit.jobTargetId}` : null;
      }, tug.id),
    )
    .toBe(`station:${station.id}`);
});

test('[DROP-04] structure kit ghost, cancel and confirm work by touch', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'phone', PHONE_ONLY);
  // Drop, two placements and the build-out run close to the default 30 s under
  // software rendering (it timed out at the last step before the HUD change too).
  // Matches now start only once the full models are in, which slows each frame further.
  test.setTimeout(120_000);
  await enterGame(page);
  await page.evaluate(() => window.__TC_TEST__?.setSimSpeed(8));
  const padId = await page.evaluate(() => {
    const hook = window.__TC_TEST__;
    return hook?.structures().find((item) => item.owner === 1 && item.kind === 'pad')?.id ?? null;
  });
  expect(padId).not.toBeNull();
  if (padId === null) {
    return;
  }
  await page.evaluate((id) => {
    const hook = window.__TC_TEST__;
    if (hook) {
      hook.sendCommand({
        kind: 'buy',
        itemId: 'structure.human.landing_pad',
        padId: id,
        tick: hook.snapshot().tick + 1,
        issuer: 1,
      });
    }
  }, padId);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.dropState().kits.length ?? 0), {
      timeout: 20_000,
    })
    .toBe(1);
  const kitId = await page.evaluate(() => window.__TC_TEST__?.dropState().kits[0]?.id ?? null);
  expect(kitId).not.toBeNull();
  if (kitId === null) {
    return;
  }

  // The Place tile sits in the queue strip at the top of the screen.
  await page.locator(`[data-control-id="build.place.${kitId}"]`).tap();
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.placement() !== null))
    .toBe(true);
  await page.evaluate(() => window.__TC_TEST__?.setCamera({ targetX: -24, targetZ: -64, distance: 60, yaw: 0 }));
  const screen = await page.evaluate(() => window.__TC_TEST__?.worldToScreen(-24, -64) ?? null);
  expect(screen).not.toBeNull();
  if (!screen) {
    return;
  }
  await page.evaluate((point) => {
    const canvas = document.querySelector('canvas.game-canvas');
    if (!canvas) return;
    const fire = (type: string, x: number, y: number, buttons: number): void => {
      canvas.dispatchEvent(
        new PointerEvent(type, {
          bubbles: true,
          cancelable: true,
          pointerId: 1,
          pointerType: 'touch',
          clientX: x,
          clientY: y,
          button: 0,
          buttons,
        }),
      );
    };
    fire('pointerdown', point.x, point.y, 1);
    fire('pointermove', point.x + 8, point.y + 8, 1);
    fire('pointerup', point.x + 8, point.y + 8, 0);
  }, screen);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.placement()?.valid ?? false))
    .toBe(true);
  await page.locator('[data-control-id="inGame.placeCancel"]').tap();
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.placement() === null))
    .toBe(true);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.dropState().kits.length ?? 0))
    .toBe(1);

  // The Place tile sits in the queue strip at the top of the screen.
  await page.locator(`[data-control-id="build.place.${kitId}"]`).tap();
  await page.evaluate(() => window.__TC_TEST__?.setCamera({ targetX: -24, targetZ: -64, distance: 60, yaw: 0 }));
  const again = await page.evaluate(() => window.__TC_TEST__?.worldToScreen(-24, -64) ?? null);
  expect(again).not.toBeNull();
  if (!again) {
    return;
  }
  await page.evaluate((point) => {
    const canvas = document.querySelector('canvas.game-canvas');
    if (!canvas) return;
    const fire = (type: string, x: number, y: number, buttons: number): void => {
      canvas.dispatchEvent(
        new PointerEvent(type, {
          bubbles: true,
          cancelable: true,
          pointerId: 1,
          pointerType: 'touch',
          clientX: x,
          clientY: y,
          button: 0,
          buttons,
        }),
      );
    };
    fire('pointerdown', point.x, point.y, 1);
    fire('pointerup', point.x, point.y, 0);
  }, again);
  await expect
    .poll(async () => page.evaluate(() => window.__TC_TEST__?.placement()?.valid ?? false))
    .toBe(true);
  await page.locator('[data-control-id="inGame.placeConfirm"]').tap();
  await expect
    .poll(async () =>
      page.evaluate(
        () => window.__TC_TEST__?.structures().filter((s) => s.owner === 1 && s.kind === 'pad').length ?? 0,
      ),
    )
    .toBe(2);
});

test('[MATCH-02] results screen shows outcome, time and match totals', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'phone', PHONE_ONLY);
  test.setTimeout(300_000);
  await enterGame(page);
  await winSkirmish(page);
  const heading = await page.locator('[data-screen-id="results"] h1').textContent();
  expect(heading).toBe('Victory');
  const detail = await page.locator('[data-screen-id="results"] .results-stats').textContent();
  // The results tiles were redesigned (time, enemies destroyed, units lost, ore mined).
  expect(detail).toContain('Time');
  expect(detail).toContain('Enemies destroyed');
  expect(detail).toContain('Units lost');
  expect(detail).toContain('Ore mined');
});
