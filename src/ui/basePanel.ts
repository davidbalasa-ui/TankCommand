import { button } from './controls';
import { icon, resourceIcon } from './icons';
import { armConfirm, guardOpeningTap } from './widgets';

export interface ResearchNodeView {
  id: string;
  name: string;
  /** What it unlocks, by name ("Javelin, Harpoon Battery"). */
  unlocks: string;
  /** "Research Sensors, then Aviation": the steps one tap starts. */
  label: string;
  /** Price and time of the first step. */
  ore: number;
  metal: number;
  timeSec: number;
  state: 'done' | 'researching' | 'queued' | 'available';
  reason: string | null;
  progress: number;
}

export interface StructureActionView {
  id: number;
  name: string;
  kind: string;
  hpPercent: number;
  busy: 'pack' | 'dismantle' | null;
  canPack: boolean;
  canDismantle: boolean;
}

export interface UpgradeView {
  kind: 'fireRate' | 'armor' | 'stealth';
  label: string;
  have: boolean;
  reason: string | null;
}

export interface UnitActionView {
  id: number;
  name: string;
  hpPercent: number;
  canDeploy: boolean;
  deployReason: string | null;
  upgrades: UpgradeView[];
}

export interface BaseView {
  /** Research is running or waiting; one at a time per side. */
  researchBusy: boolean;
  nodes: ResearchNodeView[];
  structures: StructureActionView[];
  units: UnitActionView[];
  ore: number;
  metal: number;
}

export type BaseAction =
  | { kind: 'research'; nodeId: string }
  | { kind: 'cancelResearch'; nodeId?: string }
  | { kind: 'pack'; structureId: number }
  | { kind: 'dismantle'; structureId: number }
  | { kind: 'deploy'; unitId: number }
  | { kind: 'upgrade'; targetId: number; upgrade: 'fireRate' | 'armor' | 'stealth' };

export interface BasePanelHost {
  getView: () => BaseView;
  act: (action: BaseAction) => boolean;
}

function dyn(id: string, label: string, onClick: () => void): HTMLButtonElement {
  const element = document.createElement('button');
  element.type = 'button';
  element.textContent = label;
  element.dataset.controlId = id;
  element.addEventListener('click', onClick);
  return element;
}

const REASONS: Record<string, string> = {
  unaffordable: 'Not enough ore or metal',
  researchBusy: 'After the current research',
  notResearched: 'Research it first',
  alreadyHave: 'Owned',
};

export function reasonText(code: string | null): string | null {
  if (code === null) {
    return null;
  }
  return REASONS[code] ?? code;
}

const BUSY_TEXT: Record<'pack' | 'dismantle', string> = { pack: 'packing up', dismantle: 'dismantling' };

/** "120 ore · 40 metal · 30s" with the resource icons the Build cards use. */
function costLine(ore: number, metal: number, seconds: number | null): HTMLSpanElement {
  const row = document.createElement('span');
  row.className = 'base-cost card-cost';
  const part = (kind: 'ore' | 'metal', amount: number): void => {
    const piece = document.createElement('span');
    piece.className = 'cost-part';
    piece.append(resourceIcon(kind, 12), String(amount));
    row.append(piece);
  };
  if (ore > 0) {
    part('ore', ore);
  }
  if (metal > 0) {
    part('metal', metal);
  }
  if (seconds !== null) {
    const time = document.createElement('span');
    time.className = 'cost-time';
    time.textContent = `${seconds}s`;
    row.append(time);
  }
  return row;
}

/**
 * Bottom sheet for research, structure actions and per-vehicle actions. It is rebuilt only when
 * its structure changes (what is listed, and in which state); ore, metal, hit points and the
 * reasons a button is off are updated in place, so a button never moves under a finger.
 */
export class BasePanel {
  readonly element: HTMLDivElement;
  private readonly content: HTMLDivElement;
  private readonly host: BasePanelHost;
  private signature = '';
  private readonly bars = new Map<string, HTMLSpanElement>();
  /** In-place updaters for the rows on screen, run with each new view. */
  private updaters: Array<(view: BaseView) => void> = [];
  private open = false;
  /** The building that was tapped to open the panel: listed first and marked. */
  private focusId: number | null = null;

  constructor(host: BasePanelHost, onClose: () => void) {
    this.host = host;
    this.element = document.createElement('div');
    this.element.className = 'hud-base-panel';
    this.element.dataset.hudItem = 'basePanel';
    const header = document.createElement('div');
    header.className = 'drawer-header';
    const title = document.createElement('h2');
    title.className = 'drawer-title';
    title.textContent = 'Base';
    const close = button('inGame', 'baseClose', 'Close', () => {
      onClose();
    });
    close.classList.add('drawer-close');
    close.setAttribute('aria-label', 'Close');
    close.replaceChildren(icon('x'));
    header.append(title, close);
    this.content = document.createElement('div');
    this.content.className = 'build-content';
    this.element.append(header, this.content);
    guardOpeningTap(this.element, () => this.open);
  }

