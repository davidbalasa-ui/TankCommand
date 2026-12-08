import type { CommandOutcome, WorldState } from '../sim/types';
import { SIM_TICK_HZ } from '../sim/constants';
import {
  ALERT_RATE_LIMIT_MS,
  ALERT_TOAST_TTL_MS,
  ALERT_TTL_SEC,
} from '../sim/tuning';

const SIM_DT = 1 / SIM_TICK_HZ;

export type AlertKind =
  | 'underAttack'
  | 'unitLost'
  | 'structureLost'
  | 'padLost'
  | 'depositEmpty'
  | 'researchDone'
  | 'dropArrived'
  | 'objectiveUpdated'
  | 'notEnoughResources'
  /** An order the game turned down (unit cap, no pad...): the message says why. */
  | 'refused';

export interface AlertSnapshot {
  id: number;
  kind: AlertKind;
  message: string;
  x: number;
  z: number;
  at: number;
}

export interface AlertCenterOptions {
  host: HTMLElement;
  onJump: (x: number, z: number) => void;
  /** Where a map point is on screen (null when it is not), for the red edge flash. */
  locate?: (x: number, z: number) => { x: number; y: number } | null;
  onAlert?: (alert: AlertSnapshot) => void;
  now?: () => number;
  rateLimitMs?: number;
  ttlMs?: number;
}

interface PreviousUnit {
  hp: number;
  x: number;
  z: number;
  deploying?: boolean;
}

interface PreviousStructure extends PreviousUnit {
  pad: boolean;
  /** Being packed up or dismantled: when it goes, the player did that, it was not lost. */
  busy: boolean;
}

/**
 * Sim alert kinds (src/sim/economy.ts addAlert) that the toast layer shows. Research done is
 * worked out here instead (from the research list), so its line can name what finished.
 */
const SIM_ALERT_KINDS: ReadonlySet<string> = new Set(['depositEmpty', 'dropArrived']);

/** Good news: a green line, no alarm sound, no red edge flash. */
export const GOOD_ALERT_KINDS: ReadonlySet<AlertKind> = new Set<AlertKind>(['researchDone', 'dropArrived']);

/** Lines about the player's own orders: there is nowhere to jump to. */
const UNLOCATED_KINDS: ReadonlySet<AlertKind> = new Set<AlertKind>(['notEnoughResources', 'refused']);

/**
 * Refusals of orders only the player gives, by command kind and reason. Buy and research are
 * left out: the enemy AI issues those too (the sim keeps one outcome for everyone), so the HUD
 * checks them itself when the player taps.
 */
const REFUSAL_TEXT: Record<string, Record<string, string>> = {
  dismantle: { lastPad: "Can't dismantle your last pad", busy: 'Already busy' },
  pack: { busy: 'Already busy', notPackable: "That can't be packed" },
  upgrade: {
    unaffordable: 'Not enough ore or metal',
    notResearched: 'Research it first',
    alreadyHave: 'Already upgraded',
  },
  deploy: {
    blocked: "Can't unpack here: something is in the way",
    overlap: "Can't unpack here: too close to a building",
    steep: "Can't unpack here: too steep",
    rubble: "Can't unpack here: rubble",
    padLane: "Can't unpack here: keep the pad's exit clear",
    outside: "Can't unpack here",
    needsMetalDeposit: 'Unpack it on a metal site',
  },
  cancel: { landing: 'Too late: it is already landing' },
};

/** After the text fades, the icon stays this long before the whole chip goes. */
export const ALERT_ICON_LINGER_MS = 6000;

/** How long the alert line's text stays before only its icon is left. */
export const ALERT_TEXT_MS = 4000;
/** Alerts of one kind this close together merge into one counted line. */
export const ALERT_MERGE_MS = 8000;

/** "3 units under attack" for a merged line; null keeps "<message> ×3". */
function pluralMessage(message: string, count: number): string {
  const plurals: Record<string, string> = {
    'Unit under attack': 'units under attack',
    'Unit lost': 'units lost',
    'Structure lost': 'structures lost',
    'Base under attack': 'buildings under attack',
    'Deposit empty': 'deposits empty',
    'Reinforcements landed': 'drops landed',
  };
  const plural = plurals[message];
  return plural ? `${count} ${plural}` : `${message} ×${count}`;
}

