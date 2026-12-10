import {
  CAMERA_DEFAULT_DISTANCE,
  CAMERA_FOV_DEG,
  CAMERA_MAP_FIT_MARGIN,
  CAMERA_MAX_DISTANCE,
  CAMERA_MAX_PITCH_DEG,
  CAMERA_MIN_DISTANCE,
  CAMERA_MIN_PITCH_DEG,
  CAMERA_MIN_TERRAIN_CLEARANCE,
  CAMERA_PITCH_CURVE,
} from '../sim/tuning';

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function degToRad(value: number): number {
  return (value * Math.PI) / 180;
}

export interface CameraInfo {
  targetX: number;
  targetZ: number;
  distance: number;
  yaw: number;
  pitch: number;
}

export interface CameraPosition {
  x: number;
  y: number;
  z: number;
}

/** Trauma drains from 1 to 0 in about this long (s). */
const TRAUMA_DECAY_SEC = 0.45;
/** Full-trauma shake, as a share of the camera's distance from its target. */
const SHAKE_SCALE = 0.018;

export class RtsCamera {
  public targetX: number;
  public targetZ: number;
  public distance: number;
  public yaw: number;
  private readonly mapSize: number;
  private aspect = 16 / 9;
  private fovDeg = CAMERA_FOV_DEG;
  private viewportSet = false;
  private sensitivity = 1;
  /** A fixed pitch (radians) for scripted shots such as the title backdrop; null follows zoom. */
  public pitchOverride: number | null = null;
  /** Screen shake, 0..1: added by nearby blasts, drained over time. The shake grows with its square. */
  private traumaLevel = 0;
  private shakeTime = 0;
  /** 0 turns the shake off (reduced motion); 1 is full. */
  private shakeStrength = 1;

  constructor(mapSize: number) {
    this.mapSize = mapSize;
    this.targetX = 0;
    this.targetZ = 0;
    this.distance = CAMERA_DEFAULT_DISTANCE;
    this.yaw = Math.PI / 4;
  }

  /**
   * The viewport supplies the aspect and field of view that decide how far the
   * camera has to stand back for the whole map to fit. Keeping this out of the
   * constructor preserves the unit-level fallback (`CAMERA_MAX_DISTANCE`) for
   * callers that do not have a rendered viewport.
   */
  setViewport(aspect: number, fovDeg: number): void {
    if (Number.isFinite(aspect) && aspect > 0) {
      this.aspect = aspect;
    }
    if (Number.isFinite(fovDeg) && fovDeg > 1 && fovDeg < 179) {
      this.fovDeg = fovDeg;
    }
    this.viewportSet = true;
    this.setDistance(this.distance);
    this.clampTarget();
  }