  /** The structure the player tapped (null: none). */
  focus(structureId: number | null): void {
    if (this.focusId !== structureId) {
      this.focusId = structureId;
      this.signature = '';
    }
  }

  setOpen(open: boolean): void {
    this.open = open;
    if (!open) {
      this.content.replaceChildren();
      this.signature = '';
      this.updaters = [];
    }
  }

  refresh(): void {
    if (!this.open) {
      return;
    }
    const view = this.host.getView();
    const signature = this.structureOf(view);
    if (signature !== this.signature) {
      this.signature = signature;
      this.bars.clear();
      this.updaters = [];
      this.content.replaceChildren();
      // Opened from the Upgrade command, the selected vehicles' upgrades come first; opened from
      // a building, that building comes first.
      this.renderUnits(view);
      this.renderFocus(view);
      this.renderResearch(view);
      this.renderStructures(view);
      const marked = this.content.querySelector<HTMLElement>('.base-row.focused');
      marked?.scrollIntoView?.({ block: 'nearest' });
    }
    for (const update of this.updaters) {
      update(view);
    }
    for (const node of view.nodes) {
      const bar = this.bars.get(node.id);
      if (bar) {
        bar.style.width = `${Math.round(node.progress * 100)}%`;
      }
    }
  }

  /** What is listed and in which state; not resources, hit points or reasons (updated in place). */
  private structureOf(view: BaseView): string {
    return JSON.stringify([
      this.focusId,
      view.nodes.map((node) => [node.id, node.state, node.label, node.unlocks]),
      view.structures.map((item) => [item.id, item.name, item.busy, item.canPack, item.canDismantle]),
      view.units.map((unit) => [unit.id, unit.canDeploy, unit.upgrades.map((upgrade) => [upgrade.kind, upgrade.have])]),
    ]);
  }

  private section(text: string): void {
    const title = document.createElement('div');
    title.className = 'build-section-title';
    title.textContent = text;
    this.content.append(title);
  }

  private act(action: BaseAction): void {
    this.host.act(action);
    this.signature = '';
    this.refresh();
  }

  private row(label: string, detail: string | HTMLElement): { row: HTMLDivElement; bar: HTMLSpanElement; small: HTMLElement } {
    const row = document.createElement('div');
    row.className = 'base-row';
    const text = document.createElement('span');
    text.className = 'base-row-text';
    text.textContent = label;
    const small = document.createElement('small');
    if (typeof detail === 'string') {
      small.textContent = detail;
    } else {
      small.append(detail);
    }
    text.append(small);
    const track = document.createElement('span');
    track.className = 'base-bar';
    const bar = document.createElement('span');
    track.append(bar);
    row.append(text, track);
    return { row, bar, small };
  }

  /** A short line under a row saying why its button is off (touch has no tooltips). */
  private reasonNote(row: HTMLElement): HTMLElement {
    const note = document.createElement('span');
    note.className = 'base-reason';
    row.append(note);
    return note;
  }

  private renderResearch(view: BaseView): void {
    if (view.nodes.length === 0) {
      return;
    }
    // The same unlocks as the locked cards in the drop menu; starting one here is the same order.
    this.section('Research');
    for (const node of view.nodes) {
      const detail = document.createElement('span');
      detail.append(costLine(node.ore, node.metal, node.timeSec));
      const stateText = document.createElement('span');
      detail.append(node.unlocks ? ` · ${node.unlocks}` : '', stateText);
      const { row, bar } = this.row(node.name, detail);
      row.dataset.researchNode = node.id;
      row.dataset.researchState = node.state;
      this.bars.set(node.id, bar);
      bar.style.width = `${Math.round(node.progress * 100)}%`;
      let start: HTMLButtonElement | null = null;
      if (node.state === 'researching' || node.state === 'queued') {
        const cancel = dyn(`inGame.cancelResearch.${node.id}`, 'Cancel', () => {
          this.act({ kind: 'cancelResearch', nodeId: node.id });
        });
        row.append(cancel);
      } else if (node.state !== 'done') {
        start = dyn(`inGame.research.${node.id}`, node.label, () => {
          this.act({ kind: 'research', nodeId: node.id });
        });
        row.append(start);
      }
      const nodeId = node.id;
      this.updaters.push((next) => {
        const now = next.nodes.find((item) => item.id === nodeId);
        if (!now) {
          return;
        }
        const state =
          now.state === 'done'
            ? 'Done'
            : now.state === 'researching'
              ? 'Researching'
              : now.state === 'queued'
                ? 'Next'
                : (reasonText(now.reason) ?? '');
        const text = state ? ` · ${state}` : '';
        if (stateText.textContent !== text) {
          stateText.textContent = text;
        }
        if (start) {
          start.disabled = next.researchBusy || now.reason !== null;
        }
      });
      this.content.append(row);
    }
  }

