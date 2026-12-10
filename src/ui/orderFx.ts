/**
 * Screen-space feedback for orders and gestures, drawn as a few pooled DOM nodes over the
 * battlefield (no per-frame work: each mark is one CSS animation).
 *
 * - ring: a short pulse where an order landed (red on an attack target, gold on a deposit).
 * - line: a dashed line from the selected units to a patrol point.
 * - press: a ring under the finger that fills while a long press arms, then glows when armed.
 */
export type RingTone = 'attack' | 'mine' | 'refused';

const RING_MS = 650;
const LINE_MS = 900;

export class OrderFx {
  private readonly layer: HTMLDivElement;
  private readonly rings: HTMLDivElement[] = [];
  private nextRing = 0;
  private readonly lineNode: HTMLDivElement;
  private readonly pressNode: HTMLDivElement;
  private lineTimer: number | null = null;

  constructor(host: HTMLElement = document.body) {
    this.layer = document.createElement('div');
    this.layer.className = 'order-fx';
    this.layer.setAttribute('aria-hidden', 'true');
    for (let i = 0; i < 3; i += 1) {
      const ring = document.createElement('div');
      ring.className = 'order-ring';
      ring.hidden = true;
      ring.addEventListener('animationend', () => {
        ring.hidden = true;
      });
      this.rings.push(ring);
      this.layer.append(ring);
    }
    this.lineNode = document.createElement('div');
    this.lineNode.className = 'order-line';
    this.lineNode.hidden = true;
    this.pressNode = document.createElement('div');
    this.pressNode.className = 'press-ring';
    this.pressNode.hidden = true;
    this.layer.append(this.lineNode, this.pressNode);
    host.append(this.layer);
  }

  ring(x: number, y: number, tone: RingTone): void {
    const ring = this.rings[this.nextRing];
    this.nextRing = (this.nextRing + 1) % this.rings.length;
    if (!ring) {
      return;
    }
    ring.dataset.tone = tone;
    ring.style.left = `${x}px`;
    ring.style.top = `${y}px`;
    ring.hidden = false;
    ring.classList.remove('on');
    void ring.offsetWidth;
    ring.classList.add('on');
    ring.style.animationDuration = `${RING_MS}ms`;
  }

  line(fromX: number, fromY: number, toX: number, toY: number): void {
    const length = Math.hypot(toX - fromX, toY - fromY);
    if (length < 4) {
      return;
    }
    const angle = Math.atan2(toY - fromY, toX - fromX);
    const node = this.lineNode;
    node.style.left = `${fromX}px`;
    node.style.top = `${fromY}px`;
    node.style.width = `${length}px`;
    node.style.transform = `rotate(${angle}rad)`;
    node.hidden = false;
    node.classList.remove('on');
    void node.offsetWidth;
    node.classList.add('on');
    if (this.lineTimer !== null) {
      window.clearTimeout(this.lineTimer);
    }
    this.lineTimer = window.setTimeout(() => {
      this.lineTimer = null;
      node.hidden = true;
    }, LINE_MS);
  }

  /** A long press started here: the ring fills over `ms`. */
  pressStart(x: number, y: number, ms: number): void {
    const node = this.pressNode;
    node.style.left = `${x}px`;
    node.style.top = `${y}px`;
    node.style.animationDuration = `${ms}ms`;
    node.classList.remove('armed', 'filling');
    node.hidden = false;
    void node.offsetWidth;
    node.classList.add('filling');
  }

  pressArmed(): void {
    if (!this.pressNode.hidden) {
      this.pressNode.classList.add('armed');
    }
  }

  pressEnd(): void {
    this.pressNode.hidden = true;
    this.pressNode.classList.remove('armed', 'filling');
  }

  dispose(): void {
    if (this.lineTimer !== null) {
      window.clearTimeout(this.lineTimer);
    }
    this.layer.remove();
  }
}