function defaultMessage(kind: AlertKind): string {
  switch (kind) {
    case 'underAttack':
      return 'Unit under attack';
    case 'unitLost':
      return 'Unit lost';
    case 'structureLost':
      return 'Structure lost';
    case 'padLost':
      return 'Landing pad lost';
    case 'depositEmpty':
      return 'Deposit empty';
    case 'researchDone':
      return 'Research complete';
    case 'dropArrived':
      return 'Reinforcements landed';
    case 'objectiveUpdated':
      return 'Objective updated';
    case 'notEnoughResources':
      return 'Not enough ore';
    case 'refused':
      return "Can't do that";
  }
}

export class AlertCenter {
  private readonly root: HTMLDivElement;
  private readonly onJump: (x: number, z: number) => void;
  private readonly onAlert: ((alert: AlertSnapshot) => void) | null;
  private readonly now: () => number;
  private readonly rateLimitMs: number;
  private readonly ttlMs: number;
  private readonly previous = new Map<number, PreviousUnit>();
  private readonly previousStructures = new Map<number, PreviousStructure>();
  private readonly seenSimAlerts = new Set<string>();
  private lastOutcome: CommandOutcome | null = null;
  /** Rate limit per line text, so "Base under attack" is never held back by unit hits. */
  private readonly lastRaised = new Map<string, number>();
  /** Own units lost so far (the sim's count): a unit that vanishes without it rising was salvaged. */
  private lostSoFar: number | null = null;
  /** Research steps already done, so a newly finished one can be named. */
  private readonly researchSeen = new Set<string>();
  private readonly history: AlertSnapshot[] = [];
  private readonly line: HTMLButtonElement;
  private readonly lineText: HTMLSpanElement;
  private readonly flash: HTMLDivElement;
  private readonly locate: ((x: number, z: number) => { x: number; y: number } | null) | null;
  // `subjects` holds the distinct units a merged "under attack" line is about, so it counts units
  // hit rather than hits.
  private current: { alert: AlertSnapshot; key: string; count: number; at: number; subjects: Set<number> } | null = null;
  private textTimer: number | null = null;
  private hideTimer: number | null = null;
  private flashTimer: number | null = null;
  private initialized = false;
  private nextId = 1;
  private enabled = false;

