import { describe, expect, it } from 'vitest';
import { AudioEngine, type SoundEvent } from '../../src/audio/audio';

interface FakeParam {
  value: number;
  setValueAtTime(value: number, time: number): void;
  exponentialRampToValueAtTime(value: number, time: number): void;
  setTargetAtTime(value: number, time: number, constant: number): void;
}

function fakeParam(): FakeParam {
  return {
    value: 0,
    setValueAtTime: () => undefined,
    exponentialRampToValueAtTime: () => undefined,
    setTargetAtTime: () => undefined,
  };
}

interface FakeContext {
  currentTime: number;
  state: string;
  starts: number[];
  suspended: number;
}

function fakeAudioContext(): AudioContext {
  return fakeContext() as unknown as AudioContext;
}

function fakeContext(): FakeContext {
  const starts: number[] = [];
  const context = {
    starts,
    suspended: 0,
    state: 'running',
    suspend() {
      context.suspended += 1;
      context.state = 'suspended';
      return Promise.resolve();
    },
    currentTime: 0,
    sampleRate: 8000,
    destination: {},
    resume: () => Promise.resolve(),
    createGain: () => ({
      gain: fakeParam(),
      connect: () => undefined,
      disconnect: () => undefined,
    }),
    createOscillator: () => ({
      type: 'sine',
      frequency: fakeParam(),
      connect: () => undefined,
      start: () => {
        starts.push(1);
      },
      stop: () => undefined,
    }),
    createBuffer: (_channels: number, length: number) => ({
      getChannelData: () => new Float32Array(length),
    }),
    createBufferSource: () => ({
      buffer: null,
      connect: () => undefined,
      start: () => {
        starts.push(1);
      },
      stop: () => undefined,
    }),
  };
  return context;
}

