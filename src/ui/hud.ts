import { missionMarkers } from '../sim/triggers';
import { isHostile } from '../sim/diplomacy';
import { cellState } from '../sim/vision';
import { heightAt } from '../sim/map';
import { UNIT_CAP } from '../sim/tuning';
import { isUpgradeAvailable } from '../sim/research';
import type { WorldState } from '../sim/types';
import { button } from './controls';
import { BasePanel, type BaseAction, type BaseView } from './basePanel';
import { BuildDrawer } from './buildDrawer';
import { armConfirm } from './widgets';
import { QueueStrip } from './queueStrip';
import { ensureIconSprite, icon, resourceIcon, type IconName } from './icons';
import { GOOD_ALERT_KINDS, type AlertSnapshot } from './alerts';
import { CLEAR_ARMED_AFTER_MS, GROUP_DOUBLE_TAP_MS, GROUP_LONG_PRESS_MS } from './inputTuning';
import { CLOCK_URGENT_SEC, clockText, missionClock } from './missionClock';
import { editionText } from './editionText';
import type {
  BuildItemView,
  DropQueueView,
  HudHandle,
  HudSnapshot,
  KitView,
  ResearchQueueView,
  PlacementView,
  WorkerActions,
} from './router';
import { SELECT_HINT_TEXT } from './textLimits';
import { SIM_TICK_HZ } from '../sim/constants';

/** How long after a hit a unit still reads "Under fire". */
const UNDER_FIRE_TICKS = 2 * SIM_TICK_HZ;
/** Veterancy rank names, rank 0 to 3 (rank 0 shows only the kill count). */
const RANK_NAMES = ['', 'Veteran', 'Elite', 'Hero'];

/** How long a new mission message keeps the objective line open. */
const MESSAGE_SHOW_MS = 8000;
/** With more messages waiting, each still stays at least this long, so it can be read. */
const MESSAGE_MIN_MS = 4500;
/** How long the one-time selection hint stays (counted from when the battlefield shows). */
const HINT_SHOW_MS = 12000;
/** If the battlefield never says it is ready, the HUD starts its clocks after this long anyway. */
const REVEAL_FALLBACK_MS = 30000;
/** How long a changed objective keeps the objective line open. */
const OBJECTIVE_SHOW_MS = 6000;

export interface HudCamera {
  targetX: number;
  targetZ: number;
  distance: number;
  yaw: number;
  pitch: number;
}

export interface HudContext {
  openObjectives?: () => void;
  getWorld: () => WorldState;
  getSelection: () => number[];
  setSelection: (ids: number[]) => void;
  sendCommand: (command: unknown) => boolean;
  getCamera: () => HudCamera;
  cameraFootprint: () => Array<{ x: number; z: number }>;
  setCameraTarget: (x: number, z: number) => void;
  isLeftHanded: () => boolean;
  setLeftHanded: (value: boolean) => void;
  isQueueMode: () => boolean;
  setQueueMode: (value: boolean) => void;
  isAttackMoveArmed: () => boolean;
  setAttackMoveArmed: (value: boolean) => void;
  isPatrolArmed?: () => boolean;
  setPatrolArmed?: (value: boolean) => void;
  assignGroup: (group: number) => void;
  selectGroup: (group: number) => void;
  centerGroup: (group: number) => void;
  groupMembers: (group: number) => number[];
  clearGroup?: (group: number) => void;
  pause: () => void;
  getBuildItems?: () => BuildItemView[];
  getOwnPads?: () => Array<{ id: number; x: number; z: number }>;
  getSelectedPadId?: () => number | null;
  setSelectedPad?: (id: number) => void;
  buyItem?: (itemId: string) => boolean;
  getDropQueue?: () => DropQueueView[];
  getResearchQueue?: () => ResearchQueueView[];
  cancelOrder?: (orderId: number) => void;
  getKits?: () => KitView[];
  startPlacement?: (kitId: number) => boolean;
  getPlacement?: () => PlacementView | null;
  confirmPlacement?: () => boolean;
  cancelPlacement?: () => void;
  getWorkerActions?: () => WorkerActions;
  salvageSelected?: () => void;
  getBaseView?: () => BaseView;
  baseAction?: (action: BaseAction) => boolean;
  /** Recent alerts (newest last) for the bell and its unread badge. */
  getAlerts?: () => AlertSnapshot[];
  /** A one-line reason on the alert line ("Need 40 more ore"). */
  notify?: (message: string) => void;
  thumbnail?: (kind: 'unit' | 'structure', typeId: string) => string | null;
  itemName?: (typeId: string) => string;
  itemRole?: (typeId: string) => string | undefined;
  isSelectMode?: () => boolean;
  setSelectMode?: (value: boolean) => void;
}

const MINIMAP_SIZE = 240;
const MINIMAP_MARGIN = 4;
const MINIMAP_INTERVAL_MS = 200;
/** Group tiles: "All army", then groups 1 to 4. */
const GROUP_COUNT = 4;
/** How long a fresh alert pings on the minimap. */
const PING_MS = 3000;

interface WorldPoint {
  x: number;
  z: number;
}

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

function heightColour(t: number): string {
  if (t < 0.25) {
    return `rgb(${52 + t * 80}, ${82 + t * 90}, ${46 + t * 30})`;
  }
  if (t < 0.6) {
    return `rgb(${95 + t * 60}, ${118 + t * 45}, ${63 + t * 28})`;
  }
  if (t < 0.82) {
    return `rgb(${156 + t * 30}, ${142 + t * 24}, ${101 + t * 18})`;
  }
  return `rgb(${132 + t * 40}, ${132 + t * 34}, ${132 + t * 30})`;
}

function clipAlongX(polygon: readonly WorldPoint[], limit: number, keepGreater: boolean): WorldPoint[] {
  const result: WorldPoint[] = [];
  const inside = (point: WorldPoint): boolean =>
    keepGreater ? point.x >= limit : point.x <= limit;
  for (let index = 0; index < polygon.length; index += 1) {
    const current = polygon[index];
    const next = polygon[(index + 1) % polygon.length];
    if (!current || !next) {
      continue;
    }
    const currentInside = inside(current);
    const nextInside = inside(next);
    if (currentInside) {
      result.push(current);
    }
    if (currentInside !== nextInside && next.x !== current.x) {
      const t = (limit - current.x) / (next.x - current.x);
      result.push({ x: limit, z: current.z + (next.z - current.z) * t });
    }
  }
  return result;
}

function clipAlongZ(polygon: readonly WorldPoint[], limit: number, keepGreater: boolean): WorldPoint[] {
  const result: WorldPoint[] = [];
  const inside = (point: WorldPoint): boolean =>
    keepGreater ? point.z >= limit : point.z <= limit;
  for (let index = 0; index < polygon.length; index += 1) {
    const current = polygon[index];
    const next = polygon[(index + 1) % polygon.length];
    if (!current || !next) {
      continue;
    }
    const currentInside = inside(current);
    const nextInside = inside(next);
    if (currentInside) {
      result.push(current);
    }
    if (currentInside !== nextInside && next.z !== current.z) {
      const t = (limit - current.z) / (next.z - current.z);
      result.push({ x: current.x + (next.x - current.x) * t, z: limit });
    }
  }
  return result;
}

function clipToMapSquare(points: readonly WorldPoint[], half: number): WorldPoint[] {
  let polygon: WorldPoint[] = points.map((point) => ({ x: point.x, z: point.z }));
  polygon = clipAlongX(polygon, -half, true);
  polygon = clipAlongX(polygon, half, false);
  polygon = clipAlongZ(polygon, -half, true);
  polygon = clipAlongZ(polygon, half, false);
  return polygon;
}

const WORKER_STAGE_TEXT: Record<string, string> = {
  toDeposit: 'Driving to the field',
  digging: 'Mining',
  toPad: 'Delivering to pad',
  toStation: 'Driving to station',
  loading: 'Loading',
  unloading: 'Unloading',
  waiting: 'Waiting in line',
};

const ORDER_TEXT: Record<string, string> = {
  idle: 'Idle',
  move: 'Moving',
  attackMove: 'Attack-moving',
  attack: 'Attacking',
  patrol: 'Patrolling',
};

const ROLE_TEXT: Record<string, string> = {
  scout: 'Scout',
  tank: 'Tank',
  artillery: 'Artillery',
  support: 'Support',
  air: 'Aircraft',
  structure: 'Packed structure',
};

const ROLE_PLURAL: Record<string, [string, string]> = {
  tank: ['tank', 'tanks'],
  scout: ['scout', 'scouts'],
  air: ['aircraft', 'aircraft'],
  artillery: ['gun', 'guns'],
  worker: ['worker', 'workers'],
};

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) {
    node.textContent = text;
  }
  return node;
}

function hpColour(fraction: number): string {
  return fraction > 0.6 ? 'var(--green)' : fraction > 0.3 ? 'var(--amber)' : 'var(--red)';
}

/** Command button: line icon over a caption, accessible name = caption. */
function commandButton(name: string, label: string, iconName: IconName, onClick: () => void): HTMLButtonElement {
  const node = button('inGame', name, label, onClick);
  node.classList.add('hud-cmd');
  node.setAttribute('aria-label', label);
  node.replaceChildren(icon(iconName), el('span', 'hud-cmd-label', label));
  return node;
}

interface SelectionKinds {
  any: boolean;
  combat: boolean;
  air: boolean;
}

/** Short reasons shown while placing a building somewhere it can't go. */
const PLACEMENT_REASONS: Record<string, string> = {
  outside: 'Too close to the map edge',
  blocked: 'Something is in the way',
  overlap: 'Too close to another building',
  steep: 'The ground is too steep',
  rubble: 'Rubble is in the way',
  needsMetalDeposit: 'Needs a metal deposit',
  padLane: "Keep the pad's exit clear",
};