  /** The tapped building first, marked, with its own actions. */
  private renderFocus(view: BaseView): void {
    const item = view.structures.find((entry) => entry.id === this.focusId);
    if (!item) {
      return;
    }
    this.section('This building');
    this.structureRow(item, true);
  }

  private renderStructures(view: BaseView): void {
    const others = view.structures.filter((entry) => entry.id !== this.focusId);
    if (others.length === 0) {
      return;
    }
    this.section(this.focusId !== null && others.length < view.structures.length ? 'All structures' : 'Structures');
    for (const item of others) {
      this.structureRow(item, false);
    }
  }

  private structureRow(item: StructureActionView, focused: boolean): void {
    const { row, small } = this.row(item.name, '');
    row.dataset.structureId = String(item.id);
    row.classList.toggle('focused', focused);
    if (item.canPack) {
      const pack = dyn(`inGame.pack.${item.id}`, 'Pack', () => {
        this.act({ kind: 'pack', structureId: item.id });
      });
      pack.disabled = item.busy !== null;
      row.append(pack);
    }
    if (item.canDismantle) {
      const dismantle = dyn(`inGame.dismantle.${item.id}`, 'Dismantle', () => {
        this.act({ kind: 'dismantle', structureId: item.id });
      });
      dismantle.classList.add('danger');
      dismantle.disabled = item.busy !== null;
      // It can't be undone: the first tap asks, the second dismantles.
      armConfirm(dismantle, 'Sure?');
      row.append(dismantle);
    }
    const id = item.id;
    this.updaters.push((next) => {
      const now = next.structures.find((entry) => entry.id === id);
      if (!now) {
        return;
      }
      const text = `${now.hpPercent}% hp${now.busy ? ` · ${BUSY_TEXT[now.busy]}` : ''}`;
      if (small.textContent !== text) {
        small.textContent = text;
      }
    });
    this.content.append(row);
  }

  private renderUnits(view: BaseView): void {
    if (view.units.length === 0) {
      return;
    }
    this.section('Selected vehicles');
    for (const unit of view.units) {
      const { row, small } = this.row(unit.name, '');
      row.dataset.unitId = String(unit.id);
      if (unit.canDeploy || unit.deployReason !== null) {
        const deploy = dyn(`inGame.deploy.${unit.id}`, 'Deploy', () => {
          this.act({ kind: 'deploy', unitId: unit.id });
        });
        deploy.disabled = !unit.canDeploy;
        row.append(deploy);
      }
      const buttons: Array<{ kind: UpgradeView['kind']; node: HTMLButtonElement }> = [];
      for (const upgrade of unit.upgrades) {
        // "Fire rate 100O 50M" reads as a number: spell the price out.
        const name = upgrade.label.replace(/ (\d+)O (\d+)M$/, ' · $1 ore, $2 metal');
        const label = upgrade.have ? `${name} ✓` : name;
        const up = dyn(`inGame.upgrade.${unit.id}.${upgrade.kind}`, label, () => {
          this.act({ kind: 'upgrade', targetId: unit.id, upgrade: upgrade.kind });
        });
        buttons.push({ kind: upgrade.kind, node: up });
        row.append(up);
      }
      const note = this.reasonNote(row);
      const id = unit.id;
      this.updaters.push((next) => {
        const now = next.units.find((entry) => entry.id === id);
        if (!now) {
          return;
        }
        const hp = `${now.hpPercent}% hp`;
        if (small.textContent !== hp) {
          small.textContent = hp;
        }
        let why: string | null = null;
        for (const { kind, node } of buttons) {
          const upgrade = now.upgrades.find((entry) => entry.kind === kind);
          node.disabled = !upgrade || upgrade.have || upgrade.reason !== null;
          if (upgrade && !upgrade.have && upgrade.reason !== null) {
            why ??= reasonText(upgrade.reason);
          }
        }
        const text = why ?? '';
        if (note.textContent !== text) {
          note.textContent = text;
        }
      });
      this.content.append(row);
    }
  }
}