  constructor(options: AlertCenterOptions) {
    this.onJump = options.onJump;
    this.onAlert = options.onAlert ?? null;
    this.now = options.now ?? (() => performance.now());
    this.rateLimitMs = options.rateLimitMs ?? ALERT_RATE_LIMIT_MS;
    this.ttlMs = options.ttlMs ?? ALERT_TOAST_TTL_MS;
    this.locate = options.locate ?? null;
    // One line under the resource bar: the newest alert, merged with repeats of its kind. The
    // text fades after a few seconds; the icon stays, and a tap jumps to the newest alert.
    this.root = document.createElement('div');
    this.root.className = 'alert-toasts';
    this.root.dataset.alertToasts = 'true';
    this.line = document.createElement('button');
    this.line.type = 'button';
    this.line.className = 'alert-toast';
    this.line.hidden = true;
    const glyph = document.createElement('span');
    glyph.className = 'alert-icon';
    glyph.textContent = '!';
    this.lineText = document.createElement('span');
    this.lineText.className = 'alert-text';
    this.line.append(glyph, this.lineText);
    this.line.addEventListener('click', () => {
      const alert = this.current?.alert;
      if (alert && !UNLOCATED_KINDS.has(alert.kind)) {
        this.onJump(alert.x, alert.z);
      }
    });
    this.root.append(this.line);
    this.flash = document.createElement('div');
    this.flash.className = 'alert-edge-flash';
    this.flash.hidden = true;
    options.host.append(this.root, this.flash);
    this.setEnabled(false);
  }

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
    this.root.style.display = enabled ? 'flex' : 'none';
  }

  reset(world?: WorldState): void {
    this.previous.clear();
    this.previousStructures.clear();
    this.seenSimAlerts.clear();
    this.researchSeen.clear();
    this.lostSoFar = null;
    this.lastOutcome = world?.lastCommandOutcome ?? null;
    this.initialized = false;
    this.clearLine();
    if (world) {
      this.capture(world);
      this.initialized = true;
    }
  }

  update(world: WorldState): void {
    const current = new Map<number, PreviousUnit>();
    for (const unit of world.units) {
      if (unit.owner === 1) {
        current.set(unit.id, { hp: unit.hp, x: unit.x, z: unit.z, deploying: unit.transform !== null });
      }
    }

    if (this.initialized && this.enabled) {
      for (const unit of world.units) {
        if (unit.owner !== 1) {
          continue;
        }
        const previous = this.previous.get(unit.id);
        if (previous && unit.hp < previous.hp) {
          this.raiseAlert('underAttack', unit.x, unit.z, undefined, unit.id);
        }
      }
      // Only as many units as the sim counted lost: the rest were salvaged (or unfolded).
      const lost = this.ownLost(world);
      let budget = lost === null || this.lostSoFar === null ? Number.POSITIVE_INFINITY : lost - this.lostSoFar;
      for (const [id, previous] of this.previous) {
        // A unit that was unfolding into a tower became that tower; it was not lost.
        if (!current.has(id) && !previous.deploying && budget > 0) {
          budget -= 1;
          this.raiseAlert('unitLost', previous.x, previous.z);
        }
      }
    }
    this.lostSoFar = this.ownLost(world);

    this.previous.clear();
    for (const [id, unit] of current) {
      this.previous.set(id, unit);
    }
    this.updateStructures(world);
    this.updateSimAlerts(world);
    this.updateResearch(world);
    this.updateOutcome(world);
    this.initialized = true;
  }

  private ownLost(world: WorldState): number | null {
    return world.resources?.find((entry) => entry.player === 1)?.unitsLost ?? null;
  }

  /** "Research complete: Aviation" when a step joins the done list. */
  private updateResearch(world: WorldState): void {
    const done = world.research?.find((entry) => entry.player === 1)?.done ?? [];
    for (const nodeId of done) {
      if (this.researchSeen.has(nodeId)) {
        continue;
      }
      this.researchSeen.add(nodeId);
      if (this.initialized && this.enabled) {
        const name = world.researchTree?.get(nodeId)?.name;
        const spot = this.homeSpot(world);
        this.raiseAlert('researchDone', spot.x, spot.z, name ? `Research complete: ${name}` : undefined);
      }
    }
  }

  /** Where good news about the base points: the first own pad, else any own structure. */
  private homeSpot(world: WorldState): { x: number; z: number } {
    const own = (world.structures ?? []).filter((item) => item.owner === 1 && item.hp > 0);
    const pad = own.find((item) => world.structureTypes.get(item.typeId)?.kind === 'pad') ?? own[0];
    return pad ? { x: pad.x, z: pad.z } : { x: 0, z: 0 };
  }

  /** Structure hits, structure lost and pad lost, from own structures between frames. */
  private updateStructures(world: WorldState): void {
    const current = new Map<number, PreviousStructure>();
    for (const structure of world.structures ?? []) {
      if (structure.owner !== 1 || structure.hp <= 0) {
        continue;
      }
      const pad = world.structureTypes.get(structure.typeId)?.kind === 'pad';
      current.set(structure.id, {
        hp: structure.hp,
        x: structure.x,
        z: structure.z,
        pad,
        busy: (structure.work ?? null) !== null,
      });
    }
    if (this.initialized && this.enabled) {
      for (const [id, now] of current) {
        const previous = this.previousStructures.get(id);
        if (previous && now.hp < previous.hp) {
          this.raiseAlert('underAttack', now.x, now.z, 'Base under attack');
        }
      }
      for (const [id, previous] of this.previousStructures) {
        // Packed up or dismantled by the player: not a loss.
        if (!current.has(id) && !previous.busy) {
          this.raiseAlert(previous.pad ? 'padLost' : 'structureLost', previous.x, previous.z);
        }
      }
    }
    this.previousStructures.clear();
    for (const [id, structure] of current) {
      this.previousStructures.set(id, structure);
    }
  }

  /**
   * Alerts the sim itself raises (deposit empty, drop arrived). Sim alerts carry
   * no id, so each is keyed by kind, place and the tick it was raised on.
   */
  private updateSimAlerts(world: WorldState): void {
    const live = new Set<string>();
    for (const alert of world.alerts ?? []) {
      if (alert.owner !== 1 || !SIM_ALERT_KINDS.has(alert.kind)) {
        continue;
      }
      const raisedTick = world.tick - Math.round((ALERT_TTL_SEC - alert.ttl) / SIM_DT);
      const key = `${alert.kind}:${raisedTick}:${alert.x.toFixed(2)}:${alert.z.toFixed(2)}`;
      live.add(key);
      if (this.seenSimAlerts.has(key)) {
        continue;
      }
      if (this.initialized && this.enabled) {
        this.raiseAlert(alert.kind, alert.x, alert.z);
      }
    }
    this.seenSimAlerts.clear();
    for (const key of live) {
      this.seenSimAlerts.add(key);
    }
  }

  /**
   * A one-line reason when an order only the player gives is refused (see REFUSAL_TEXT). The sim
   * keeps a single outcome for every side, so kinds the AI also issues are left to the HUD.
   */
  private updateOutcome(world: WorldState): void {
    const outcome = world.lastCommandOutcome ?? null;
    const previous = this.lastOutcome;
    this.lastOutcome = outcome;
    if (!outcome || !this.initialized || !this.enabled) {
      return;
    }
    if (previous && previous.tick === outcome.tick && previous.kind === outcome.kind) {
      return;
    }
    if (outcome.ok) {
      return;
    }
    const text = REFUSAL_TEXT[outcome.kind]?.[outcome.reason];
    if (text) {
      this.raiseAlert('refused', 0, 0, text);
    }
  }

  /** `subject` is the unit the alert is about, when there is one (merged lines count those). */
  raiseAlert(kind: AlertKind, x: number, z: number, message?: string, subject?: number): AlertSnapshot | null {
    if (!this.enabled) {
      return null;
    }
    const at = this.now();
    const key = message ?? defaultMessage(kind);
    const last = this.lastRaised.get(key) ?? Number.NEGATIVE_INFINITY;
    if (at - last < this.rateLimitMs) {
      // Too soon for a new alert, but the line still counts it.
      if (this.current && this.current.key === key) {
        this.current.count += 1;
        this.current.at = at;
        if (subject !== undefined) {
          this.current.subjects.add(subject);
        }
        this.renderLine();
      }
      return null;
    }
    this.lastRaised.set(key, at);

    const alert: AlertSnapshot = {
      id: this.nextId,
      kind,
      message: message ?? defaultMessage(kind),
      x,
      z,
      at,
    };
    this.nextId += 1;
    this.history.push(alert);
    while (this.history.length > 50) {
      this.history.shift();
    }
    this.show(alert, subject);
    // Good news has its own look and no alarm sound or buzz.
    if (!GOOD_ALERT_KINDS.has(kind)) {
      this.onAlert?.(alert);
    }
    return alert;
  }

  list(): AlertSnapshot[] {
    return this.history.map((alert) => ({ ...alert }));
  }

  get(id: number): AlertSnapshot | null {
    const alert = this.history.find((entry) => entry.id === id);
    return alert ? { ...alert } : null;
  }

  dispose(): void {
    this.clearLine();
    this.root.remove();
    this.flash.remove();
  }

  private capture(world: WorldState): void {
    this.lostSoFar = this.ownLost(world);
    for (const nodeId of world.research?.find((entry) => entry.player === 1)?.done ?? []) {
      this.researchSeen.add(nodeId);
    }
    this.previous.clear();
    for (const unit of world.units) {
      if (unit.owner === 1) {
        this.previous.set(unit.id, { hp: unit.hp, x: unit.x, z: unit.z, deploying: unit.transform !== null });
      }
    }
  }

  private show(alert: AlertSnapshot, subject?: number): void {
    const key = alert.message;
    if (this.current && this.current.key === key && alert.at - this.current.at < ALERT_MERGE_MS) {
      this.current.count += 1;
      this.current.alert = alert;
      this.current.at = alert.at;
    } else {
      this.current = { alert, key, count: 1, at: alert.at, subjects: new Set() };
    }
    if (subject !== undefined) {
      this.current.subjects.add(subject);
    }
    this.renderLine();
    this.edgeFlash(alert);
  }

  private renderLine(): void {
    const current = this.current;
    if (!current) {
      return;
    }
    // A line about units counts the distinct units (one tank hit five times is one unit under
    // attack); other lines count how often it happened.
    const count = current.subjects.size > 0 ? current.subjects.size : current.count;
    const text = count > 1 ? pluralMessage(current.key, count) : current.key;
    this.lineText.textContent = text;
    this.line.dataset.alertId = String(current.alert.id);
    this.line.dataset.alertKind = current.alert.kind;
    this.line.dataset.count = String(count);
    const good = GOOD_ALERT_KINDS.has(current.alert.kind);
    const unlocated = UNLOCATED_KINDS.has(current.alert.kind);
    this.line.classList.toggle('good', good);
    this.line.classList.toggle('info', unlocated);
    const glyph = this.line.firstElementChild;
    if (glyph) {
      glyph.textContent = good ? '✓' : unlocated ? 'i' : '!';
    }
    this.line.setAttribute('aria-label', unlocated ? text : `${text}. Tap to look.`);
    this.line.hidden = false;
    this.line.classList.remove('faded');
    if (this.textTimer !== null) {
      window.clearTimeout(this.textTimer);
    }
    if (this.hideTimer !== null) {
      window.clearTimeout(this.hideTimer);
    }
    const fadeAt = Math.min(ALERT_TEXT_MS, this.ttlMs);
    this.textTimer = window.setTimeout(() => {
      this.textTimer = null;
      this.line.classList.add('faded');
    }, fadeAt);
    // The icon lingers a little, then the chip goes: an old alert is not worth a jump.
    this.hideTimer = window.setTimeout(() => {
      this.hideTimer = null;
      this.line.hidden = true;
      this.current = null;
    }, fadeAt + ALERT_ICON_LINGER_MS);
  }

  /** A red glow on the screen edge the trouble is past, when it is off screen. */
  private edgeFlash(alert: AlertSnapshot): void {
    if (UNLOCATED_KINDS.has(alert.kind) || GOOD_ALERT_KINDS.has(alert.kind)) {
      return;
    }
    const point = this.locate?.(alert.x, alert.z) ?? null;
    if (!point) {
      return;
    }
    const width = window.innerWidth;
    const height = window.innerHeight;
    let side: 'left' | 'right' | 'top' | 'bottom' | null = null;
    // The renderer answers (0, 0) for a point behind the camera: that trouble is behind you.
    if (point.x === 0 && point.y === 0) {
      side = 'bottom';
    } else if (point.x < 0) {
      side = 'left';
    } else if (point.x > width) {
      side = 'right';
    } else if (point.y < 0) {
      side = 'top';
    } else if (point.y > height) {
      side = 'bottom';
    }
    if (!side) {
      return;
    }
    this.flash.dataset.side = side;
    this.flash.hidden = false;
    this.flash.classList.remove('on');
    void this.flash.offsetWidth;
    this.flash.classList.add('on');
    if (this.flashTimer !== null) {
      window.clearTimeout(this.flashTimer);
    }
    this.flashTimer = window.setTimeout(() => {
      this.flashTimer = null;
      this.flash.hidden = true;
      this.flash.classList.remove('on');
    }, 1200);
  }

  private clearLine(): void {
    if (this.textTimer !== null) {
      window.clearTimeout(this.textTimer);
      this.textTimer = null;
    }
    if (this.hideTimer !== null) {
      window.clearTimeout(this.hideTimer);
      this.hideTimer = null;
    }
    if (this.flashTimer !== null) {
      window.clearTimeout(this.flashTimer);
      this.flashTimer = null;
    }
    this.current = null;
    this.line.hidden = true;
    this.flash.hidden = true;
  }
}