export class Hud implements HudHandle {
  private readonly root: HTMLDivElement;
  private readonly ctx: HudContext;
  private readonly oreValue: HTMLSpanElement;
  private readonly metalValue: HTMLSpanElement;
  private readonly workersValue: HTMLSpanElement;
  private readonly unitsValue: HTMLSpanElement;
  private readonly queueStrip: QueueStrip;
  private readonly objectiveLine: HTMLButtonElement;
  private readonly groupMenu: HTMLDivElement;
  private readonly groupMenuSave: HTMLButtonElement;
  private readonly objectiveText: HTMLSpanElement;
  private readonly selectModeButton: HTMLButtonElement;
  private readonly allArmyButton: HTMLButtonElement;
  private readonly minimap: HTMLCanvasElement;
  private readonly selectionPanel: HTMLDivElement;
  private readonly selectionBody: HTMLDivElement;
  private selectionSignature = '';
  private readonly selectionRefs = new Map<number, { fill: HTMLElement; img: HTMLElement }>();
  private singleRefs: {
    hp: HTMLElement;
    status: HTMLElement;
    cargo: HTMLElement;
    cargoFill: HTMLElement;
    cargoText: HTMLElement;
    img: HTMLElement;
    rank: HTMLElement;
  } | null = null;
  private readonly groupsStrip: HTMLDivElement;
  private readonly commandBar: HTMLDivElement;
  private readonly attackButton: HTMLButtonElement;
  private readonly holdButton: HTMLButtonElement;
  private readonly airButton: HTMLButtonElement;
  private readonly airInfo: HTMLSpanElement;
  private messageSeq = 0;
  private messageUntil = 0;
  private expandedUntil = 0;
  private lastObjectiveText = '';
  private readonly stopButton: HTMLButtonElement;
  private readonly queueButton: HTMLButtonElement;
  private readonly salvageButton: HTMLButtonElement;
  private readonly buildButton: HTMLButtonElement;
  private readonly idleButton: HTMLButtonElement;
  private readonly idleCount: HTMLSpanElement;
  private idleCursor = 0;
  private readonly armedBanner: HTMLDivElement;
  private readonly armedText: HTMLSpanElement;
  /** When Attack or Patrol was armed (they turn themselves off if not used). */
  private armedSince = 0;
  private lastSelectionKey = '';
  /** Mission messages not shown yet (two can fire on the same tick). */
  private readonly messageQueue: Array<{ speaker: string | null; text: string }> = [];
  private messageShownAt = 0;
  private readonly objectiveClock: HTMLSpanElement;
  /** False while the battlefield is still loading under its veil (timers wait for it). */
  private revealed = false;
  private readonly createdAt = performance.now();
  private terrainCache: { map: unknown; canvas: HTMLCanvasElement } | null = null;
  private readonly deployButton: HTMLButtonElement;
  private readonly patrolButton: HTMLButtonElement;
  private readonly upgradeButton: HTMLButtonElement;
  private readonly buildDrawer: BuildDrawer;
  private readonly basePanel: BasePanel;
  private baseOpen = false;
  private readonly placementBar: HTMLDivElement;
  private readonly confirmPlacement: HTMLButtonElement;
  private readonly cancelPlacement: HTMLButtonElement;
  private readonly placementInfo: HTMLDivElement;
  private readonly placementName: HTMLDivElement;
  private readonly placementHint: HTMLDivElement;
  private readonly groupButtons: HTMLButtonElement[] = [];
  private readonly timer: number;
  private buildMenuOpen = false;
  private minimapRedraws = 0;
  private lastFootprint: Array<{ x: number; z: number }> = [];
  private minimapPointer: number | null = null;
  private lastGroupTap: { group: number; time: number } | null = null;
  private lastAllTap = 0;

