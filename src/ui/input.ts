import { isAllied } from '../sim/diplomacy';
import type { RenderView } from '../render/renderer';
import type { WorldState } from '../sim/types';
import { CAMERA_EDGE_BAND, CAMERA_FOV_DEG } from '../sim/tuning';
import {
  BOX_DRAG_THRESHOLD,
  DOUBLE_TAP_DISTANCE,
  DOUBLE_TAP_MS,
  FLING_DECAY_SEC,
  FLING_HOLD_MS,
  FLING_MAX_SPEED,
  FLING_MIN_SPAN_MS,
  FLING_MIN_SPEED,
  FLING_STOP_SPEED,
  FLING_WINDOW_MS,
  KEY_ROTATE_SPEED,
  LONG_PRESS_MS,
  MIN_PINCH_DISTANCE,
  MOUSE_ROTATE_SPEED,
  PINCH_ROTATE_DEADZONE,
  TAP_MAX_MOVE,
  TAP_MAX_MS,
  TOUCH_DRAG_THRESHOLD,
} from './inputTuning';
import { OrderFx } from './orderFx';

export interface IssuedCommand {
  kind: 'move' | 'attackMove' | 'patrol' | 'attack' | 'hold' | 'stop';
  x: number | null;
  z: number | null;
  targetId: number | null;
  unitIds: number[];
  queue: boolean;
}

export interface DepositHit {
  id: number;
  kind: 'ore' | 'metal';
}

export interface StructureHit {
  id: number;
  owner: number;
  kind: string;
}

export interface InputHost {
  canvas: HTMLCanvasElement;
  renderView: RenderView;
  getWorld: () => WorldState;
  getSelection: () => number[];
  setSelection: (ids: number[]) => void;
  sendCommand: (command: unknown) => boolean;
  getQueueMode?: () => boolean;
  /** Select mode: a one-finger drag draws a box and a tap adds or removes a unit. */
  isSelectMode?: () => boolean;
  /** Select mode turns itself off when a tap gives an order. */
  setSelectMode?: (value: boolean) => void;
  getAttackMoveArmed?: () => boolean;
  clearAttackMove?: () => void;
  setAttackMoveArmed?: (value: boolean) => void;
  getPatrolArmed?: () => boolean;
  clearPatrol?: () => void;
  assignGroup?: (group: number) => void;
  selectGroup?: (group: number) => void;
  centerGroup?: (group: number) => void;
  jumpToLatestAlert?: () => void;
  getDepositAt?: (x: number, z: number) => DepositHit | null;
  getStructureAt?: (x: number, z: number) => StructureHit | null;
  onMineOrder?: (depositId: number) => boolean;
  onAssignOrder?: (stationId: number) => boolean;
  onHaulOrder?: (depositId: number) => boolean;
  onAttackStructure?: (structureId: number) => boolean;
  /** Tap on one of the player's own structures: opens its panel (pad: Build). */
  onOwnStructureTap?: (structure: StructureHit) => boolean;
  /** A tap on open ground with nothing selected (closes an open drawer). */
  onEmptyTap?: () => void;
  isPlacementActive?: () => boolean;
  /** Moves the structure being placed; `lifted` while a finger or the mouse is carrying it. */
  previewPlacement?: (x: number, z: number, lifted?: boolean) => void;
  /** Where the structure being placed stands now (its centre), or null when not placing. */
  placementCentre?: () => { x: number; z: number } | null;
  /** True when a screen point is on (or close to) the structure being placed. */
  placementHit?: (clientX: number, clientY: number) => boolean;
  confirmPlacement?: () => boolean;
  cancelPlacement?: () => void;
}

interface PointerInfo {
  id: number;
  type: string;
  button: number;
  startX: number;
  startY: number;
  lastX: number;
  lastY: number;
  startTime: number;
  downUnit: number | null;
  downGround: { x: number; z: number } | null;
  alt: boolean;
  dragged: boolean;
}

function angleDiff(a: number, b: number): number {
  let diff = a - b;
  while (diff > Math.PI) {
    diff -= Math.PI * 2;
  }
  while (diff < -Math.PI) {
    diff += Math.PI * 2;
  }
  return diff;
}

export class InputController {
  private readonly host: InputHost;
  private readonly selectionBox: HTMLDivElement;
  private readonly pointers = new Map<number, PointerInfo>();
  private readonly keys = new Set<string>();
  private edgeScrollEnabled = true;
  private lastMouse: { x: number; y: number } | null = null;
  private boxStart: { x: number; y: number } | null = null;
  private boxSelecting = false;
  private panPointerId: number | null = null;
  private panGrab: { x: number; z: number } | null = null;
  private longPressTimer: number | null = null;
  private longPressReady = false;
  private pinch: { distance: number; angle: number; midX: number; midY: number } | null = null;
  /** Twist gathered in this multi-finger gesture before the map starts to turn. */
  private pinchTwist = 0;
  private pinchRotating = false;
  private multiTouch = false;
  private suppressSingleUntilAllUp = false;
  private readonly fx: OrderFx;
  private lastTap: { time: number; x: number; y: number; unitId: number } | null = null;
  private lastClick: { time: number; unitId: number } | null = null;
  private lastGroupKey: { group: number; time: number } | null = null;
  private lastGroundPick: { x: number; z: number } | null = null;
  private lastIssued: IssuedCommand | null = null;
  private placementPointerId: number | null = null;
  /** While carrying the structure: ghost centre minus the ground under the finger when it was picked up. */
  private placementGrab: { dx: number; dz: number } | null = null;
  private disposed = false;
  /** Recent camera moves from dragging, to carry the pan on after the finger lifts. */
  private panSamples: Array<{ t: number; dx: number; dz: number }> = [];
  /** World units per second the camera keeps gliding at after a flick; null when still. */
  private fling: { vx: number; vz: number } | null = null;

