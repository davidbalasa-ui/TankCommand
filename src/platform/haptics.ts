import { Capacitor } from '@capacitor/core';
import { Haptics, ImpactStyle, NotificationType } from '@capacitor/haptics';

/** The part of the official Haptics plugin the game uses (injectable for tests). */
export interface HapticsBackend {
  impact(options: { style: ImpactStyle }): Promise<void>;
  notification(options: { type: NotificationType }): Promise<void>;
}

export interface HapticsDeps {
  backend?: HapticsBackend;
  /** True in the Android app; on the web every call is a silent no-op. */
  isNative?: () => boolean;
}

/** Two structure thumps closer together than this feel like one. */
const THUMP_GAP_MS = 350;

/**
 * Vibration that means something, off when the Haptics setting is off: a tick for selection and
 * orders, a heavy thump when a structure falls, a success pattern on a win or a purchase. Routine
 * alerts do not vibrate (under attack every few seconds is noise, not news). Only the native app vibrates: the plugin's web fallback would call
 * navigator.vibrate, which the web build does not want. A device without a vibrator, or a plugin
 * call that fails, is ignored.
 */
export class HapticsService {
  private enabled: boolean;
  private readonly backend: HapticsBackend;
  private readonly isNative: () => boolean;
  private readonly now: () => number;
  private lastThumpAt = -Infinity;

  constructor(enabled = true, deps: HapticsDeps & { now?: () => number } = {}) {
    this.enabled = enabled;
    this.backend = deps.backend ?? Haptics;
    this.isNative = deps.isNative ?? (() => Capacitor.isNativePlatform());
    this.now = deps.now ?? (() => Date.now());
  }

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
  }

  async selection(): Promise<void> {
    await this.impact(ImpactStyle.Light);
  }

  async order(): Promise<void> {
    await this.impact(ImpactStyle.Medium);
  }

  /** Routine alerts stay silent; the events that matter have their own feel below. */
  alert(): Promise<void> {
    return Promise.resolve();
  }

  /** A structure fell: a heavy thump for one of yours, a firm one for an enemy's. */
  async structureFell(own: boolean): Promise<void> {
    const at = this.now();
    if (at - this.lastThumpAt < THUMP_GAP_MS) {
      return;
    }
    this.lastThumpAt = at;
    await this.impact(own ? ImpactStyle.Heavy : ImpactStyle.Medium);
  }

  /** A win or a purchase. */
  async success(): Promise<void> {
    if (!this.active()) {
      return;
    }
    try {
      await this.backend.notification({ type: NotificationType.Success });
    } catch {
      // Haptics are optional: no vibrator, or the plugin is missing.
    }
  }

  private async impact(style: ImpactStyle): Promise<void> {
    if (!this.active()) {
      return;
    }
    try {
      await this.backend.impact({ style });
    } catch {
      // Haptics are optional: no vibrator, or the plugin is missing.
    }
  }

  private active(): boolean {
    return this.enabled && this.isNative();
  }
}