  constructor(host: HTMLElement, ctx: HudContext) {
    this.ctx = ctx;
    // A new match starts with no armed order and no special mode left over from the last one.
    ctx.setAttackMoveArmed(false);
    ctx.setPatrolArmed?.(false);
    ctx.setQueueMode(false);
    ctx.setSelectMode?.(false);
    ensureIconSprite();
    this.root = document.createElement('div');
    this.root.className = 'hud-shell';
    this.root.dataset.hudShell = 'true';

    // Top-left: resources, workers and unit count.
    const resources = el('div', 'hud-resbar panel');
    resources.dataset.hudItem = 'resources';
    const stat = (glyph: SVGSVGElement, title: string): HTMLSpanElement => {
      const wrap = el('span', 'hud-res');
      wrap.title = title;
      const value = el('span', 'hud-res-value', '0');
      wrap.append(glyph, value);
      resources.append(wrap);
      return value;
    };
    this.oreValue = stat(resourceIcon('ore', 16), 'Ore');
    this.metalValue = stat(resourceIcon('metal', 16), 'Metal');
    this.workersValue = stat(icon('worker', 'hud-res-ico'), 'Workers');
    this.unitsValue = stat(icon('unit', 'hud-res-ico'), 'Units');
    // A tap on the bar names the four numbers (the names are otherwise only tooltips).
    const legend = el('div', 'hud-res-legend', 'Ore buys everything · Metal pays for research · Workers · Army / cap');
    legend.hidden = true;
    resources.append(legend);
    resources.addEventListener('click', (event) => {
      if (event.target instanceof Node && this.idleButton.contains(event.target)) {
        return;
      }
      legend.hidden = !legend.hidden;
      if (!legend.hidden) {
        window.setTimeout(() => {
          legend.hidden = true;
        }, 4000);
      }
    });
    // Idle workers: a count beside the workers; each tap picks the next one and looks at it.
    this.idleButton = button('inGame', 'idleWorkers', 'Idle workers', () => {
      this.cycleIdleWorker();
    });
    this.idleButton.classList.add('hud-idle');
    this.idleCount = el('span', 'hud-idle-count', '0');
    this.idleButton.replaceChildren(icon('worker'), this.idleCount, el('span', 'hud-idle-label', 'idle'));
    this.idleButton.hidden = true;
    resources.append(this.idleButton);

    // Top-right: pause. The clock and game speed live in the pause menu.
    const corner = el('div', 'hud-corner');
    corner.dataset.hudItem = 'corner';
    const pause = button('inGame', 'pause', 'Pause', () => {
      ctx.pause();
    });
    pause.classList.add('hud-icon-button');
    pause.setAttribute('aria-label', 'Pause');
    pause.replaceChildren(icon('pause'));
    corner.append(pause);

    // Top-centre: the build queue. Top right, under Pause: one line for mission messages and the
    // current objective (tap it for the full list).
    this.queueStrip = new QueueStrip({
      getDropQueue: () => this.ctx.getDropQueue?.() ?? [],
      getKits: () => this.ctx.getKits?.() ?? [],
      getResearch: () => this.ctx.getResearchQueue?.() ?? [],
      cancelOrder: (orderId) => {
        this.ctx.cancelOrder?.(orderId);
      },
      cancelResearch: () => {
        this.ctx.baseAction?.({ kind: 'cancelResearch' });
      },
      research: (nodeId) => this.ctx.baseAction?.({ kind: 'research', nodeId }) ?? false,
      buyItem: (itemId) => this.tryBuy(itemId),
      startPlacement: (kitId) => {
        const started = this.ctx.startPlacement?.(kitId) ?? false;
        if (started) {
          this.setBuildMenu(false);
        }
        return started;
      },
      itemCost: (itemId) => {
        const item = (this.ctx.getBuildItems?.() ?? []).find((entry) => entry.id === itemId);
        return item ? { ore: item.ore, metal: item.metal } : null;
      },
      thumbnail: (kind, typeId) => this.ctx.thumbnail?.(kind, typeId) ?? null,
      changed: () => {
        this.refresh();
      },
    });
    this.objectiveLine = button('inGame', 'objectives', 'Objectives', () => {
      ctx.openObjectives?.();
    });
    this.objectiveLine.classList.add('hud-objective');
    // The line shows the objective or a message; its name stays "Objectives" (it opens them).
    this.objectiveLine.setAttribute('aria-label', 'Objectives');
    this.objectiveLine.dataset.hudItem = 'objective';
    this.objectiveText = el('span', 'hud-objective-text');
    // The mission clock (a hold timer or the time limit) stays in view even when the line folds.
    this.objectiveClock = el('span', 'hud-objective-clock');
    this.objectiveClock.hidden = true;
    this.objectiveLine.replaceChildren(icon('list'), this.objectiveText, this.objectiveClock);
    this.objectiveLine.hidden = true;

    // Left edge: select mode.
    this.selectModeButton = button('inGame', 'selectMode', 'Select', () => {
      this.ctx.setSelectMode?.(!(this.ctx.isSelectMode?.() ?? false));
      this.refresh();
    });
    this.selectModeButton.classList.add('hud-select-mode');
    this.selectModeButton.dataset.hudItem = 'selectMode';
    this.selectModeButton.setAttribute('aria-label', 'Select mode');
    this.selectModeButton.replaceChildren(icon('group'), el('span', 'hud-cmd-label', 'Select'));

    // Bottom: group tiles. "All army" first, then groups 1 to 4. Tap selects, a second tap
    // centres the camera, holding saves the current selection into the tile.
    this.groupsStrip = el('div', 'hud-groups');
    this.groupsStrip.dataset.hudItem = 'groups';
    this.allArmyButton = button('inGame', 'groupAll', 'All army', () => {
      this.selectAllArmy();
    });
    this.allArmyButton.classList.add('hud-group-button', 'all');
    this.allArmyButton.setAttribute('aria-label', 'All army');
    this.allArmyButton.replaceChildren(el('b', 'group-number', 'All'), el('span', 'group-caption', 'army'));
    this.groupsStrip.append(this.allArmyButton);
    for (let group = 1; group <= GROUP_COUNT; group += 1) {
      const element = document.createElement('button');
      element.type = 'button';
      element.className = 'hud-group-button';
      element.dataset.controlId = `inGame.group${group}`;
      element.dataset.group = String(group);
      element.setAttribute('aria-label', `Group ${group}`);
      element.append(el('b', 'group-number', String(group)), el('span', 'group-caption', 'hold to save'));
      this.attachGroupHandlers(element, group);
      this.groupButtons.push(element);
      this.groupsStrip.append(element);
    }

    // The hold menu of a filled group tile: save over it, or clear it.
    this.groupMenu = el('div', 'hud-group-menu panel');
    this.groupMenu.hidden = true;
    this.groupMenuSave = button('inGame', 'groupSave', 'Save here', () => {
      const group = Number(this.groupMenu.dataset.group ?? '0');
      const element = this.groupButtons[group - 1];
      this.closeGroupMenu();
      if (element) {
        this.assignGroup(group, element);
      }
    });
    const clearGroup = button('inGame', 'groupClear', 'Clear', () => {
      const group = Number(this.groupMenu.dataset.group ?? '0');
      this.closeGroupMenu();
      this.ctx.clearGroup?.(group);
      this.refresh();
    });
    clearGroup.classList.add('danger');
    this.groupMenu.append(this.groupMenuSave, clearGroup);
    this.groupsStrip.append(this.groupMenu);

    // Bottom-left: minimap.
    const minimapWrap = el('div', 'hud-minimap panel');
    minimapWrap.dataset.hudItem = 'minimap';
    this.minimap = el('canvas', 'minimap-canvas');
    this.minimap.width = MINIMAP_SIZE;
    this.minimap.height = MINIMAP_SIZE;
    this.minimap.setAttribute('aria-label', 'Minimap');
    minimapWrap.append(this.minimap);
    this.minimap.addEventListener('pointerdown', this.onMinimapDown);
    this.minimap.addEventListener('pointermove', this.onMinimapMove);
    this.minimap.addEventListener('pointerup', this.onMinimapUp);
    this.minimap.addEventListener('pointercancel', this.onMinimapUp);
    this.minimap.addEventListener('contextmenu', this.onMinimapContext);

    // Right: command grid with only the commands the selection can use.
    this.commandBar = el('div', 'hud-commandbar');
    this.commandBar.dataset.hudItem = 'commandbar';
    this.attackButton = commandButton('attackMove', 'Attack', 'attack', () => {
      ctx.setAttackMoveArmed(!ctx.isAttackMoveArmed());
      this.refresh();
    });
    // Mine and Haul are not buttons: tapping an ore field or a metal station with workers
    // selected gives that order (the status line says so).
    this.stopButton = commandButton('stop', 'Stop', 'stop', () => {
      this.issueStop();
    });
    this.patrolButton = commandButton('patrol', 'Patrol', 'patrol', () => {
      ctx.setPatrolArmed?.(!(ctx.isPatrolArmed?.() ?? false));
      this.refresh();
    });
    this.holdButton = commandButton('hold', 'Hold', 'hold', () => {
      // A toggle: lit while every selected unit holds; a second tap releases them.
      if (this.selectionHolds()) {
        this.issueStop();
      } else {
        this.issueHold();
      }
      this.refresh();
    });
    this.queueButton = commandButton('queue', 'Waypoints', 'way', () => {
      ctx.setQueueMode(!ctx.isQueueMode());
      this.refresh();
    });
    this.salvageButton = commandButton('salvage', 'Salvage', 'salvage', () => {
      ctx.salvageSelected?.();
      this.refresh();
    });
    // Scrapping workers can't be undone: the first tap asks, the second scraps.
    armConfirm(this.salvageButton, 'Sure?');
    this.deployButton = commandButton('deploy', 'Deploy', 'deploy', () => {
      this.issueDeploy();
    });
    // Researched upgrades (armour, fire rate, stealth) for the selected vehicles: opens Base with
    // the vehicles listed, each upgrade bought per vehicle.
    this.upgradeButton = commandButton('upgrade', 'Upgrade', 'star', () => {
      this.setBase(true);
    });
    this.airButton = commandButton('air', 'Launch', 'air', () => {
      this.issueAir();
    });
    this.airButton.hidden = true;
    this.airInfo = el('span', 'hud-airinfo');
    this.airInfo.hidden = true;
    this.commandBar.append(
      this.airInfo,
      this.attackButton,
      this.stopButton,
      this.holdButton,
      this.queueButton,
      this.patrolButton,
      this.salvageButton,
      this.deployButton,
      this.upgradeButton,
      this.airButton,
    );

    // Bottom-left, beside the minimap: selection panel (portraits, or one unit's details).
    this.selectionPanel = el('div', 'hud-selection panel');
    this.selectionPanel.dataset.hudItem = 'selection';
    this.selectionBody = el('div', 'hud-selection-body');
    const deselect = button('inGame', 'deselect', 'Deselect', () => {
      ctx.setSelection([]);
    });
    deselect.classList.add('hud-deselect');
    deselect.setAttribute('aria-label', 'Deselect');
    deselect.replaceChildren(icon('x'));
    this.selectionPanel.append(this.selectionBody, deselect);

    // Bottom-right: Build, always there. It glows when something is affordable and nothing is
    // on order. The pad can still be tapped too.
    this.buildButton = button('inGame', 'build', 'Build', () => {
      this.openBuild();
    });
    this.buildButton.classList.add('hud-build-button');
    this.buildButton.dataset.hudItem = 'build';
    this.buildButton.replaceChildren(icon('build'), el('span', 'hud-build-label', 'Build'));

    // While Attack, Patrol or Select is armed, a banner says what the next tap does.
    this.armedBanner = el('div', 'hud-armed panel');
    this.armedBanner.dataset.hudItem = 'armed';
    this.armedText = el('span', 'hud-armed-text');
    const disarm = button('inGame', 'armedCancel', 'Cancel', () => {
      this.ctx.setAttackMoveArmed(false);
      this.ctx.setPatrolArmed?.(false);
      this.ctx.setSelectMode?.(false);
      this.refresh();
    });
    this.armedBanner.append(this.armedText, disarm);
    this.armedBanner.hidden = true;

    this.buildDrawer = new BuildDrawer({
      getBuildItems: () => this.ctx.getBuildItems?.() ?? [],
      getOwnPads: () => this.ctx.getOwnPads?.() ?? [],
      getSelectedPadId: () => this.ctx.getSelectedPadId?.() ?? null,
      setSelectedPad: (id) => {
        this.ctx.setSelectedPad?.(id);
      },
      buyItem: (itemId) => this.tryBuy(itemId),
      getDropQueue: () => this.ctx.getDropQueue?.() ?? [],
      cancelOrder: (orderId) => {
        this.ctx.cancelOrder?.(orderId);
      },
      getKits: () => this.ctx.getKits?.() ?? [],
      startPlacement: (kitId) => this.ctx.startPlacement?.(kitId) ?? false,
      notify: (message) => {
        this.ctx.notify?.(message);
      },
      baseAction: (action) => this.ctx.baseAction?.(action) ?? false,
      getResources: () => {
        const stats = this.ctx.getWorld().resources.find((item) => item.player === 1);
        return { ore: stats?.ore ?? 0, metal: stats?.metal ?? 0 };
      },
      thumbnail: (kind, typeId) => this.ctx.thumbnail?.(kind, typeId) ?? null,
      close: () => {
        this.setBuildMenu(false);
      },
    });

    this.basePanel = new BasePanel(
      {
        getView: () => this.baseView(),
        act: (action) => this.ctx.baseAction?.(action) ?? false,
      },
      () => {
        this.setBase(false);
      },
    );
    this.basePanel.element.classList.add('hud-drawer');

    this.placementBar = el('div', 'hud-placement panel');
    this.placementBar.dataset.hudItem = 'placementBar';
    this.confirmPlacement = button('inGame', 'placeConfirm', 'Place', () => {
      this.ctx.confirmPlacement?.();
      this.refresh();
    });
    this.confirmPlacement.classList.add('primary');
    this.cancelPlacement = button('inGame', 'placeCancel', 'Cancel', () => {
      this.ctx.cancelPlacement?.();
      this.refresh();
    });
    this.placementInfo = el('div', 'hud-placement-info');
    this.placementName = el('div', 'hud-placement-name');
    this.placementHint = el('div', 'hud-placement-hint');
    this.placementInfo.append(this.placementName, this.placementHint);
    this.placementBar.append(this.placementInfo, this.cancelPlacement, this.confirmPlacement);

    this.root.append(
      resources,
      this.queueStrip.element,
      this.objectiveLine,
      corner,
      this.selectModeButton,
      this.groupsStrip,
      minimapWrap,
      this.selectionPanel,
      this.commandBar,
      this.buildButton,
      this.armedBanner,
      this.buildDrawer.element,
      this.basePanel.element,
      this.placementBar,
    );
    host.append(this.root);

    this.update();
    this.timer = window.setInterval(() => {
      this.update();
    }, MINIMAP_INTERVAL_MS);
  }