  constructor(host: InputHost) {
    this.host = host;
    this.selectionBox = document.createElement('div');
    this.selectionBox.className = 'selection-box';
    document.body.append(this.selectionBox);
    this.fx = new OrderFx(document.body);

    const canvas = host.canvas;
    canvas.addEventListener('pointerdown', this.onPointerDown);
    canvas.addEventListener('pointermove', this.onPointerMove);
    canvas.addEventListener('pointerup', this.onPointerUp);
    canvas.addEventListener('pointercancel', this.onPointerCancel);
    canvas.addEventListener('lostpointercapture', this.onPointerCancel);
    canvas.addEventListener('contextmenu', this.onContextMenu);
    canvas.addEventListener('wheel', this.onWheel, { passive: false });
    window.addEventListener('keydown', this.onKeyDown);
    window.addEventListener('keyup', this.onKeyUp);
    window.addEventListener('contextmenu', this.onWindowContextMenu);
    window.addEventListener('blur', this.onWindowBlur);
  }

  setEdgeScroll(enabled: boolean): void {
    this.edgeScrollEnabled = enabled;
  }

  getLastGroundPick(): { x: number; z: number } | null {
    return this.lastGroundPick ? { ...this.lastGroundPick } : null;
  }

  getLastIssuedCommand(): IssuedCommand | null {
    if (!this.lastIssued) {
      return null;
    }
    return { ...this.lastIssued, unitIds: [...this.lastIssued.unitIds] };
  }

  isLongPressReady(): boolean {
    return this.longPressReady;
  }

  update(elapsedMs: number): void {
    if (this.disposed) {
      return;
    }
    const seconds = Math.max(0, elapsedMs) / 1000;
    if (seconds <= 0) {
      return;
    }
    const camera = this.host.renderView.getCamera();
    if (this.fling) {
      this.glide(seconds);
    }
    const forward = { x: Math.sin(camera.yaw), z: Math.cos(camera.yaw) };
    const right = { x: Math.cos(camera.yaw), z: -Math.sin(camera.yaw) };
    let mx = 0;
    let mz = 0;

    if (this.keys.has('w') || this.keys.has('arrowup')) {
      mx += forward.x;
      mz += forward.z;
    }
    if (this.keys.has('arrowdown')) {
      mx -= forward.x;
      mz -= forward.z;
    }
    if (this.keys.has('arrowleft')) {
      mx -= right.x;
      mz -= right.z;
    }
    if (this.keys.has('d') || this.keys.has('arrowright')) {
      mx += right.x;
      mz += right.z;
    }

    if (this.edgeScrollEnabled && this.lastMouse) {
      const rect = this.host.canvas.getBoundingClientRect();
      const inCanvas =
        this.lastMouse.x >= rect.left &&
        this.lastMouse.x <= rect.right &&
        this.lastMouse.y >= rect.top &&
        this.lastMouse.y <= rect.bottom;
      if (inCanvas) {
        if (this.lastMouse.x - rect.left <= CAMERA_EDGE_BAND) {
          mx -= right.x;
          mz -= right.z;
        }
        if (rect.right - this.lastMouse.x <= CAMERA_EDGE_BAND) {
          mx += right.x;
          mz += right.z;
        }
        if (this.lastMouse.y - rect.top <= CAMERA_EDGE_BAND) {
          mx += forward.x;
          mz += forward.z;
        }
        if (rect.bottom - this.lastMouse.y <= CAMERA_EDGE_BAND) {
          mx -= forward.x;
          mz -= forward.z;
        }
      }
    }

    if (mx !== 0 || mz !== 0) {
      const speed = camera.distance * 0.9 * seconds;
      camera.pan(mx * speed, mz * speed);
    }

    if (this.keys.has('q')) {
      camera.rotate(KEY_ROTATE_SPEED * seconds);
    }
    if (this.keys.has('e')) {
      camera.rotate(-KEY_ROTATE_SPEED * seconds);
    }

    camera.clampTarget();
    this.host.renderView.applyCamera();
  }

  dispose(): void {
    if (this.disposed) {
      return;
    }
    this.disposed = true;
    this.clearLongPress();
    const canvas = this.host.canvas;
    canvas.removeEventListener('pointerdown', this.onPointerDown);
    canvas.removeEventListener('pointermove', this.onPointerMove);
    canvas.removeEventListener('pointerup', this.onPointerUp);
    canvas.removeEventListener('pointercancel', this.onPointerCancel);
    canvas.removeEventListener('lostpointercapture', this.onPointerCancel);
    canvas.removeEventListener('contextmenu', this.onContextMenu);
    canvas.removeEventListener('wheel', this.onWheel);
    window.removeEventListener('keydown', this.onKeyDown);
    window.removeEventListener('keyup', this.onKeyUp);
    window.removeEventListener('contextmenu', this.onWindowContextMenu);
    window.removeEventListener('blur', this.onWindowBlur);
    this.selectionBox.remove();
    this.fx.dispose();
  }

  /**
   * A touch the system took away (edge swipe, notification shade, palm rejection), or a pointer
   * whose up event never came: forget it, and never turn it into a tap, an order or a box.
   */
  private readonly onPointerCancel = (event: PointerEvent): void => {
    if (this.placementPointerId === event.pointerId) {
      this.placementPointerId = null;
      this.placementGrab = null;
      return;
    }
    if (!this.pointers.has(event.pointerId)) {
      return;
    }
    this.pointers.delete(event.pointerId);
    this.pinch = null;
    if (this.pointers.size === 0) {
      this.resetGesture();
    }
  };

  /** The window lost focus mid-gesture (alt-tab, a system dialog): drop every touch and key. */
  private readonly onWindowBlur = (): void => {
    this.pointers.clear();
    this.keys.clear();
    this.placementPointerId = null;
    this.placementGrab = null;
    this.resetGesture();
  };

