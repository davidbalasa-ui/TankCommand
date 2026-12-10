// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { ImpactStyle, type NotificationType } from '@capacitor/haptics';
import { AudioEngine } from '../../src/audio/audio';
import { GameServices, type GameServicesHost } from '../../src/game/services';
import { HapticsService, type HapticsBackend } from '../../src/platform/haptics';
import { MemoryKvStore } from '../../src/platform/kv';
import { SettingsStore } from '../../src/platform/settings';
import { createWorld } from '../../src/sim/world';

class FakeHaptics implements HapticsBackend {
  readonly calls: string[] = [];
  impact(options: { style: ImpactStyle }): Promise<void> {
    this.calls.push(`impact:${options.style}`);
    return Promise.resolve();
  }
  notification(options: { type: NotificationType }): Promise<void> {
    this.calls.push(`notification:${options.type}`);
    return Promise.resolve();
  }
}

function param(): unknown {
  return { value: 0, setValueAtTime: () => undefined, exponentialRampToValueAtTime: () => undefined, setTargetAtTime: () => undefined };
}

function fakeContext(): AudioContext {
  const node = (): unknown => ({ gain: param(), connect: () => undefined, disconnect: () => undefined });
  return {
    currentTime: 0,
    sampleRate: 8000,
    state: 'running',
    destination: {},
    resume: () => Promise.resolve(),
    suspend: () => Promise.resolve(),
    createGain: node,
    createOscillator: () => ({ type: 'sine', frequency: param(), connect: () => undefined, start: () => undefined, stop: () => undefined }),
    createBuffer: (_c: number, length: number) => ({ getChannelData: () => new Float32Array(length) }),
    createBufferSource: () => ({ buffer: null, connect: () => undefined, start: () => undefined, stop: () => undefined }),
  } as unknown as AudioContext;
}

const open: GameServices[] = [];

afterEach(() => {
  for (const services of open.splice(0)) {
    services.dispose();
  }
});

function setup(): { game: GameServices; audio: AudioEngine; fake: FakeHaptics } {
  const world = createWorld(1);
  const host: GameServicesHost = {
    getWorld: () => world,
    loadWorld: () => undefined,
    currentScreen: () => 'inGame',
    inMatch: () => true,
    setCameraTarget: () => undefined,
    setSimSpeed: () => undefined,
    getSimSpeed: () => 1,
    freezeReport: () => null,
    applySettings: () => undefined,
  };
  const fake = new FakeHaptics();
  const audio = new AudioEngine({ contextFactory: fakeContext, random: () => 0.5, autoSchedule: false });
  const game = new GameServices(host, {
    kv: new MemoryKvStore(),
    settings: new SettingsStore(null),
    haptics: new HapticsService(true, { backend: fake, isNative: () => true }),
    audio,
    mount: document.body,
  });
  open.push(game);
  game.unlockAudio();
  return { game, audio, fake };
}

describe('battlefield feedback', () => {
  it('[AUD-07] combat music only after a shot on screen, held after it', () => {
    const { game, audio } = setup();
    const world = createWorld(1);
    game.observe(world);
    expect(audio.status().combat).toBe(false);
    const feedback = game.renderFeedback(() => undefined);
    feedback.combatSeen();
    game.observe(world);
    expect(audio.status().combat).toBe(true);
    // Projectiles off screen do not start it (the old rule was "any projectile anywhere").
    const { game: other, audio: otherAudio } = setup();
    other.observe({ ...world, projectiles: [{ id: 1, owner: 2, x: 0, y: 1, z: 0, vx: 1, vy: 0, vz: 0, damage: 1, ttl: 1, splashRadius: 0 }] });
    expect(otherAudio.status().combat).toBe(false);
  });

  it('[AUD-08] a big kill buzzes and holds the sim for a heartbeat, at most once a second', async () => {
    const { game, fake } = setup();
    const holds: number[] = [];
    const feedback = game.renderFeedback((ms) => holds.push(ms));
    feedback.bigKill(1);
    feedback.bigKill(2);
    feedback.bigKill(2);
    await Promise.resolve();
    expect(holds).toHaveLength(1);
    expect(holds[0]).toBeGreaterThanOrEqual(40);
    expect(holds[0]).toBeLessThanOrEqual(60);
    expect(fake.calls).toEqual([`impact:${ImpactStyle.Medium}`]);
  });

  it('[AUD-09] sounds from the battlefield reach the audio engine with their place', () => {
    const { game, audio } = setup();
    const feedback = game.renderFeedback(() => undefined);
    feedback.sound({ type: 'explosion', size: 1 }, { gain: 0.8, pan: 0.3 });
    feedback.sound({ type: 'impact', size: 1 }, { gain: 0, pan: 0 });
    expect(audio.status().played).toEqual(['explosion']);
  });
});