  /**
   * The battlefield is on screen (its loading veil lifted): start the clocks that must be seen,
   * the first objective's open time and the one-time hint.
   */
  reveal(): void {
    if (this.revealed) {
      return;
    }
    this.revealed = true;
    if (this.lastObjectiveText) {
      this.expandedUntil = Math.max(this.expandedUntil, Date.now() + OBJECTIVE_SHOW_MS);
    }
    if (this.objectiveText.dataset.showing === 'message') {
      this.messageShownAt = Date.now();
      this.messageUntil = this.messageShownAt + MESSAGE_SHOW_MS;
      this.expandedUntil = Math.max(this.expandedUntil, this.messageUntil);
    }
    this.showSelectHintOnce();
    this.refreshMission();
  }

  /** A one-time hint for the selection gestures, beside the select mode button. */
  private showSelectHintOnce(): void {
    const key = 'tc.hint.select';
    // Automated browsers (tests) skip it, so it never lands under a scripted tap.
    if (typeof navigator !== 'undefined' && navigator.webdriver) {
      return;
    }
    try {
      if (window.localStorage.getItem(key)) {
        return;
      }
    } catch {
      return;
    }
    const hint = el('button', 'hud-hint', SELECT_HINT_TEXT);
    hint.type = 'button';
    hint.dataset.hudItem = 'selectHint';
    const close = (): void => {
      if (!hint.isConnected) {
        return;
      }
      hint.remove();
      // Seen: it was on screen and was closed, or stayed its full time.
      try {
        window.localStorage.setItem(key, '1');
      } catch {
        // No storage: it shows again next match, which is harmless.
      }
    };
    hint.addEventListener('click', close);
    window.setTimeout(close, HINT_SHOW_MS);
    this.root.append(hint);
  }

  snapshot(): HudSnapshot {
    const world = this.ctx.getWorld();
    const selection = this.ctx.getSelection();
    const stats = world.resources.find((item) => item.player === 1);
    const ownUnits = world.units.filter((unit) => unit.owner === 1 && unit.hp > 0);
    const workerCount = ownUnits.filter((unit) => {
      const type = world.unitTypes.get(unit.typeId);
      return type?.workerKind !== null && type?.workerKind !== undefined;
    }).length;
    return {
      leftHanded: this.ctx.isLeftHanded(),
      groupsOpen: false,
      selectMode: this.ctx.isSelectMode?.() ?? false,
      queueMode: this.ctx.isQueueMode(),
      attackMoveArmed: this.ctx.isAttackMoveArmed(),
      selectedCount: selection.length,
      ownUnits: ownUnits.length,
      enemyUnits: world.units.filter((unit) => isHostile(world, 1, unit.owner) && unit.hp > 0).length,
      minimapFootprint: this.lastFootprint.map((point) => ({ x: point.x, z: point.z })),
      minimapRedraws: this.minimapRedraws,
      commandButtonsDisabled: this.attackButton.disabled,
      buildMenuOpen: this.buildMenuOpen,
      baseOpen: this.baseOpen,
      ore: stats?.ore ?? 0,
      metal: stats?.metal ?? 0,
      workers: workerCount,
      unitCount: ownUnits.length,
      unitCap: UNIT_CAP,
      queue: this.ctx.getDropQueue?.() ?? [],
      research: this.ctx.getResearchQueue?.() ?? [],
      kits: this.ctx.getKits?.() ?? [],
      selectedPadId: this.ctx.getSelectedPadId?.() ?? null,
      placementActive: this.ctx.getPlacement?.() !== null,
    };
  }

  dispose(): void {
    window.clearInterval(this.timer);
    this.closeGroupMenu();
    this.root.remove();
  }

  /** A tap on open ground closes an open drawer (the selection stays). */
  closeDrawers(): void {
    if (this.buildMenuOpen) {
      this.setBuildMenu(false);
    }
    if (this.baseOpen) {
      this.setBase(false);
    }
  }

  private openBuild(): void {
    const pads = this.ctx.getOwnPads?.() ?? [];
    if (pads.length === 0) {
      this.ctx.notify?.('No landing pad: nothing can land');
      return;
    }
    if (this.buildMenuOpen) {
      this.setBuildMenu(false);
      return;
    }
    this.setBuildMenu(true);
  }

  /** Buys after checking what the sim would refuse, so a refusal always says why. */
  private tryBuy(itemId: string): boolean {
    const item = (this.ctx.getBuildItems?.() ?? []).find((entry) => entry.id === itemId);
    const world = this.ctx.getWorld();
    const stats = world.resources.find((entry) => entry.player === 1);
    const ore = stats?.ore ?? 0;
    const metal = stats?.metal ?? 0;
    if ((this.ctx.getOwnPads?.() ?? []).length === 0) {
      this.ctx.notify?.('No landing pad: nothing can land');
      return false;
    }
    if (item) {
      if (item.ore > ore) {
        this.ctx.notify?.(`Need ${item.ore - ore} more ore`);
        return false;
      }
      if (item.metal > metal) {
        this.ctx.notify?.(`Need ${item.metal - metal} more metal`);
        return false;
      }
      if (item.kind === 'unit' && this.armyCount(world) + this.queuedUnits() >= UNIT_CAP) {
        this.ctx.notify?.(`Unit cap reached (${UNIT_CAP})`);
        return false;
      }
    }
    return this.ctx.buyItem?.(itemId) ?? false;
  }

  private armyCount(world: WorldState): number {
    return world.units.filter((unit) => unit.owner === 1 && unit.hp > 0 && !world.unitTypes.get(unit.typeId)?.deploysTo)
      .length;
  }

  private queuedUnits(): number {
    const items = this.ctx.getBuildItems?.() ?? [];
    return (this.ctx.getDropQueue?.() ?? []).filter(
      (order) => items.find((item) => item.id === order.itemId)?.kind === 'unit',
    ).length;
  }

  /** Own miners and haulers with nothing to do. */
  private idleWorkers(world: WorldState): number[] {
    const ids: number[] = [];
    for (const unit of world.units) {
      if (unit.owner !== 1 || unit.hp <= 0 || unit.job || unit.order.kind !== 'idle') {
        continue;
      }
      if (world.unitTypes.get(unit.typeId)?.workerKind) {
        ids.push(unit.id);
      }
    }
    return ids;
  }

  private cycleIdleWorker(): void {
    const world = this.ctx.getWorld();
    const idle = this.idleWorkers(world);
    if (idle.length === 0) {
      return;
    }
    this.idleCursor = (this.idleCursor + 1) % idle.length;
    const id = idle[this.idleCursor] ?? idle[0];
    const unit = world.units.find((item) => item.id === id);
    if (unit) {
      this.ctx.setSelection([unit.id]);
      this.ctx.setCameraTarget(unit.x, unit.z);
    }
    this.refresh();
  }

  /** True when every selected unit is holding its ground. */
  private selectionHolds(): boolean {
    const world = this.ctx.getWorld();
    const units = this.ctx
      .getSelection()
      .map((id) => world.units.find((unit) => unit.id === id && unit.hp > 0))
      .filter((unit) => unit !== undefined);
    return units.length > 0 && units.every((unit) => unit.stance === 'hold');
  }

  /**
   * Armed orders and modes never outlive their use: Attack and Patrol turn off after a while or
   * when the selection changes; Waypoints when the selection changes; Select mode when the
   * selection is cleared.
   */
  private settleModes(selection: readonly number[]): void {
    const key = selection.slice().sort((a, b) => a - b).join(',');
    const changed = key !== this.lastSelectionKey;
    const cleared = changed && selection.length === 0 && this.lastSelectionKey !== '';
    this.lastSelectionKey = key;
    const armed = this.ctx.isAttackMoveArmed() || (this.ctx.isPatrolArmed?.() ?? false);
    const now = performance.now();
    if (!armed) {
      this.armedSince = 0;
    } else if (this.armedSince === 0) {
      this.armedSince = now;
    }
    if (armed && (changed || now - this.armedSince > CLEAR_ARMED_AFTER_MS)) {
      this.ctx.setAttackMoveArmed(false);
      this.ctx.setPatrolArmed?.(false);
      this.armedSince = 0;
    }
    if (changed && this.ctx.isQueueMode()) {
      this.ctx.setQueueMode(false);
    }
    if (cleared && (this.ctx.isSelectMode?.() ?? false)) {
      this.ctx.setSelectMode?.(false);
    }
  }

  private baseView(): BaseView {
    return (
      this.ctx.getBaseView?.() ?? {
        researchBusy: false,
        nodes: [],
        structures: [],
        units: [],
        ore: 0,
        metal: 0,
      }
    );
  }

  private selectionKinds(selection: readonly number[]): SelectionKinds {
    const world = this.ctx.getWorld();
    const kinds: SelectionKinds = { any: false, combat: false, air: false };
    for (const id of selection) {
      const unit = world.units.find((item) => item.id === id);
      if (!unit || unit.hp <= 0) {
        continue;
      }
      kinds.any = true;
      const type = world.unitTypes.get(unit.typeId);
      // Packed buildings carry no weapon: they only move, stop and unpack.
      if (!type?.workerKind && !type?.deploysTo) {
        kinds.combat = true;
      }
      if (unit.air) {
        kinds.air = true;
      }
    }
    return kinds;
  }