  private resetGesture(): void {
    this.clearLongPress();
    this.longPressReady = false;
    this.boxSelecting = false;
    this.boxStart = null;
    this.selectionBox.style.display = 'none';
    this.panPointerId = null;
    this.panGrab = null;
    this.pinch = null;
    this.multiTouch = false;
    this.suppressSingleUntilAllUp = false;
  }

  private readonly onContextMenu = (event: Event): void => {
    event.preventDefault();
  };

  private readonly onWindowContextMenu = (event: Event): void => {
    event.preventDefault();
  };

  private readonly onWheel = (event: WheelEvent): void => {
    event.preventDefault();
    this.zoomAt(event.clientX, event.clientY, Math.exp(event.deltaY * 0.001));
    this.host.renderView.getCamera().clampTarget();
    this.host.renderView.applyCamera();
  };

  private readonly onPointerDown = (event: PointerEvent): void => {
    if (this.host.isPlacementActive?.() && this.startPlacementDrag(event)) {
      return;
    }
    event.preventDefault();
    // Touching the map stops a glide, the way a hand stops a sliding map.
    this.fling = null;
    this.panSamples = [];
    const canvas = this.host.canvas;
    try {
      canvas.setPointerCapture(event.pointerId);
    } catch {
      // Pointer capture is best-effort in synthetic environments.
    }
    const info: PointerInfo = {
      id: event.pointerId,
      type: event.pointerType,
      button: event.button,
      startX: event.clientX,
      startY: event.clientY,
      lastX: event.clientX,
      lastY: event.clientY,
      startTime: performance.now(),
      downUnit: null,
      downGround: null,
      alt: event.altKey,
      dragged: false,
    };
    this.pointers.set(event.pointerId, info);
    if (event.pointerType === 'mouse') {
      this.lastMouse = { x: event.clientX, y: event.clientY };
    }

    if (event.pointerType === 'touch') {
      // The finger pair changed: the next pinch frame starts from a fresh baseline, so the map
      // never jumps when a finger lifts and lands again.
      this.pinch = null;
      if (this.pointers.size === 1) {
        info.downUnit = this.host.renderView.pickUnit(event.clientX, event.clientY, true, true);
        info.downGround = this.host.renderView.pickGround(event.clientX, event.clientY);
        if (!this.host.isPlacementActive?.()) {
          // While placing, a held finger is just a slow pan or tap, never a box selection.
          this.startLongPress(event.clientX, event.clientY);
        }
      } else if (this.pointers.size >= 2) {
        if (!this.multiTouch) {
          this.pinchTwist = 0;
          this.pinchRotating = false;
        }
        this.multiTouch = true;
        this.suppressSingleUntilAllUp = true;
        this.clearLongPress();
        this.longPressReady = false;
        this.boxSelecting = false;
        this.boxStart = null;
        this.selectionBox.style.display = 'none';
        this.panPointerId = null;
        this.panGrab = null;
        this.updatePinch();
      }
      return;
    }

    info.downGround = this.host.renderView.pickGround(event.clientX, event.clientY);
    if (event.button === 2 || event.button === 1) {
      event.preventDefault();
    }
  };

  private readonly onPointerMove = (event: PointerEvent): void => {
    if (this.placementPointerId === event.pointerId) {
      event.preventDefault();
      this.carryPlacement(event.clientX, event.clientY, true);
      return;
    }
    if (
      event.pointerType === 'mouse' &&
      event.buttons === 0 &&
      this.pointers.size === 0 &&
      this.host.isPlacementActive?.()
    ) {
      // With a mouse the building follows the cursor; a click puts it down.
      this.placementGrab = null;
      this.carryPlacement(event.clientX, event.clientY, false);
    }
    const info = this.pointers.get(event.pointerId);
    if (event.pointerType === 'mouse') {
      this.lastMouse = { x: event.clientX, y: event.clientY };
    }
    if (!info) {
      return;
    }

    const dx = event.clientX - info.lastX;
    const dy = event.clientY - info.lastY;
    const total = Math.hypot(event.clientX - info.startX, event.clientY - info.startY);
    info.lastX = event.clientX;
    info.lastY = event.clientY;

    if (event.pointerType === 'touch') {
      if (this.pointers.size >= 2) {
        this.updatePinch();
        return;
      }
      if (this.suppressSingleUntilAllUp) {
        return;
      }
      if (this.panPointerId === event.pointerId) {
        info.dragged = true;
        this.panBy(event.clientX, event.clientY, dx, dy);
        return;
      }
      if (this.longPressReady || (this.host.isSelectMode?.() ?? false)) {
        if (total > TOUCH_DRAG_THRESHOLD) {
          this.clearLongPress();
          if (!this.boxSelecting) {
            this.boxSelecting = true;
            this.boxStart = { x: info.startX, y: info.startY };
          }
          this.updateBox(event.clientX, event.clientY);
        }
        return;
      }
      if (total > TOUCH_DRAG_THRESHOLD) {
        this.panPointerId = event.pointerId;
        this.panGrab = info.downGround;
        this.clearLongPress();
        this.longPressReady = false;
        info.dragged = true;
        this.panBy(event.clientX, event.clientY, dx, dy);
      }
      return;
    }

    if (
      (info.button === 1 || info.button === 2) &&
      total > BOX_DRAG_THRESHOLD
    ) {
      if (!info.dragged) {
        // The ground under the cursor stays under it, as with a finger.
        this.panGrab = info.downGround;
      }
      info.dragged = true;
      this.panBy(event.clientX, event.clientY, dx, dy);
      return;
    }

    if (info.button === 0 && info.alt && total > BOX_DRAG_THRESHOLD) {
      info.dragged = true;
      const camera = this.host.renderView.getCamera();
      camera.rotate(-dx * MOUSE_ROTATE_SPEED);
      camera.clampTarget();
      this.host.renderView.applyCamera();
      return;
    }

    if (info.button === 0 && total > BOX_DRAG_THRESHOLD) {
      if (!this.boxSelecting) {
        this.boxSelecting = true;
        this.boxStart = { x: info.startX, y: info.startY };
      }
      this.updateBox(event.clientX, event.clientY);
    }
  };