  /** Maximum distance at which the whole map can be kept on screen. */
  get maxDistance(): number {
    if (!this.viewportSet) {
      return CAMERA_MAX_DISTANCE;
    }
    const vFov = degToRad(this.fovDeg);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * this.aspect);
    const limiting = Math.min(vFov, hFov);
    const radius = (this.mapSize * Math.SQRT2 * 0.5) * CAMERA_MAP_FIT_MARGIN;
    const fit = radius / Math.sin(Math.max(0.01, limiting / 2));
    return Math.max(CAMERA_MAX_DISTANCE, fit);
  }

  /**
   * Pitch rises from `CAMERA_MIN_PITCH_DEG` when fully zoomed in to
   * `CAMERA_MAX_PITCH_DEG` when fully zoomed out. The interpolation is eased
   * (`CAMERA_PITCH_CURVE`) rather than linear so the default zoom sits at a
   * readable ~50 degrees instead of a flat, top-down-looking 45.
   */
  get pitch(): number {
    if (this.pitchOverride !== null) {
      return this.pitchOverride;
    }
    const max = this.maxDistance;
    const distance = clamp(this.distance, CAMERA_MIN_DISTANCE, max);
    const t = (distance - CAMERA_MIN_DISTANCE) / Math.max(0.001, max - CAMERA_MIN_DISTANCE);
    const eased = Math.pow(clamp(t, 0, 1), CAMERA_PITCH_CURVE);
    return degToRad(
      CAMERA_MIN_PITCH_DEG + eased * (CAMERA_MAX_PITCH_DEG - CAMERA_MIN_PITCH_DEG),
    );
  }

  setDistance(distance: number): void {
    this.distance = clamp(distance, CAMERA_MIN_DISTANCE, this.maxDistance);
  }

  /**
   * Player's camera sensitivity setting: scales rotation and zoom gestures.
   * Panning is left alone so the ground stays under the dragging finger.
   */
  setSensitivity(value: number): void {
    this.sensitivity = Number.isFinite(value) && value > 0 ? value : 1;
  }

  zoomBy(factor: number): void {
    if (!Number.isFinite(factor) || factor <= 0) {
      return;
    }
    this.setDistance(this.distance * Math.pow(factor, this.sensitivity));
  }

  rotate(delta: number): void {
    if (!Number.isFinite(delta)) {
      return;
    }
    this.yaw += delta * this.sensitivity;
    while (this.yaw > Math.PI) {
      this.yaw -= Math.PI * 2;
    }
    while (this.yaw < -Math.PI) {
      this.yaw += Math.PI * 2;
    }
  }

  setTarget(x: number, z: number): void {
    this.targetX = x;
    this.targetZ = z;
    this.clampTarget();
  }

  pan(dx: number, dz: number): void {
    this.targetX += dx;
    this.targetZ += dz;
    this.clampTarget();
  }

  clampTarget(): void {
    const half = this.mapSize / 2;
    // The map edge is the hard stop. The rendered skirt and far plane continue
    // beyond it visually, so this both keeps every corner reachable and never
    // lets the camera wander several screens into nowhere.
    this.targetX = clamp(this.targetX, -half, half);
    this.targetZ = clamp(this.targetZ, -half, half);
  }

  /** Adds screen shake (0..1, capped at 1 in total). */
  addTrauma(amount: number): void {
    if (!Number.isFinite(amount) || amount <= 0 || this.shakeStrength <= 0) {
      return;
    }
    this.traumaLevel = Math.min(1, this.traumaLevel + amount);
  }

  get trauma(): number {
    return this.traumaLevel;
  }

  setShakeStrength(strength: number): void {
    this.shakeStrength = Number.isFinite(strength) ? clamp(strength, 0, 1) : 1;
    if (this.shakeStrength <= 0) {
      this.traumaLevel = 0;
    }
  }

  /** Drains the trauma by `dt` seconds of real time. */
  updateShake(dt: number): void {
    if (!Number.isFinite(dt) || dt <= 0) {
      return;
    }
    this.shakeTime += dt;
    this.traumaLevel = Math.max(0, this.traumaLevel - dt / TRAUMA_DECAY_SEC);
  }

  /**
   * The shake right now, in metres, written into `out`: smooth wobble (sums of sines, so it never
   * pops) scaled by trauma squared and by how far out the camera is.
   */
  shakeOffset(out: CameraPosition): CameraPosition {
    const shake = this.traumaLevel * this.traumaLevel * this.shakeStrength;
    if (shake <= 0) {
      out.x = 0;
      out.y = 0;
      out.z = 0;
      return out;
    }
    const amplitude = shake * this.distance * SHAKE_SCALE;
    const t = this.shakeTime;
    out.x = amplitude * (Math.sin(t * 41.3) * 0.6 + Math.sin(t * 23.7 + 1.3) * 0.4);
    out.y = amplitude * 0.7 * (Math.sin(t * 37.1 + 2.1) * 0.6 + Math.sin(t * 19.3 + 0.4) * 0.4);
    out.z = amplitude * (Math.sin(t * 45.9 + 4.2) * 0.6 + Math.sin(t * 27.1 + 3.3) * 0.4);
    return out;
  }

  info(): CameraInfo {
    return {
      targetX: this.targetX,
      targetZ: this.targetZ,
      distance: this.distance,
      yaw: this.yaw,
      pitch: this.pitch,
    };
  }

  position(terrainHeightAt?: (x: number, z: number) => number): CameraPosition {
    const pitch = this.pitch;
    const horizontal = this.distance * Math.cos(pitch);
    const x = this.targetX - Math.sin(this.yaw) * horizontal;
    const z = this.targetZ - Math.cos(this.yaw) * horizontal;
    const targetGround = terrainHeightAt ? terrainHeightAt(this.targetX, this.targetZ) : 0;
    let y = targetGround + this.distance * Math.sin(pitch);
    if (terrainHeightAt) {
      const ground = terrainHeightAt(x, z);
      if (y < ground + CAMERA_MIN_TERRAIN_CLEARANCE) {
        y = ground + CAMERA_MIN_TERRAIN_CLEARANCE;
      }
    }
    return { x, y, z };
  }
}