  refresh(): void {
    const selection = this.ctx.getSelection();
    this.settleModes(selection);
    const hasSelection = selection.length > 0;
    const kinds = this.selectionKinds(selection);
    const actions: WorkerActions = this.ctx.getWorkerActions?.() ?? {
      canMine: false,
      canAssign: false,
      canSalvage: false,
    };
    // Only the commands this selection can use are shown; hidden ones are also disabled.
    const show = (node: HTMLButtonElement, visible: boolean): void => {
      node.hidden = !visible;
      node.disabled = !visible;
    };
    const combat = hasSelection && (kinds.combat || !kinds.any);
    show(this.attackButton, combat);
    show(this.holdButton, combat);
    show(this.patrolButton, combat);
    show(this.queueButton, combat);
    show(this.stopButton, hasSelection);
    show(this.salvageButton, actions.canSalvage);
    show(this.deployButton, hasSelection && this.deployableSelected(selection).length > 0);
    show(this.upgradeButton, hasSelection && this.canUpgrade(selection));
    this.refreshAir(selection);
    this.refreshMission();
    this.queueStrip.refresh();
    this.queueButton.classList.toggle('active', this.ctx.isQueueMode());
    const attackArmed = this.ctx.isAttackMoveArmed();
    const patrolArmed = this.ctx.isPatrolArmed?.() ?? false;
    this.attackButton.classList.toggle('active', attackArmed);
    this.patrolButton.classList.toggle('active', patrolArmed);
    this.holdButton.classList.toggle('active', combat && this.selectionHolds());
    // More than six commands: a third column, so the grid never climbs into the objective line.
    const visibleCommands = [...this.commandBar.children].filter(
      (node) => node instanceof HTMLButtonElement && !node.hidden,
    ).length;
    this.commandBar.classList.toggle('wide', visibleCommands > 6);
    const selectMode = this.ctx.isSelectMode?.() ?? false;
    const banner = attackArmed
      ? 'Attack: tap where to go, fighting on the way'
      : patrolArmed
        ? 'Patrol: tap the far end of the beat'
        : selectMode
          ? 'Select: tap units to add or drop them'
          : '';
    this.armedBanner.hidden = banner === '' || (!hasSelection && !selectMode);
    if (this.armedText.textContent !== banner) {
      this.armedText.textContent = banner;
    }
    this.selectModeButton.classList.toggle('active', selectMode);
    this.selectModeButton.setAttribute('aria-pressed', selectMode ? 'true' : 'false');
    this.root.classList.toggle('select-mode', selectMode);
    this.commandBar.hidden = !hasSelection;
    this.root.classList.toggle('left-handed', this.ctx.isLeftHanded());
    // The alert line lives outside the HUD shell; it mirrors through the root element.
    document.documentElement.dataset.hand = this.ctx.isLeftHanded() ? 'left' : 'right';
    this.root.classList.toggle('build-open', this.buildMenuOpen);
    this.root.classList.toggle('base-open', this.baseOpen);
    const placement = this.ctx.getPlacement?.() ?? null;
    const placing = placement !== null;
    this.root.classList.toggle('placing', placing);
    this.placementBar.classList.toggle('open', placing);
    if (placement) {
      this.placementName.textContent = placement.name;
      const why = placement.valid ? null : PLACEMENT_REASONS[placement.reason ?? ''] ?? "Can't build here";
      this.placementHint.textContent = why ?? 'Drag it, or tap the ground, to move it';
      this.placementBar.classList.toggle('invalid', !placement.valid);
      this.confirmPlacement.disabled = !placement.valid;
    }
    this.refreshGroups(selection);
    this.refreshBuildButton();
    this.buildDrawer.refresh();
    this.basePanel.refresh();
  }

  /** Build glows when the cheapest open unit is affordable and nothing is on order. */
  private refreshBuildButton(): void {
    const world = this.ctx.getWorld();
    const ore = world.resources.find((item) => item.player === 1)?.ore ?? 0;
    let cheapest = Number.POSITIVE_INFINITY;
    for (const item of this.ctx.getBuildItems?.() ?? []) {
      if (item.kind === 'unit' && !item.research && (item.disabledReason === null || item.disabledReason === 'Cannot afford')) {
        cheapest = Math.min(cheapest, item.ore);
      }
    }
    const pads = (this.ctx.getOwnPads?.() ?? []).length > 0;
    const ready = pads && ore >= cheapest && (this.ctx.getDropQueue?.() ?? []).length === 0;
    this.buildButton.classList.toggle('ready', ready);
    this.buildButton.classList.toggle('no-pad', !pads);
    const idle = this.idleWorkers(world).length;
    this.idleButton.hidden = idle === 0;
    if (this.idleCount.textContent !== String(idle)) {
      this.idleCount.textContent = String(idle);
      this.idleButton.setAttribute('aria-label', `${idle} idle worker${idle === 1 ? '' : 's'}`);
    }
  }

  private update(): void {
    // A veil that never reports (a lost promise) must not hold the timers back for good.
    if (!this.revealed && performance.now() - this.createdAt > REVEAL_FALLBACK_MS) {
      this.reveal();
    }
    const world = this.ctx.getWorld();
    this.refreshMission();
    const selection = this.ctx.getSelection();
    const stats = world.resources.find((item) => item.player === 1);
    const ownUnits = world.units.filter((unit) => unit.owner === 1 && unit.hp > 0);
    const workers = ownUnits.filter((unit) => {
      const type = world.unitTypes.get(unit.typeId);
      return type?.workerKind !== null && type?.workerKind !== undefined;
    }).length;
    this.oreValue.textContent = String(stats?.ore ?? 0);
    this.metalValue.textContent = String(stats?.metal ?? 0);
    this.workersValue.textContent = String(workers);
    // Packed buildings on their way don't count toward the unit cap, so they aren't shown here.
    const army = this.armyCount(world);
    this.unitsValue.replaceChildren(String(army), el('small', 'hud-res-cap', `/${UNIT_CAP}`));
    this.refresh();
    this.renderSelection(world, selection);
    this.drawMinimap(world);
  }

  private refreshGroups(selection: readonly number[]): void {
    const world = this.ctx.getWorld();
    const selected = selection.slice().sort((a, b) => a - b);
    for (const element of this.groupButtons) {
      const group = Number(element.dataset.group ?? '0');
      const members = this.ctx
        .groupMembers(group)
        .filter((id) => world.units.some((unit) => unit.id === id && unit.hp > 0))
        .sort((a, b) => a - b);
      const same =
        members.length > 0 &&
        members.length === selected.length &&
        members.every((id, index) => id === selected[index]);
      element.classList.toggle('selected', same);
      // An empty tile is a faint outline that says how to fill it.
      element.classList.toggle('empty', members.length === 0);
      const caption = element.querySelector('.group-caption');
      if (caption) {
        const text = members.length === 0 ? 'hold to save' : this.groupCaption(world, members);
        if (caption.textContent !== text) {
          caption.textContent = text;
        }
      }
    }
  }

  /** Every own combat unit (miners and haulers stay out of it). */
  private armyIds(): number[] {
    const world = this.ctx.getWorld();
    return world.units
      .filter((unit) => unit.owner === 1 && unit.hp > 0 && !world.unitTypes.get(unit.typeId)?.workerKind)
      .map((unit) => unit.id);
  }

  private selectAllArmy(): void {
    const ids = this.armyIds();
    const now = performance.now();
    this.ctx.setSelection(ids);
    // A second tap soon after centres the camera on the army.
    if (now - this.lastAllTap < GROUP_DOUBLE_TAP_MS && ids.length > 0) {
      const world = this.ctx.getWorld();
      const units = world.units.filter((unit) => ids.includes(unit.id));
      this.ctx.setCameraTarget(
        units.reduce((sum, unit) => sum + unit.x, 0) / units.length,
        units.reduce((sum, unit) => sum + unit.z, 0) / units.length,
      );
      this.lastAllTap = 0;
    } else {
      this.lastAllTap = now;
    }
    this.refresh();
  }

  private groupCaption(world: WorldState, members: readonly number[]): string {
    const roles = new Set<string>();
    for (const id of members) {
      const unit = world.units.find((item) => item.id === id);
      const role = unit ? world.unitTypes.get(unit.typeId)?.role : undefined;
      roles.add(role ?? 'unit');
    }
    const n = members.length;
    const only = roles.size === 1 ? [...roles][0] : undefined;
    const words = (only ? ROLE_PLURAL[only] : undefined) ?? ['unit', 'units'];
    return `${n} ${n === 1 ? words[0] : words[1]}`;
  }

  /** True when a selected vehicle has an upgrade it doesn't own yet and its research is done. */
  private canUpgrade(selection: readonly number[]): boolean {
    const world = this.ctx.getWorld();
    return selection.some((id) => {
      const unit = world.units.find((item) => item.id === id && item.owner === 1 && item.hp > 0);
      const kinds = unit ? (world.unitTypes.get(unit.typeId)?.upgrades ?? []) : [];
      return kinds.some(
        (kind) =>
          (kind === 'fireRate' || kind === 'armor' || kind === 'stealth') &&
          !unit?.upgrades.includes(kind) &&
          isUpgradeAvailable(world, 1, kind),
      );
    });
  }

  /** Selected units that can unfold into a structure right now. */
  private deployableSelected(selection: readonly number[]): number[] {
    // Cheap check first: the full base view is only built when a selected unit
    // is of a type that unfolds into a structure.
    const world = this.ctx.getWorld();
    const candidate = selection.some((id) => {
      const unit = world.units.find((item) => item.id === id);
      return unit ? Boolean(world.unitTypes.get(unit.typeId)?.deploysTo) : false;
    });
    if (!candidate) {
      return [];
    }
    const units = this.baseView().units;
    return selection.filter((id) => units.some((unit) => unit.id === id && unit.canDeploy));
  }

  private issueDeploy(): void {
    for (const unitId of this.deployableSelected(this.ctx.getSelection())) {
      this.ctx.baseAction?.({ kind: 'deploy', unitId });
    }
    this.refresh();
  }