  private readonly onPointerUp = (event: PointerEvent): void => {
    if (this.placementPointerId === event.pointerId) {
      event.preventDefault();
      this.placementPointerId = null;
      this.carryPlacement(event.clientX, event.clientY, false);
      this.placementGrab = null;
      if (event.pointerType === 'mouse' && event.type === 'pointerup') {
        // A click (or a short drag) with the mouse puts the building down where it shows.
        this.host.confirmPlacement?.();
      }
      return;
    }
    const info = this.pointers.get(event.pointerId);
    this.pointers.delete(event.pointerId);
    if (!info) {
      return;
    }

    const total = Math.hypot(event.clientX - info.startX, event.clientY - info.startY);
    const duration = performance.now() - info.startTime;

    if (event.pointerType === 'touch') {
      // Any change in the finger count resets the pinch baseline (see onPointerDown).
      this.pinch = null;
      if (this.suppressSingleUntilAllUp && this.pointers.size > 0) {
        return;
      }
      if (this.pointers.size === 0 && this.multiTouch) {
        // A pinch that ends is only a camera move: it never changes the selection.
        this.multiTouch = false;
        this.suppressSingleUntilAllUp = false;
        this.clearLongPress();
        this.longPressReady = false;
        this.boxSelecting = false;
        this.boxStart = null;
        return;
      }
      if (this.boxSelecting) {
        this.finishBox(event.clientX, event.clientY);
      } else if (this.panPointerId === event.pointerId) {
        this.panPointerId = null;
        this.panGrab = null;
        this.startFling();
      } else if (!this.longPressReady && total < TAP_MAX_MOVE && duration < TAP_MAX_MS) {
        if (this.host.isPlacementActive?.()) {
          // Placing: a tap on the ground moves the building there.
          this.placementGrab = null;
          this.carryPlacement(info.startX, info.startY, false);
        } else if (this.host.isSelectMode?.()) {
          if (!this.toggleTapped(info.startX, info.startY)) {
            // Not on one of your units: that tap is an order, and it ends Select mode.
            this.host.setSelectMode?.(false);
            this.handleTap(info.startX, info.startY);
          }
        } else {
          this.handleTap(info.startX, info.startY);
        }
      }
      this.clearLongPress();
      this.longPressReady = false;
      this.boxSelecting = false;
      this.boxStart = null;
      return;
    }

    if (this.boxSelecting) {
      this.finishBox(event.clientX, event.clientY);
      this.boxSelecting = false;
      this.boxStart = null;
      return;
    }

    if ((info.button === 1 || info.button === 2) && info.dragged) {
      this.panGrab = null;
      this.startFling();
      return;
    }

    if (info.button === 2 && !info.dragged && total < BOX_DRAG_THRESHOLD) {
      if (this.host.isPlacementActive?.()) {
        this.host.cancelPlacement?.();
        return;
      }
      this.handleOrder(info.startX, info.startY, event.shiftKey);
      return;
    }

    if (info.button === 0 && !info.dragged && total < BOX_DRAG_THRESHOLD) {
      this.handleLeftClick(info.startX, info.startY, event.shiftKey);
    }
  };