describe('audio', () => {
  it('[AUD-02] no audio context is created before the first user gesture', () => {
    let created = 0;
    const engine = new AudioEngine({
      contextFactory: () => {
        created += 1;
        return null;
      },
      random: () => 0,
    });
    expect(engine.isUnlocked()).toBe(false);
    engine.play({ type: 'selection' });
    expect(created).toBe(0);
    engine.unlock();
    expect(created).toBe(1);
    expect(engine.isUnlocked()).toBe(false);
  });

  it('[AUD-01] every sound event schedules audio, order acks do not repeat, volumes apply live', () => {
    const engine = new AudioEngine({
      contextFactory: () => fakeAudioContext(),
      random: () => 0,
      autoSchedule: false,
    });
    engine.unlock();
    expect(engine.isUnlocked()).toBe(true);
    const events: SoundEvent[] = [
      { type: 'selection' },
      { type: 'orderAck' },
      { type: 'weapon', weapon: 'cannon' },
      { type: 'impact', size: 1 },
      { type: 'explosion', size: 1.5 },
      { type: 'collapse' },
      { type: 'touchdown', size: 1 },
      { type: 'oreTick', amount: 40 },
      { type: 'dropBeam' },
      { type: 'mining' },
      { type: 'delivery' },
      { type: 'pack' },
      { type: 'deploy' },
      { type: 'aircraftLaunch' },
      { type: 'aircraftLand' },
      { type: 'alert', kind: 'underAttack' },
    ];
    for (const event of events) {
      engine.play(event);
    }
    expect(engine.status().played).toEqual(events.map((event) => event.type));

    const first = engine.nextOrderAckVariant();
    const second = engine.nextOrderAckVariant();
    expect(second).not.toBe(first);

    engine.setMasterVolume(0.2);
    engine.setMusicVolume(0.3);
    engine.setEffectsVolume(0.4);
    const status = engine.status();
    expect(status.masterVolume).toBe(0.2);
    expect(status.musicVolume).toBe(0.3);
    expect(status.effectsVolume).toBe(0.4);
  });

  it('[AUD-03] a burst of the same sound is rate limited, and a big battle is held to a voice cap', () => {
    const fake = fakeContext();
    const engine = new AudioEngine({ contextFactory: () => fake as unknown as AudioContext, random: () => 0.5, autoSchedule: false });
    engine.unlock();
    // Twenty cannons on the same frame: only the first gets through.
    let played = 0;
    for (let i = 0; i < 20; i += 1) {
      if (engine.play({ type: 'weapon', weapon: 'cannon' })) {
        played += 1;
      }
    }
    expect(played).toBe(1);
    // Spread over time, each type is still capped per 0.3 s window.
    played = 0;
    for (let i = 0; i < 20; i += 1) {
      fake.currentTime += 0.05;
      if (engine.play({ type: 'weapon', weapon: 'cannon' })) {
        played += 1;
      }
    }
    expect(played).toBeLessThan(20);
    expect(played).toBeGreaterThan(5);
    // Every type at once, again and again: the voice cap stops the pile-up, interface sounds still play.
    let total = 0;
    for (let round = 0; round < 40; round += 1) {
      fake.currentTime += 0.1;
      for (const type of ['impact', 'explosion', 'weapon', 'mining', 'oreTick'] as const) {
        const event: SoundEvent =
          type === 'weapon'
            ? { type, weapon: 'cannon' }
            : type === 'oreTick'
              ? { type, amount: 10 }
              : type === 'mining'
                ? { type }
                : { type, size: 1 };
        if (engine.play(event)) {
          total += 1;
        }
      }
    }
    expect(total).toBeLessThan(200);
    expect(engine.play({ type: 'selection' })).toBe(true);
  });

  it('[AUD-04] far-away sounds are skipped and the rest are placed by gain and pan', () => {
    const engine = new AudioEngine({ contextFactory: () => fakeAudioContext(), random: () => 0.5, autoSchedule: false });
    engine.unlock();
    expect(engine.play({ type: 'impact', size: 1 }, { gain: 0.001, pan: 0 })).toBe(false);
    expect(engine.play({ type: 'impact', size: 1 }, { gain: 0.6, pan: -0.8 })).toBe(true);
  });

  it('[AUD-05] asking for the same music every frame does not rebuild it; the pattern is scheduled ahead', () => {
    const fake = fakeContext();
    const engine = new AudioEngine({ contextFactory: () => fake as unknown as AudioContext, random: () => 0.5, autoSchedule: false });
    engine.unlock();
    engine.setMusic('human', false);
    const before = fake.starts.length;
    for (let i = 0; i < 100; i += 1) {
      engine.setMusic('human', false);
    }
    expect(fake.starts.length).toBe(before);
    engine.tickMusic();
    const calm = fake.starts.length - before;
    expect(calm).toBeGreaterThan(0);
    // Scheduling again at the same clock time adds nothing (it is already scheduled ahead).
    engine.tickMusic();
    expect(fake.starts.length - before).toBe(calm);
    // One bar of calm music against one bar with the combat layer.
    const bar = (): number => {
      const start = fake.starts.length;
      for (let i = 0; i < 30; i += 1) {
        fake.currentTime += 0.08;
        engine.tickMusic();
      }
      return fake.starts.length - start;
    };
    const calmBar = bar();
    engine.setMusic('human', true);
    expect(engine.status().combat).toBe(true);
    const combatBar = bar();
    expect(combatBar).toBeGreaterThan(calmBar * 1.5);
    engine.setMusic('alien', true);
    expect(bar()).toBeGreaterThan(0);
  });

  it('[AUD-06] backgrounding suspends the context and silences everything until the app is back', () => {
    const fake = fakeContext();
    const engine = new AudioEngine({ contextFactory: () => fake as unknown as AudioContext, random: () => 0.5, autoSchedule: false });
    engine.unlock();
    engine.setMusic('human', false);
    engine.setSuspended(true);
    expect(fake.suspended).toBe(1);
    const before = fake.starts.length;
    expect(engine.play({ type: 'explosion', size: 1 })).toBe(false);
    engine.tickMusic();
    expect(fake.starts.length).toBe(before);
    engine.setSuspended(false);
    fake.state = 'running';
    expect(engine.play({ type: 'explosion', size: 1 })).toBe(true);
  });
});