  /** Tap on one of your structures: the landing pad opens Build, anything else opens Base. */
  openForStructure(structure: { id: number; owner: number; kind: string }): boolean {
    if (structure.owner !== 1) {
      return false;
    }
    // The selection is kept: closing the drawer gives the army back as it was.
    if (structure.kind === 'pad') {
      this.ctx.setSelectedPad?.(structure.id);
      this.setBuildMenu(true);
    } else {
      this.basePanel.focus(structure.id);
      this.setBase(true);
    }
    return true;
  }

  private setBase(open: boolean): void {
    if (!open) {
      this.basePanel.focus(null);
    }
    this.baseOpen = open;
    if (open) {
      this.buildMenuOpen = false;
      this.buildDrawer.setOpen(false);
    }
    this.basePanel.setOpen(open);
    this.refresh();
  }

  private setBuildMenu(open: boolean): void {
    if (open) {
      this.baseOpen = false;
      this.basePanel.setOpen(false);
    }
    this.buildMenuOpen = open;
    this.buildDrawer.setOpen(open);
    this.root.classList.toggle('build-open', open);
    this.refresh();
  }

  private unitLabel(typeId: string): string {
    return this.ctx.itemName?.(typeId) ?? typeId.split('.').pop() ?? typeId;
  }

  private portrait(className: string, typeId: string): HTMLSpanElement {
    const slot = el('span', className);
    const url = this.ctx.thumbnail?.('unit', typeId) ?? null;
    if (url) {
      slot.style.backgroundImage = `url(${url})`;
      slot.dataset.loaded = 'true';
    } else {
      slot.append(icon('unit', 'thumb-fallback'));
    }
    slot.dataset.typeId = typeId;
    return slot;
  }

  private fillPortrait(slot: HTMLElement): void {
    if (slot.dataset.loaded === 'true') {
      return;
    }
    const typeId = slot.dataset.typeId ?? '';
    const url = this.ctx.thumbnail?.('unit', typeId) ?? null;
    if (url) {
      slot.replaceChildren();
      slot.style.backgroundImage = `url(${url})`;
      slot.dataset.loaded = 'true';
    }
  }

  /** How many portraits fit between the minimap and the right-hand dock. */
  private portraitCapacity(): number {
    const width = this.root.clientWidth || window.innerWidth;
    // Between the minimap and the group tiles, less the count and the deselect button.
    const available = width - 156 - 142 - 316 - 8 - 70 - 52;
    return Math.max(1, Math.floor(available / 52));
  }

  private renderSelection(world: WorldState, selection: number[]): void {
    const alive = selection
      .map((id) => world.units.find((item) => item.id === id))
      .filter((unit): unit is NonNullable<typeof unit> => unit !== undefined);
    this.selectionPanel.hidden = selection.length === 0;
    if (selection.length === 0) {
      if (this.selectionSignature !== '') {
        this.selectionBody.replaceChildren();
        this.selectionRefs.clear();
        this.singleRefs = null;
        this.selectionSignature = '';
      }
      return;
    }
    const capacity = this.portraitCapacity();
    const signature = `${alive.length === 1 ? 'one' : 'many'}:${capacity}:${alive.map((unit) => `${unit.id}/${unit.typeId}`).join(',')}`;
    if (signature !== this.selectionSignature) {
      this.selectionSignature = signature;
      this.selectionRefs.clear();
      this.singleRefs = null;
      this.selectionBody.replaceChildren();
      this.selectionPanel.classList.toggle('single', alive.length === 1);
      const only = alive[0];
      if (alive.length === 1 && only) {
        this.buildSingle(world, only);
      } else {
        this.buildMany(alive, capacity);
      }
    }
    // Live values: HP, status line, cargo, late-loading portraits.
    for (const unit of alive) {
      const refs = this.selectionRefs.get(unit.id);
      if (refs) {
        const max = world.unitTypes.get(unit.typeId)?.hp ?? Math.max(1, unit.hp);
        const fraction = clamp01(unit.hp / Math.max(1, max));
        refs.fill.style.width = `${fraction * 100}%`;
        refs.fill.style.background = hpColour(fraction);
        this.fillPortrait(refs.img);
      }
    }
    const only = alive[0];
    if (this.singleRefs && only) {
      this.updateSingle(world, only);
    }
  }

  private buildMany(units: ReadonlyArray<WorldState['units'][number]>, capacity: number): void {
    const count = el('div', 'hud-selection-count');
    count.append(el('b', '', String(units.length)), el('span', '', 'selected'));
    const list = el('div', 'hud-selection-list');
    const shown = units.length > capacity ? capacity - 1 : units.length;
    for (const unit of units) {
      const tile = el('button', 'selection-icon');
      tile.type = 'button';
      tile.dataset.unitId = String(unit.id);
      tile.setAttribute('aria-label', `Select ${this.unitLabel(unit.typeId)} ${unit.id}`);
      const img = this.portrait('selection-thumb', unit.typeId);
      const bar = el('span', 'selection-hp');
      const fill = el('span', 'selection-hp-fill');
      bar.append(fill);
      tile.append(img, bar);
      tile.addEventListener('click', () => {
        this.ctx.setSelection([unit.id]);
      });
      this.selectionRefs.set(unit.id, { fill, img });
      // Tiles past the visible count stay in the DOM (tests and keyboard can reach them) but hidden.
      if (list.childElementCount >= shown) {
        tile.hidden = true;
      }
      list.append(tile);
    }
    if (units.length > shown) {
      list.append(el('span', 'selection-more', `+${units.length - shown}`));
    }
    this.selectionBody.append(count, list);
  }

  private buildSingle(world: WorldState, unit: WorldState['units'][number]): void {
    const type = world.unitTypes.get(unit.typeId);
    const tile = el('button', 'selection-icon selection-single-portrait');
    tile.type = 'button';
    tile.dataset.unitId = String(unit.id);
    tile.setAttribute('aria-label', `Centre on ${this.unitLabel(unit.typeId)}`);
    const unitId = unit.id;
    tile.addEventListener('click', () => {
      // Where the unit is now, not where it was when the panel was built.
      const now = this.ctx.getWorld().units.find((item) => item.id === unitId);
      if (now) {
        this.ctx.setCameraTarget(now.x, now.z);
      }
    });
    const img = this.portrait('selection-thumb', unit.typeId);
    const hpBar = el('span', 'selection-hp');
    const hpFill = el('span', 'selection-hp-fill');
    hpBar.append(hpFill);
    tile.append(img, hpBar);
    this.selectionRefs.set(unit.id, { fill: hpFill, img });

    const info = el('div', 'selection-info');
    const role =
      this.ctx.itemRole?.(unit.typeId) ??
      (type?.workerKind === 'oreMiner'
        ? 'Ore miner'
        : type?.workerKind === 'tug'
          ? 'Hauler'
          : (ROLE_TEXT[type?.role ?? ''] ?? 'Unit'));
    const head = el('div', 'selection-head');
    // Veterancy: gold chevrons (one per rank) and the kill count, once the unit has a kill.
    const rank = el('span', 'selection-rank');
    rank.hidden = true;
    head.append(el('span', 'selection-name', this.unitLabel(unit.typeId)), el('span', 'selection-role', role));
    const hp = el('div', 'bar');
    const hpInner = el('i', '');
    hp.append(hpInner);
    const statusRow = el('div', 'selection-status');
    const status = el('span', '');
    const cargoText = el('span', 'selection-cargo-text');
    statusRow.append(status, cargoText, rank);
    const cargo = el('div', 'bar thin');
    const cargoFill = el('i', '');
    cargo.append(cargoFill);
    info.append(head, hp, statusRow, cargo);
    this.selectionBody.append(tile, info);
    this.singleRefs = { hp: hpInner, status, cargo, cargoFill, cargoText, img, rank };
  }

  private updateSingle(world: WorldState, unit: WorldState['units'][number]): void {
    const refs = this.singleRefs;
    if (!refs) {
      return;
    }
    const type = world.unitTypes.get(unit.typeId);
    const fraction = clamp01(unit.hp / Math.max(1, type?.hp ?? unit.hp));
    refs.hp.style.width = `${fraction * 100}%`;
    refs.hp.style.background = hpColour(fraction);
    let status =
      unit.stance === 'hold'
        ? 'Holding · tap Hold to release'
        : unit.patrol
          ? 'Patrolling'
          : (ORDER_TEXT[unit.order.kind] ?? 'Idle');
    let cargo: { have: number; max: number; colour: string; noun: string } | null = null;
    if (unit.job) {
      status = WORKER_STAGE_TEXT[unit.job.stage] ?? status;
      const max = type?.carryCapacity ?? 0;
      if (max > 0) {
        const noun = unit.job.kind === 'oreMiner' ? 'ore' : (unit.job.cargo ?? 'metal');
        cargo = { have: Math.floor(unit.job.load), max, colour: noun === 'ore' ? 'var(--ore)' : '#b8c7d9', noun };
      }
    } else if (type?.workerKind) {
      status = type.workerKind === 'oreMiner' ? 'Idle · tap an ore field' : 'Idle · tap ore canisters or a station';
    }
    if (unit.air) {
      status = `${unit.air.mode === 'flying' ? 'Flying' : unit.air.mode === 'returning' ? 'Returning' : unit.air.mode === 'rearming' ? 'Rearming' : 'Landed'}`;
      cargo = null;
    }
    // Hit in the last two seconds (the sim keeps who hit it and when).
    const underFire = unit.lastHitTick !== undefined && world.tick - unit.lastHitTick <= UNDER_FIRE_TICKS;
    if (underFire) {
      status = 'Under fire';
    }
    refs.status.classList.toggle('under-fire', underFire);
    if (refs.status.textContent !== status) {
      refs.status.textContent = status;
    }
    const kills = unit.kills ?? 0;
    const rankName = RANK_NAMES[Math.min(3, unit.rank ?? 0)] ?? '';
    const killText = `${kills} ${kills === 1 ? 'kill' : 'kills'}`;
    // Short, so the status beside it keeps its room: "Veteran (4)", or "1 kill" before a rank.
    const rankText = kills > 0 ? (rankName ? `${rankName} (${kills})` : killText) : '';
    refs.rank.hidden = kills === 0;
    if (refs.rank.textContent !== rankText) {
      refs.rank.textContent = rankText;
      refs.rank.dataset.rank = String(Math.min(3, unit.rank ?? 0));
    }
    refs.cargo.hidden = cargo === null;
    refs.cargoText.textContent = cargo ? `${cargo.have}/${cargo.max} ${cargo.noun}` : '';
    if (cargo) {
      refs.cargoFill.style.width = `${clamp01(cargo.have / cargo.max) * 100}%`;
      refs.cargoFill.style.background = cargo.colour;
    }
  }