  /** Keys belong to the battlefield only while it is the screen in front and no field has focus. */
  private keysForGame(event: KeyboardEvent): boolean {
    const target = event.target;
    if (
      target instanceof HTMLElement &&
      (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
    ) {
      return false;
    }
    const screen = this.host.canvas.closest<HTMLElement>('.screen');
    return !(screen && (screen.inert || screen.style.visibility === 'hidden'));
  }

  private readonly onKeyDown = (event: KeyboardEvent): void => {
    if (!this.keysForGame(event)) {
      return;
    }
    const key = event.key.toLowerCase();
    if (this.host.isPlacementActive?.() && (key === 'escape' || key === 'enter')) {
      event.preventDefault();
      if (key === 'escape') {
        this.host.cancelPlacement?.();
      } else {
        this.host.confirmPlacement?.();
      }
      return;
    }
    if (key >= '1' && key <= '9') {
      const group = Number(key);
      if (event.ctrlKey || event.metaKey) {
        event.preventDefault();
        this.host.assignGroup?.(group);
        return;
      }
      const now = performance.now();
      if (this.lastGroupKey && this.lastGroupKey.group === group && now - this.lastGroupKey.time < 350) {
        this.host.centerGroup?.(group);
        this.lastGroupKey = null;
      } else {
        this.host.selectGroup?.(group);
        this.lastGroupKey = { group, time: now };
      }
      return;
    }

    if (key === 's') {
      event.preventDefault();
      const selection = this.host.getSelection();
      if (selection.length > 0) {
        const world = this.host.getWorld();
        this.lastIssued = {
          kind: 'stop',
          x: null,
          z: null,
          targetId: null,
          unitIds: [...selection],
          queue: false,
        };
        this.host.sendCommand({
          kind: 'stop',
          unitIds: selection,
          tick: world.tick + 1,
          issuer: 1,
        });
      }
      return;
    }

    if (key === 'h') {
      event.preventDefault();
      const selection = this.host.getSelection();
      if (selection.length > 0) {
        const world = this.host.getWorld();
        this.lastIssued = {
          kind: 'hold',
          x: null,
          z: null,
          targetId: null,
          unitIds: [...selection],
          queue: false,
        };
        this.host.sendCommand({
          kind: 'hold',
          unitIds: selection,
          tick: world.tick + 1,
          issuer: 1,
        });
      }
      return;
    }

    if (key === ' ') {
      event.preventDefault();
      this.host.jumpToLatestAlert?.();
      return;
    }

    // A arms Attack (it does not pan: S is Stop, so the arrow keys pan).
    if (key === 'a') {
      event.preventDefault();
      this.host.setAttackMoveArmed?.(true);
      return;
    }

    if (['w', 'd', 'q', 'e', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(key)) {
      event.preventDefault();
      this.keys.add(key);
    }
  };

  private readonly onKeyUp = (event: KeyboardEvent): void => {
    this.keys.delete(event.key.toLowerCase());
  };

  /**
   * Zooms by `factor` while keeping the ground point under `(clientX, clientY)`
   * where it was. The correction is iterated because `applyCamera` re-anchors
   * the camera on the terrain height beneath the *new* target, so pan is not a
   * pure translation on uneven ground; a single pass leaves a residual.
   */
  private zoomAt(clientX: number, clientY: number, factor: number): void {
    if (!Number.isFinite(factor) || factor <= 0) {
      return;
    }
    const view = this.host.renderView;
    const camera = view.getCamera();
    const before = view.pickGround(clientX, clientY);
    camera.zoomBy(factor);
    view.applyCamera();
    if (!before) {
      return;
    }
    for (let i = 0; i < 4; i += 1) {
      const after = view.pickGround(clientX, clientY);
      if (!after) {
        break;
      }
      const dx = before.x - after.x;
      const dz = before.z - after.z;
      if (Math.hypot(dx, dz) < 0.05) {
        break;
      }
      camera.pan(dx, dz);
      view.applyCamera();
    }
  }

  private panBy(clientX: number, clientY: number, dx: number, dy: number): void {
    const view = this.host.renderView;
    const camera = view.getCamera();
    const beforeX = camera.targetX;
    const beforeZ = camera.targetZ;
    const current = view.pickGround(clientX, clientY);
    if (this.panGrab && current) {
      camera.pan(this.panGrab.x - current.x, this.panGrab.z - current.z);
    } else {
      this.screenPan(dx, dy);
    }
    camera.clampTarget();
    view.applyCamera();
    this.recordPan(camera.targetX - beforeX, camera.targetZ - beforeZ);
  }

  private recordPan(dx: number, dz: number): void {
    const now = performance.now();
    this.panSamples.push({ t: now, dx, dz });
    while (this.panSamples.length > 0 && now - (this.panSamples[0]?.t ?? now) > FLING_WINDOW_MS) {
      this.panSamples.shift();
    }
  }

  /** On release: keep gliding at the speed of the last moment of the drag, if it was a flick. */
  private startFling(): void {
    const now = performance.now();
    const samples = this.panSamples.filter((sample) => now - sample.t <= FLING_WINDOW_MS);
    this.panSamples = [];
    const last = samples[samples.length - 1];
    const first = samples[0];
    // A finger that stopped before lifting means "stay here".
    // A real flick moves over a few frames; a jump in one instant is not a flick.
    if (!last || !first || now - last.t > FLING_HOLD_MS || samples.length < 3 || last.t - first.t < FLING_MIN_SPAN_MS) {
      return;
    }
    const span = Math.max(FLING_MIN_SPAN_MS, now - first.t) / 1000;
    let dx = 0;
    let dz = 0;
    for (const sample of samples) {
      dx += sample.dx;
      dz += sample.dz;
    }
    const vx = dx / span;
    const vz = dz / span;
    const camera = this.host.renderView.getCamera();
    // Speeds scale with zoom: what counts as a flick is measured in screen terms.
    const scale = Math.max(1, camera.distance);
    const speed = Math.hypot(vx, vz);
    if (speed / scale < FLING_MIN_SPEED) {
      return;
    }
    const capped = Math.min(1, (FLING_MAX_SPEED * scale) / speed);
    this.fling = { vx: vx * capped, vz: vz * capped };
  }

  private glide(seconds: number): void {
    const fling = this.fling;
    if (!fling) {
      return;
    }
    const camera = this.host.renderView.getCamera();
    const beforeX = camera.targetX;
    const beforeZ = camera.targetZ;
    // A long hitch between frames must not throw the camera across the map in one jump.
    const step = Math.min(seconds, 0.1);
    camera.pan(fling.vx * step, fling.vz * step);
    camera.clampTarget();
    // Slows smoothly; stops at the map edge rather than pressing against it.
    const decay = Math.exp(-step / FLING_DECAY_SEC);
    fling.vx = camera.targetX === beforeX ? 0 : fling.vx * decay;
    fling.vz = camera.targetZ === beforeZ ? 0 : fling.vz * decay;
    if (Math.hypot(fling.vx, fling.vz) < Math.max(1, camera.distance) * FLING_STOP_SPEED) {
      this.fling = null;
    }
    this.host.renderView.applyCamera();
  }

  /** True while the camera is still gliding after a flick. */
  isGliding(): boolean {
    return this.fling !== null;
  }

  private screenPan(dx: number, dy: number): void {
    const view = this.host.renderView;
    const camera = view.getCamera();
    const rect = this.host.canvas.getBoundingClientRect();
    if (rect.height <= 0) {
      return;
    }
    const worldPerPixel =
      (2 * camera.distance * Math.tan((CAMERA_FOV_DEG * Math.PI) / 360)) / rect.height;
    const rightX = Math.cos(camera.yaw);
    const rightZ = -Math.sin(camera.yaw);
    const forwardX = Math.sin(camera.yaw);
    const forwardZ = Math.cos(camera.yaw);
    camera.pan(
      -(rightX * dx + forwardX * dy) * worldPerPixel,
      -(rightZ * dx + forwardZ * dy) * worldPerPixel,
    );
  }

  /**
   * Placing a building. Touch: a finger that lands on the building picks it up and carries it
   * (it keeps its place under the finger instead of jumping to it); a finger anywhere else pans,
   * pinches and taps as usual, and a tap moves the building there. Mouse: the left button picks
   * it up wherever the cursor is and puts it down on release. Returns true when it took the event.
   */
  private startPlacementDrag(event: PointerEvent): boolean {
    if (event.pointerType === 'mouse') {
      if (event.button !== 0 || event.altKey) {
        return false;
      }
      event.preventDefault();
      this.placementPointerId = event.pointerId;
      this.placementGrab = null;
      this.carryPlacement(event.clientX, event.clientY, true);
      return true;
    }
    if (this.pointers.size > 0 || this.placementPointerId !== null) {
      return false;
    }
    if (!(this.host.placementHit?.(event.clientX, event.clientY) ?? false)) {
      return false;
    }
    event.preventDefault();
    this.fling = null;
    const ground = this.host.renderView.pickGround(event.clientX, event.clientY);
    const centre = this.host.placementCentre?.() ?? null;
    this.placementGrab = ground && centre ? { dx: centre.x - ground.x, dz: centre.z - ground.z } : null;
    this.placementPointerId = event.pointerId;
    try {
      this.host.canvas.setPointerCapture(event.pointerId);
    } catch {
      // Pointer capture is best-effort in synthetic environments.
    }
    this.carryPlacement(event.clientX, event.clientY, true);
    return true;
  }

  private carryPlacement(clientX: number, clientY: number, lifted: boolean): void {
    const ground = this.host.renderView.pickGround(clientX, clientY);
    if (!ground) {
      return;
    }
    const grab = this.placementGrab;
    this.host.previewPlacement?.(ground.x + (grab?.dx ?? 0), ground.z + (grab?.dz ?? 0), lifted);
  }

  private startLongPress(x: number, y: number): void {
    this.clearLongPress();
    this.longPressReady = false;
    // A ring fills under the finger, so the player can feel the box arm instead of guessing.
    this.fx.pressStart(x, y, LONG_PRESS_MS);
    this.longPressTimer = window.setTimeout(() => {
      this.longPressTimer = null;
      if (this.panPointerId === null && this.pointers.size === 1) {
        this.longPressReady = true;
        this.fx.pressArmed();
        try {
          navigator.vibrate?.(12);
        } catch {
          // No vibration here.
        }
      } else {
        this.fx.pressEnd();
      }
    }, LONG_PRESS_MS);
  }

  private clearLongPress(): void {
    if (this.longPressTimer !== null) {
      window.clearTimeout(this.longPressTimer);
      this.longPressTimer = null;
    }
    // While a box is being drawn the ring has done its job too.
    this.fx.pressEnd();
  }

  private updatePinch(): void {
    const values = [...this.pointers.values()];
    const a = values[0];
    const b = values[1];
    if (!a || !b) {
      return;
    }
    const distance = Math.hypot(b.lastX - a.lastX, b.lastY - a.lastY);
    const angle = Math.atan2(b.lastY - a.lastY, b.lastX - a.lastX);
    const midX = (a.lastX + b.lastX) / 2;
    const midY = (a.lastY + b.lastY) / 2;
    if (!this.pinch) {
      this.pinch = { distance, angle, midX, midY };
      return;
    }

    if (distance > MIN_PINCH_DISTANCE && this.pinch.distance > MIN_PINCH_DISTANCE) {
      const camera = this.host.renderView.getCamera();
      this.zoomAt(midX, midY, this.pinch.distance / distance);
      // A plain zoom wobbles a few degrees: the map only turns once the twist is deliberate.
      const twist = angleDiff(angle, this.pinch.angle);
      if (this.pinchRotating) {
        camera.rotate(twist);
      } else {
        this.pinchTwist += twist;
        if (Math.abs(this.pinchTwist) > PINCH_ROTATE_DEADZONE) {
          this.pinchRotating = true;
          // The turn past the dead zone counts at once (a quick twist is not lost), without a jump.
          camera.rotate(this.pinchTwist - Math.sign(this.pinchTwist) * PINCH_ROTATE_DEADZONE);
        }
      }
      // Two fingers moving together drag the map too, as in any map app.
      const mdx = midX - this.pinch.midX;
      const mdy = midY - this.pinch.midY;
      if (Math.abs(mdx) + Math.abs(mdy) > 0.5) {
        this.screenPan(mdx, mdy);
      }
      camera.clampTarget();
      this.host.renderView.applyCamera();
    }
    this.pinch = { distance, angle, midX, midY };
  }

  private updateBox(x: number, y: number): void {
    if (!this.boxStart) {
      return;
    }
    const left = Math.min(this.boxStart.x, x);
    const top = Math.min(this.boxStart.y, y);
    const width = Math.abs(x - this.boxStart.x);
    const height = Math.abs(y - this.boxStart.y);
    this.selectionBox.style.display = 'block';
    this.selectionBox.style.left = `${left}px`;
    this.selectionBox.style.top = `${top}px`;
    this.selectionBox.style.width = `${width}px`;
    this.selectionBox.style.height = `${height}px`;
  }

  private finishBox(x: number, y: number): void {
    this.selectionBox.style.display = 'none';
    if (!this.boxStart) {
      return;
    }
    const left = Math.min(this.boxStart.x, x);
    const right = Math.max(this.boxStart.x, x);
    const top = Math.min(this.boxStart.y, y);
    const bottom = Math.max(this.boxStart.y, y);
    const world = this.host.getWorld();
    const selected: number[] = [];
    for (const unit of world.units) {
      if (unit.owner !== 1) {
        continue;
      }
      const screen = this.host.renderView.unitScreenCentre(unit.id);
      if (!screen) {
        continue;
      }
      if (screen.x >= left && screen.x <= right && screen.y >= top && screen.y <= bottom) {
        selected.push(unit.id);
      }
    }
    // A box that catches fighters leaves the miners and haulers out of it.
    const fighters = selected.filter((id) => !this.isWorker(id));
    const picked = fighters.length > 0 ? fighters : selected;
    if (this.host.isSelectMode?.()) {
      // Select mode adds the box to what is already picked.
      const current = this.host.getSelection();
      this.host.setSelection([...current, ...picked.filter((id) => !current.includes(id))]);
      return;
    }
    this.host.setSelection(picked);
  }

  private isWorker(unitId: number): boolean {
    const world = this.host.getWorld();
    const unit = world.units.find((item) => item.id === unitId);
    return Boolean(unit && world.unitTypes.get(unit.typeId)?.workerKind);
  }

  /** Select mode tap: adds an own unit to the selection, or takes it out again. False when no own unit was hit. */
  private toggleTapped(x: number, y: number): boolean {
    const own = this.host.renderView.pickUnit(x, y, true, true);
    const world = this.host.getWorld();
    const unit = own === null ? null : world.units.find((item) => item.id === own);
    if (!unit || unit.owner !== 1) {
      return false;
    }
    const current = this.host.getSelection();
    this.host.setSelection(
      current.includes(unit.id) ? current.filter((id) => id !== unit.id) : [...current, unit.id],
    );
    return true;
  }

  private selectSameTypeOnScreen(unitId: number): void {
    const world = this.host.getWorld();
    const original = world.units.find((unit) => unit.id === unitId);
    if (!original) {
      return;
    }
    const ids = world.units
      .filter(
        (unit) =>
          unit.owner === 1 &&
          unit.typeId === original.typeId &&
          this.host.renderView.unitIsOnScreen(unit.id),
      )
      .map((unit) => unit.id);
    this.host.setSelection(ids.length > 0 ? ids : [unitId]);
  }

  private selectionHasWorker(workerKind: 'oreMiner' | 'tug'): boolean {
    const world = this.host.getWorld();
    for (const id of this.host.getSelection()) {
      const unit = world.units.find((item) => item.id === id);
      if (!unit) {
        continue;
      }
      const type = world.unitTypes.get(unit.typeId);
      if (type?.workerKind === workerKind) {
        return true;
      }
    }
    return false;
  }

  private tryDepositOrStructure(ground: { x: number; z: number } | null): boolean {
    if (!ground) {
      return false;
    }
    const selection = this.host.getSelection();
    if (selection.length === 0) {
      return false;
    }
    const deposit = this.host.getDepositAt?.(ground.x, ground.z) ?? null;
    if (deposit && deposit.kind === 'ore') {
      // Miners dig there and haulers collect the crates; a mixed selection gets both orders.
      const mine = this.selectionHasWorker('oreMiner') && (this.host.onMineOrder?.(deposit.id) ?? false);
      const haul = this.selectionHasWorker('tug') && (this.host.onHaulOrder?.(deposit.id) ?? false);
      if (mine || haul) {
        this.pingGround(ground, 'mine');
        return true;
      }
    }
    const structure = this.host.getStructureAt?.(ground.x, ground.z) ?? null;
    if (!structure) {
      return false;
    }
    if (!isAllied(this.host.getWorld(), 1, structure.owner)) {
      const sent = this.host.onAttackStructure?.(structure.id) ?? false;
      if (sent) {
        this.pingGround(ground, 'attack');
      }
      return sent;
    }
    if (structure.kind === 'metalStation' && this.selectionHasWorker('tug')) {
      const sent = this.host.onAssignOrder?.(structure.id) ?? false;
      if (sent) {
        this.pingGround(ground, 'mine');
      }
      return sent;
    }
    return false;
  }

  private pingGround(ground: { x: number; z: number }, tone: 'attack' | 'mine'): void {
    const point = this.host.renderView.worldToScreen(ground.x, ground.z);
    this.fx.ring(point.x, point.y, tone);
  }

  /** Own structure under the point: hand it to the HUD (pad opens Build, others open Base). */
  private tryOwnStructure(ground: { x: number; z: number } | null): boolean {
    if (!ground || !this.host.onOwnStructureTap) {
      return false;
    }
    const structure = this.host.getStructureAt?.(ground.x, ground.z) ?? null;
    if (!structure || structure.owner !== 1) {
      return false;
    }
    return this.host.onOwnStructureTap(structure);
  }

  private handleLeftClick(x: number, y: number, shift: boolean): void {
    this.lastGroundPick = this.host.renderView.pickGround(x, y);
    const unitId = this.host.renderView.pickUnit(x, y, true, false);
    const world = this.host.getWorld();
    const unit = unitId === null ? null : world.units.find((item) => item.id === unitId);
    if (unit && unit.owner === 1) {
      const current = this.host.getSelection();
      const now = performance.now();
      if (
        !shift &&
        this.lastClick &&
        this.lastClick.unitId === unit.id &&
        now - this.lastClick.time < DOUBLE_TAP_MS
      ) {
        this.selectSameTypeOnScreen(unit.id);
        this.lastClick = null;
        return;
      }
      if (shift) {
        if (current.includes(unit.id)) {
          this.host.setSelection(current.filter((id) => id !== unit.id));
        } else {
          this.host.setSelection([...current, unit.id]);
        }
      } else {
        this.host.setSelection([unit.id]);
      }
      this.lastClick = { time: now, unitId: unit.id };
      return;
    }
    if (!unit) {
      const selection = this.host.getSelection();
      const ground = this.lastGroundPick;
      if (this.host.getPatrolArmed?.() && ground && selection.length > 0) {
        this.issuePatrol(selection, ground.x, ground.z);
        this.host.clearPatrol?.();
        return;
      }
      if (this.host.getAttackMoveArmed?.() && ground && selection.length > 0) {
        this.issueMove(selection, ground.x, ground.z, false, 'attackMove');
        this.host.clearAttackMove?.();
        return;
      }
      if (this.tryDepositOrStructure(ground)) {
        return;
      }
      if (this.tryOwnStructure(ground)) {
        return;
      }
      this.host.setSelection([]);
      this.host.onEmptyTap?.();
    }
  }

  private handleTap(x: number, y: number): void {
    const ground = this.host.renderView.pickGround(x, y);
    this.lastGroundPick = ground;
    const world = this.host.getWorld();
    const selection = this.host.getSelection();

    // With units selected, an enemy under the finger wins over your own units near it: in a
    // close fight the tap is an attack, not a new selection.
    if (selection.length > 0) {
      const enemy = this.host.renderView.pickUnit(x, y, false, true);
      const enemyUnit = enemy === null ? null : world.units.find((unit) => unit.id === enemy);
      if (enemyUnit && !isAllied(world, 1, enemyUnit.owner)) {
        this.issueAttack(selection, enemyUnit.id);
        this.host.clearAttackMove?.();
        return;
      }
    }

    const own = this.host.renderView.pickUnit(x, y, true, true);
    const ownUnit = own === null ? null : world.units.find((unit) => unit.id === own);
    if (ownUnit && ownUnit.owner === 1) {
      const now = performance.now();
      if (
        this.lastTap &&
        this.lastTap.unitId === ownUnit.id &&
        now - this.lastTap.time < DOUBLE_TAP_MS &&
        Math.hypot(x - this.lastTap.x, y - this.lastTap.y) < DOUBLE_TAP_DISTANCE
      ) {
        this.selectSameTypeOnScreen(ownUnit.id);
        this.lastTap = null;
        return;
      }
      this.host.setSelection([ownUnit.id]);
      this.lastTap = { time: now, x, y, unitId: ownUnit.id };
      return;
    }

    if (selection.length > 0 && this.tryDepositOrStructure(ground)) {
      return;
    }

    // With units selected, a tap on your own building is a move (pulling the army home); with
    // nothing selected it opens the building's panel.
    if (selection.length === 0 && this.tryOwnStructure(ground)) {
      return;
    }

    const queue = this.host.getQueueMode?.() ?? false;
    if (ground && selection.length > 0) {
      if (this.host.getPatrolArmed?.()) {
        this.issuePatrol(selection, ground.x, ground.z);
        this.host.clearPatrol?.();
      } else if (this.host.getAttackMoveArmed?.()) {
        this.issueMove(selection, ground.x, ground.z, queue, 'attackMove');
        this.host.clearAttackMove?.();
      } else {
        this.issueMove(selection, ground.x, ground.z, queue, 'move');
      }
    } else if (!ground) {
      this.host.setSelection([]);
    } else {
      this.host.onEmptyTap?.();
    }
  }

  private handleOrder(x: number, y: number, queue: boolean): void {
    const ground = this.host.renderView.pickGround(x, y);
    this.lastGroundPick = ground;

    const selection = this.host.getSelection();
    if (selection.length === 0) {
      return;
    }
    const enemyId = this.host.renderView.pickUnit(x, y, false, false);
    const world = this.host.getWorld();
    const enemy = enemyId === null ? null : world.units.find((unit) => unit.id === enemyId);
    if (enemy && !isAllied(world, 1, enemy.owner)) {
      this.issueAttack(selection, enemy.id);
      return;
    }
    if (this.tryDepositOrStructure(ground)) {
      return;
    }
    if (ground) {
      this.issueMove(
        selection,
        ground.x,
        ground.z,
        queue || (this.host.getQueueMode?.() ?? false),
        'move',
      );
    }
  }

  private issueMove(
    ids: number[],
    x: number,
    z: number,
    queue: boolean,
    kind: 'move' | 'attackMove',
  ): void {
    this.lastIssued = { kind, x, z, targetId: null, unitIds: [...ids], queue };
    const world = this.host.getWorld();
    this.host.sendCommand({
      kind,
      unitIds: ids,
      x,
      z,
      queue,
      tick: world.tick + 1,
      issuer: 1,
    });
  }

  /** Patrol between where the units are and (x, z), fighting anything met on the way. */
  private issuePatrol(ids: number[], x: number, z: number): void {
    this.lastIssued = { kind: 'patrol', x, z, targetId: null, unitIds: [...ids], queue: false };
    const world = this.host.getWorld();
    if (this.host.sendCommand({ kind: 'patrol', unitIds: ids, x, z, tick: world.tick + 1, issuer: 1 })) {
      // A dashed line from the group to the far end of the beat.
      let sx = 0;
      let sy = 0;
      let count = 0;
      for (const id of ids) {
        const point = this.host.renderView.unitScreenCentre(id);
        if (point) {
          sx += point.x;
          sy += point.y;
          count += 1;
        }
      }
      const end = this.host.renderView.worldToScreen(x, z);
      if (count > 0) {
        this.fx.line(sx / count, sy / count, end.x, end.y);
      }
    }
  }

  private issueAttack(ids: number[], targetId: number): void {
    this.lastIssued = {
      kind: 'attack',
      x: null,
      z: null,
      targetId,
      unitIds: [...ids],
      queue: false,
    };
    const world = this.host.getWorld();
    const sent = this.host.sendCommand({
      kind: 'attack',
      unitIds: ids,
      targetId,
      tick: world.tick + 1,
      issuer: 1,
    });
    if (sent) {
      // A red ring snaps onto the target.
      const point = this.host.renderView.unitScreenCentre(targetId);
      if (point) {
        this.fx.ring(point.x, point.y, 'attack');
      }
    }
  }
}