  private drawMinimap(world: WorldState): void {
    const context = this.minimap.getContext('2d');
    if (!context) {
      return;
    }
    const width = this.minimap.width;
    const height = this.minimap.height;
    context.clearRect(0, 0, width, height);
    context.fillStyle = '#0b1220';
    context.fillRect(0, 0, width, height);

    const map = world.map;
    const size = Math.min(width, height) - MINIMAP_MARGIN * 2;
    const offX = (width - size) / 2;
    const offY = (height - size) / 2;
    const half = map.size / 2;

    const cells = 32;
    // The ground never changes during a match: draw it once and copy it every redraw.
    if (!this.terrainCache || this.terrainCache.map !== map) {
      const layer = document.createElement('canvas');
      layer.width = width;
      layer.height = height;
      const paint = layer.getContext('2d');
      if (paint) {
        let minHeight = Number.POSITIVE_INFINITY;
        let maxHeight = Number.NEGATIVE_INFINITY;
        for (let index = 0; index < map.heights.length; index += 1) {
          const value = map.heights[index] ?? 0;
          if (value < minHeight) {
            minHeight = value;
          }
          if (value > maxHeight) {
            maxHeight = value;
          }
        }
        const span = Math.max(0.001, maxHeight - minHeight);
        for (let iz = 0; iz < cells; iz += 1) {
          for (let ix = 0; ix < cells; ix += 1) {
            const x = -half + ((ix + 0.5) / cells) * map.size;
            const z = -half + ((iz + 0.5) / cells) * map.size;
            const h = heightAt(map, x, z);
            paint.fillStyle = heightColour(clamp01((h - minHeight) / span));
            paint.fillRect(
              offX + (ix / cells) * size,
              offY + (iz / cells) * size,
              Math.ceil(size / cells) + 1,
              Math.ceil(size / cells) + 1,
            );
          }
        }
      }
      this.terrainCache = { map, canvas: layer };
    }
    context.drawImage(this.terrainCache.canvas, 0, 0);

    const toMap = (x: number, z: number): { x: number; y: number } => ({
      x: offX + ((x + half) / map.size) * size,
      y: offY + ((z + half) / map.size) * size,
    });

    for (const deposit of world.deposits) {
      const point = toMap(deposit.x, deposit.z);
      // The same ore pink and metal blue as everywhere else.
      context.fillStyle = deposit.kind === 'ore' ? '#ff5fc8' : '#8fc8ff';
      context.fillRect(point.x - 2, point.y - 2, 4, 4);
    }

    if (world.fogEnabled) {
      for (let iz = 0; iz < cells; iz += 1) {
        for (let ix = 0; ix < cells; ix += 1) {
          const state = cellState(
            world,
            1,
            -half + ((ix + 0.5) / cells) * map.size,
            -half + ((iz + 0.5) / cells) * map.size,
          );
          if (state === 2) {
            continue;
          }
          context.fillStyle = state === 0 ? 'rgba(0,0,0,1)' : 'rgba(0,0,0,0.5)';
          context.fillRect(
            offX + (ix / cells) * size,
            offY + (iz / cells) * size,
            Math.ceil(size / cells) + 1,
            Math.ceil(size / cells) + 1,
          );
        }
      }
    }

    for (const structure of world.structures) {
      const point = toMap(structure.x, structure.z);
      const type = world.structureTypes.get(structure.typeId);
      context.fillStyle =
        structure.owner === 1 ? '#6cf58a' : isHostile(world, 1, structure.owner) ? '#ff5c5c' : '#8fe0a8';
      const radius = type?.kind === 'pad' ? 4 : 2.5;
      context.beginPath();
      context.arc(point.x, point.y, radius, 0, Math.PI * 2);
      context.fill();
    }

    const vision = world.fogEnabled ? world.vision.find((item) => item.player === 1) : undefined;
    if (vision) {
      for (const contact of vision.contacts) {
        const point = toMap(contact.x, contact.z);
        context.fillStyle = '#c8c8c8';
        context.beginPath();
        context.arc(point.x, point.y, 3, 0, Math.PI * 2);
        context.fill();
      }
    }

    for (const marker of missionMarkers(world.mission)) {
      const point = toMap(marker.x, marker.z);
      const edge = toMap(marker.x + marker.radius, marker.z);
      context.strokeStyle = '#ffd23f';
      context.lineWidth = 2;
      context.beginPath();
      context.arc(point.x, point.y, Math.max(4, Math.hypot(edge.x - point.x, edge.y - point.y)), 0, Math.PI * 2);
      context.stroke();
    }

    for (const unit of world.units) {
      const point = toMap(unit.x, unit.z);
      context.fillStyle = unit.owner === 1 ? '#4ea3ff' : isHostile(world, 1, unit.owner) ? '#ff5c5c' : '#9fd8a8';
      context.beginPath();
      context.arc(point.x, point.y, unit.owner === 1 ? 3 : 2.5, 0, Math.PI * 2);
      context.fill();
    }

    // Fresh alerts ping their spot.
    const now = performance.now();
    for (const alert of this.ctx.getAlerts?.() ?? []) {
      const age = now - alert.at;
      if (age < 0 || age > PING_MS || alert.kind === 'notEnoughResources' || alert.kind === 'refused') {
        continue;
      }
      const point = toMap(alert.x, alert.z);
      const phase = (age % 1000) / 1000;
      context.strokeStyle = GOOD_ALERT_KINDS.has(alert.kind)
        ? `rgba(95, 224, 138, ${1 - phase})`
        : `rgba(255, 80, 80, ${1 - phase})`;
      context.lineWidth = 2;
      context.beginPath();
      context.arc(point.x, point.y, 4 + phase * 14, 0, Math.PI * 2);
      context.stroke();
    }

    const footprint = this.ctx.cameraFootprint();
    this.lastFootprint = footprint.map((point) => ({ ...point }));
    const visible = clipToMapSquare(footprint, half);
    if (visible.length >= 3) {
      context.strokeStyle = '#e8edf5';
      context.lineWidth = 1.5;
      context.beginPath();
      const first = visible[0];
      if (first) {
        const start = toMap(first.x, first.z);
        context.moveTo(start.x, start.y);
      }
      for (let index = 1; index < visible.length; index += 1) {
        const point = visible[index];
        if (!point) {
          continue;
        }
        const p = toMap(point.x, point.z);
        context.lineTo(p.x, p.y);
      }
      context.closePath();
      context.stroke();
    }

    this.minimapRedraws += 1;
  }

  /**
   * Objective line, top right under pause. New information (a mission message or a changed
   * objective) drops it open for a few seconds; otherwise it folds up to a small list icon so it
   * never sits over the battlefield. Tapping it always opens the full objectives sheet.
   */
  private refreshMission(): void {
    const world = this.ctx.getWorld();
    const mission = world.mission;
    this.objectiveLine.hidden = !mission;
    if (!mission) {
      return;
    }
    const now = Date.now();
    // Queue every new message: two can fire on the same tick (a step and its top-up), and each
    // must stay long enough to read.
    for (const message of mission.messages) {
      if (message.seq > this.messageSeq) {
        this.messageSeq = message.seq;
        this.messageQueue.push({ speaker: message.speaker, text: message.text });
      }
    }
    const showingMessage = this.objectiveText.dataset.showing === 'message';
    // Under the loading veil a message waits; its time starts when the battlefield shows.
    const shownFor = now - this.messageShownAt;
    const due =
      !showingMessage ||
      now > this.messageUntil ||
      (this.messageQueue.length > 0 && shownFor >= MESSAGE_MIN_MS);
    const next = this.revealed || !showingMessage ? (due ? this.messageQueue.shift() : undefined) : undefined;
    if (next) {
      this.messageShownAt = now;
      this.messageUntil = now + MESSAGE_SHOW_MS;
      this.expandedUntil = Math.max(this.expandedUntil, this.messageUntil);
      const message = el('span', 'hud-toast');
      if (next.speaker) {
        message.append(el('strong', '', `${editionText(next.speaker)}: `));
      }
      message.append(document.createTextNode(editionText(next.text)));
      this.objectiveText.replaceChildren(message);
      this.objectiveLine.classList.add('message');
      this.objectiveText.dataset.showing = 'message';
    } else if (!(showingMessage && (now <= this.messageUntil || !this.revealed))) {
      const current =
        mission.objectives.find((objective) => objective.kind === 'primary' && objective.status === 'active') ??
        mission.objectives.find((objective) => objective.status === 'active');
      const text = current ? editionText(current.text) : 'All objectives done';
      if (this.objectiveText.dataset.showing !== text) {
        // A changed objective is new information; going back to the same one after a message is not.
        if (text !== this.lastObjectiveText) {
          this.lastObjectiveText = text;
          if (this.revealed) {
            this.expandedUntil = Math.max(this.expandedUntil, now + OBJECTIVE_SHOW_MS);
          }
        }
        this.objectiveText.dataset.showing = text;
        this.objectiveText.textContent = text;
        this.objectiveLine.classList.remove('message');
      }
    }
    // The mission clock: a hold timer, or the time limit; red in the last minute.
    const clock = missionClock(world);
    this.objectiveClock.hidden = clock === null;
    this.objectiveLine.classList.toggle('timed', clock !== null);
    if (clock) {
      const text = clockText(clock);
      if (this.objectiveClock.textContent !== text) {
        this.objectiveClock.textContent = text;
      }
      const urgent = clock.secondsLeft <= CLOCK_URGENT_SEC;
      this.objectiveClock.classList.toggle('urgent', urgent);
      this.objectiveClock.dataset.kind = clock.kind;
      this.objectiveClock.title = clock.kind === 'hold' ? 'Time left to hold' : 'Time left in the mission';
    }
    const expanded = now < this.expandedUntil;
    if (this.objectiveLine.classList.contains('expanded') !== expanded) {
      this.objectiveLine.classList.toggle('expanded', expanded);
    }
  }

  private selectedAircraft(selection: readonly number[]) {
    const world = this.ctx.getWorld();
    return world.units.filter(
      (unit) => unit.owner === 1 && unit.hp > 0 && unit.air !== null && selection.includes(unit.id),
    );
  }

  private refreshAir(selection: readonly number[]): void {
    const craft = this.selectedAircraft(selection);
    const any = craft.length > 0;
    this.airButton.hidden = !any;
    this.airButton.disabled = !any;
    this.airInfo.hidden = !any;
    if (!any) {
      return;
    }
    const flying = craft.some((unit) => unit.air?.mode === 'flying' || unit.air?.mode === 'returning');
    const label = flying ? 'Recall' : 'Launch';
    const caption = this.airButton.querySelector('.hud-cmd-label');
    if (caption && caption.textContent !== label) {
      caption.textContent = label;
      this.airButton.setAttribute('aria-label', label);
    }
    this.airButton.disabled = false;
    // Every selected craft counts: total ammo, and the fuel of the one that runs dry first.
    let ammo = 0;
    let fuel = Number.POSITIVE_INFINITY;
    let rearming = 0;
    for (const unit of craft) {
      if (!unit.air) {
        continue;
      }
      ammo += unit.air.ammo;
      fuel = Math.min(fuel, unit.air.fuelLeft);
      if (unit.air.mode === 'rearming') {
        rearming += 1;
      }
    }
    const fuelText = `${craft.length > 1 ? 'lowest fuel' : 'Fuel'} ${Math.max(0, Math.round(fuel))}s`;
    const head = craft.length > 1 ? `${craft.length} craft · ammo ${ammo}` : `Ammo ${ammo}`;
    this.airInfo.textContent = `${head} · ${fuelText}${rearming > 0 ? ' · rearming' : ''}`;
  }

  private issueAir(): void {
    const craft = this.selectedAircraft(this.ctx.getSelection());
    if (craft.length === 0) {
      return;
    }
    const flying = craft.some((unit) => unit.air?.mode === 'flying' || unit.air?.mode === 'returning');
    this.ctx.sendCommand({
      kind: 'air',
      unitIds: craft.map((unit) => unit.id),
      action: flying ? 'recall' : 'launch',
      tick: this.ctx.getWorld().tick + 1,
      issuer: 1,
    });
  }

  private issueHold(): void {
    const selection = this.ctx.getSelection();
    if (selection.length === 0) {
      return;
    }
    const world = this.ctx.getWorld();
    this.ctx.sendCommand({
      kind: 'hold',
      unitIds: selection,
      tick: world.tick + 1,
      issuer: 1,
    });
  }

  private issueStop(): void {
    const selection = this.ctx.getSelection();
    if (selection.length === 0) {
      return;
    }
    const world = this.ctx.getWorld();
    this.ctx.sendCommand({
      kind: 'stop',
      unitIds: selection,
      tick: world.tick + 1,
      issuer: 1,
    });
  }

  /**
   * Holding a filled group tile opens a small menu above it: save the current selection over it,
   * or clear it. Holding an empty tile still saves straight away.
   */
  private openGroupMenu(group: number, element: HTMLButtonElement): void {
    const hasSelection = this.ctx.getSelection().length > 0;
    this.groupMenuSave.hidden = !hasSelection;
    this.groupMenu.dataset.group = String(group);
    this.groupMenu.hidden = false;
    // Centre the menu over the tile, inside the strip's box.
    const left = element.offsetLeft + element.offsetWidth / 2;
    this.groupMenu.style.left = `${left}px`;
    window.setTimeout(() => {
      document.addEventListener('pointerdown', this.onGroupMenuOutside, true);
    }, 0);
  }

  private closeGroupMenu(): void {
    this.groupMenu.hidden = true;
    document.removeEventListener('pointerdown', this.onGroupMenuOutside, true);
  }

  private readonly onGroupMenuOutside = (event: PointerEvent): void => {
    if (event.target instanceof Node && this.groupMenu.contains(event.target)) {
      return;
    }
    this.closeGroupMenu();
  };

  private assignGroup(group: number, element: HTMLButtonElement): void {
    this.ctx.assignGroup(group);
    element.classList.add('assigned');
    window.setTimeout(() => {
      element.classList.remove('assigned');
    }, 600);
    this.refresh();
  }

  private attachGroupHandlers(element: HTMLButtonElement, group: number): void {
    let longFired = false;
    let timer: number | null = null;
    const clear = (): void => {
      if (timer !== null) {
        window.clearTimeout(timer);
        timer = null;
      }
    };
    element.addEventListener('pointerdown', (event) => {
      event.preventDefault();
      longFired = false;
      clear();
      timer = window.setTimeout(() => {
        timer = null;
        longFired = true;
        const filled = this.ctx.groupMembers(group).length > 0;
        if (filled) {
          this.openGroupMenu(group, element);
        } else if (this.ctx.getSelection().length > 0) {
          this.assignGroup(group, element);
        } else {
          // Nothing to save: say how instead of flashing "saved".
          this.ctx.notify?.('Select units first, then hold a tile to save them');
        }
      }, GROUP_LONG_PRESS_MS);
    });
    element.addEventListener('pointerleave', () => {
      // Sliding off the tile is not a hold.
      clear();
    });
    element.addEventListener('pointerup', (event) => {
      event.preventDefault();
      clear();
      if (longFired) {
        longFired = false;
        return;
      }
      const now = performance.now();
      if (
        this.lastGroupTap &&
        this.lastGroupTap.group === group &&
        now - this.lastGroupTap.time < GROUP_DOUBLE_TAP_MS
      ) {
        this.ctx.centerGroup(group);
        this.lastGroupTap = null;
      } else {
        this.ctx.selectGroup(group);
        this.lastGroupTap = { group, time: now };
      }
    });
    element.addEventListener('pointercancel', () => {
      clear();
      longFired = false;
    });
  }

  private readonly onMinimapDown = (event: PointerEvent): void => {
    event.preventDefault();
    event.stopPropagation();
    this.minimapPointer = event.pointerId;
    try {
      this.minimap.setPointerCapture(event.pointerId);
    } catch {
      // Best effort.
    }
    if (event.pointerType === 'mouse' && event.button === 2) {
      this.orderFromMinimap(event.clientX, event.clientY);
      return;
    }
    this.jumpFromMinimap(event.clientX, event.clientY);
  };

  private readonly onMinimapMove = (event: PointerEvent): void => {
    if (this.minimapPointer !== event.pointerId) {
      return;
    }
    event.preventDefault();
    this.jumpFromMinimap(event.clientX, event.clientY);
  };

  private readonly onMinimapUp = (event: PointerEvent): void => {
    if (this.minimapPointer === event.pointerId) {
      this.minimapPointer = null;
    }
  };

  private readonly onMinimapContext = (event: Event): void => {
    event.preventDefault();
  };

  private worldFromMinimap(clientX: number, clientY: number): { x: number; z: number } {
    const world = this.ctx.getWorld();
    const rect = this.minimap.getBoundingClientRect();
    // The map is drawn inside a margin; taps are mapped the same way.
    const marginX = (MINIMAP_MARGIN / this.minimap.width) * rect.width;
    const marginY = (MINIMAP_MARGIN / this.minimap.height) * rect.height;
    const u = clamp01((clientX - rect.left - marginX) / Math.max(1, rect.width - marginX * 2));
    const v = clamp01((clientY - rect.top - marginY) / Math.max(1, rect.height - marginY * 2));
    return {
      x: (u - 0.5) * world.map.size,
      z: (v - 0.5) * world.map.size,
    };
  }

  private jumpFromMinimap(clientX: number, clientY: number): void {
    const point = this.worldFromMinimap(clientX, clientY);
    this.ctx.setCameraTarget(point.x, point.z);
  }

  private orderFromMinimap(clientX: number, clientY: number): void {
    const selection = this.ctx.getSelection();
    if (selection.length === 0) {
      return;
    }
    const world = this.ctx.getWorld();
    const point = this.worldFromMinimap(clientX, clientY);
    this.ctx.sendCommand({
      kind: 'move',
      unitIds: selection,
      x: point.x,
      z: point.z,
      queue: false,
      tick: world.tick + 1,
      issuer: 1,
    });
  }
}
