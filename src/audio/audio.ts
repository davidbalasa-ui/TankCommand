// Every sound in the game is synthesised here with Web Audio (no audio files).
//
// Effects: each event is a small layered patch (a bright click, a pitch-dropping body, a filtered
// noise tail) with a little random detune, placed by a gain and a stereo pan from where it happened.
// Per-type rate limits and a global voice cap keep a 190-unit battle from turning into mush, and a
// compressor on the master bus keeps layered hits from clipping.
//
// Music: a pattern scheduled a little ahead on the audio clock. A calm layer (bass pulse and a slow
// arpeggio) plays all the time; a combat layer (kick, snare, hats, driving bass) fades in while a
// fight is on screen. Each faction has its own theme.

export type SoundEvent =
  | { type: 'selection' }
  | { type: 'orderAck' }
  | { type: 'weapon'; weapon: string; alien?: boolean }
  | { type: 'impact'; size: number }
  | { type: 'explosion'; size: number }
  | { type: 'collapse' }
  | { type: 'dropBeam' }
  | { type: 'touchdown'; size?: number }
  | { type: 'mining' }
  | { type: 'delivery' }
  | { type: 'oreTick'; amount: number }
  | { type: 'pack' }
  | { type: 'deploy' }
  | { type: 'aircraftLaunch' }
  | { type: 'aircraftLand' }
  | { type: 'alert'; kind: string };

export type SoundType = SoundEvent['type'];

/** Where a sound happened: its loudness (0..1, from distance and zoom) and pan (-1 left .. 1 right). */
export interface SoundPlace {
  gain: number;
  pan: number;
}

export interface AudioStatusView {
  unlocked: boolean;
  contextAvailable: boolean;
  masterVolume: number;
  musicVolume: number;
  effectsVolume: number;
  played: string[];
  /** The audio context is running (not suspended by the browser or the app being in the background). */
  running?: boolean;
  /** The music is in its combat layer. */
  combat?: boolean;
}

export interface AudioEngineOptions {
  contextFactory?: () => AudioContext | null;
  random?: () => number;
  /** Starts the music scheduler's timer (default true; tests drive `tickMusic()` by hand). */
  autoSchedule?: boolean;
}

function clampVolume(value: number): number {
  if (!Number.isFinite(value)) {
    return 0;
  }
  return Math.min(1, Math.max(0, value));
}

function defaultContextFactory(): AudioContext | null {
  if (typeof window === 'undefined') {
    return null;
  }
  return new window.AudioContext();
}

const ORDER_ACK_NOTES = [660, 780, 880, 990] as const;

/** Rate limits per event type: minimum gap between two (s), and most starts in any 0.3 s window. */
const LIMITS: Record<SoundType, { gap: number; max: number }> = {
  selection: { gap: 0.03, max: 6 },
  orderAck: { gap: 0.03, max: 6 },
  weapon: { gap: 0.045, max: 6 },
  impact: { gap: 0.05, max: 5 },
  explosion: { gap: 0.08, max: 4 },
  collapse: { gap: 0.5, max: 1 },
  dropBeam: { gap: 0.25, max: 2 },
  touchdown: { gap: 0.15, max: 2 },
  mining: { gap: 0.25, max: 2 },
  delivery: { gap: 0.2, max: 2 },
  oreTick: { gap: 0.07, max: 4 },
  pack: { gap: 0.2, max: 2 },
  deploy: { gap: 0.15, max: 2 },
  aircraftLaunch: { gap: 0.25, max: 2 },
  aircraftLand: { gap: 0.25, max: 2 },
  alert: { gap: 0.3, max: 2 },
};
const LIMIT_WINDOW = 0.3;
/** Events sounding at once, all types together. Interface sounds always get through. */
const MAX_VOICES = 28;
/** Quieter than this (far off screen) is not worth a voice. */
const MIN_GAIN = 0.03;

// ---- music ------------------------------------------------------------------------------------
/** One step is a sixteenth note at 100 bpm; 16 steps make a bar. */
const STEP_SEC = 60 / 100 / 4;
const STEPS_PER_BAR = 16;
const SCHEDULE_AHEAD_SEC = 0.35;
const SCHEDULE_TIMER_MS = 110;
/** Time constant of the calm/combat crossfade (about 1.5 s to settle). */
const MUSIC_FADE_TC = 0.5;
/** The combat layer keeps being scheduled this long after combat ends, while it fades out. */
const COMBAT_TAIL_SEC = 3;

export type MusicFaction = 'human' | 'alien';

interface Theme {
  /** Root note of the key (Hz). */
  root: number;
  /** One chord per bar (semitones from the root), cycled. */
  chords: ReadonlyArray<readonly number[]>;
  lead: OscillatorType;
  /** Steps of the bar the arpeggio plays on. */
  arp: readonly number[];
  /** Steps of the bar the combat kick lands on. */
  kick: readonly number[];
}

const THEMES: Record<MusicFaction, Theme> = {
  // Terrans (and the Xylos in the Fun edition): A minor, i - VI - III - VII, a marching pulse.
  human: {
    root: 110,
    chords: [
      [0, 3, 7, 12],
      [-4, 0, 3, 8],
      [3, 7, 10, 15],
      [-2, 2, 5, 10],
    ],
    lead: 'triangle',
    arp: [0, 3, 6, 8, 11, 14],
    kick: [0, 6, 8, 11],
  },
  // Arcadians: G lydian, floating major sevenths, a lighter, rolling beat.
  alien: {
    root: 98,
    chords: [
      [0, 4, 7, 11],
      [2, 6, 9, 14],
      [0, 4, 7, 11],
      [-3, 0, 4, 7],
    ],
    lead: 'sine',
    arp: [0, 2, 5, 8, 10, 13],
    kick: [0, 7, 10],
  },
};

function note(root: number, semitones: number): number {
  return root * Math.pow(2, semitones / 12);
}

interface MusicBus {
  calm: GainNode;
  combat: GainNode;
}

export class AudioEngine {
  private readonly contextFactory: () => AudioContext | null;
  private readonly random: () => number;
  private readonly autoSchedule: boolean;
  private context: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private musicGain: GainNode | null = null;
  private effectsGain: GainNode | null = null;
  private noiseBuffer: AudioBuffer | null = null;
  private unlocked = false;
  /** The app is in the background: nothing plays and the context stays suspended. */
  private suspended = false;
  private masterVolume = 0.8;
  private musicVolume = 0.45;
  private effectsVolume = 0.75;
  private lastOrderAck = -1;
  private musicRequest: { faction: MusicFaction; combat: boolean } | null = null;
  private music: MusicBus | null = null;
  private musicTimer: ReturnType<typeof setInterval> | null = null;
  private nextStepAt = 0;
  private step = 0;
  /** Audio-clock time the combat layer stops being scheduled (it has faded out by then). */
  private combatUntil = 0;
  private played: string[] = [];
  /** Start times of recent events per type, for the rate limits. */
  private readonly recent = new Map<SoundType, number[]>();
  /** When each sounding voice ends (audio clock). */
  private readonly voiceEnds: number[] = [];

  constructor(options: AudioEngineOptions = {}) {
    this.contextFactory = options.contextFactory ?? defaultContextFactory;
    this.random = options.random ?? Math.random;
    this.autoSchedule = options.autoSchedule ?? true;
  }

  isUnlocked(): boolean {
    return this.unlocked;
  }

  /** True once the context is actually producing sound. */
  isRunning(): boolean {
    return this.context?.state === 'running';
  }

  status(): AudioStatusView {
    return {
      unlocked: this.unlocked,
      contextAvailable: this.context !== null,
      masterVolume: this.masterVolume,
      musicVolume: this.musicVolume,
      effectsVolume: this.effectsVolume,
      played: [...this.played],
      running: this.isRunning(),
      combat: this.musicRequest?.combat ?? false,
    };
  }

  /**
   * Call from a user gesture. The first call creates the context; later calls retry resuming it
   * (a browser may refuse the first time, and an OS audio interruption can suspend it again).
   */
  unlock(): void {
    if (this.context) {
      this.tryResume();
      return;
    }
    let context: AudioContext | null = null;
    try {
      context = this.contextFactory();
    } catch {
      context = null;
    }
    if (!context) {
      return;
    }

    this.context = context;
    this.masterGain = context.createGain();
    this.musicGain = context.createGain();
    this.effectsGain = context.createGain();
    // A soft limiter on everything, so a pile of explosions does not clip.
    if (typeof context.createDynamicsCompressor === 'function') {
      const limiter = context.createDynamicsCompressor();
      limiter.threshold.value = -10;
      limiter.knee.value = 6;
      limiter.ratio.value = 8;
      limiter.attack.value = 0.003;
      limiter.release.value = 0.2;
      this.masterGain.connect(limiter);
      limiter.connect(context.destination);
    } else {
      this.masterGain.connect(context.destination);
    }
    this.musicGain.connect(this.masterGain);
    this.effectsGain.connect(this.masterGain);
    this.applyGains();
    this.unlocked = true;
    this.buildMusicBus();
    this.tryResume();
    this.startMusicTimer();
  }

  /** The app went to the background (true) or came back (false). */
  setSuspended(suspended: boolean): void {
    if (this.suspended === suspended) {
      return;
    }
    this.suspended = suspended;
    const context = this.context;
    if (suspended) {
      this.stopMusicTimer();
      if (context && typeof context.suspend === 'function') {
        void context.suspend().catch(() => undefined);
      }
      return;
    }
    this.tryResume();
    this.startMusicTimer();
  }

  isSuspended(): boolean {
    return this.suspended;
  }

  /** Stops the music timer (the view or test is done with this engine). */
  dispose(): void {
    this.stopMusicTimer();
  }

  setMasterVolume(volume: number): void {
    this.masterVolume = clampVolume(volume);
    this.applyGains();
  }

  setMusicVolume(volume: number): void {
    this.musicVolume = clampVolume(volume);
    this.applyGains();
  }

  setEffectsVolume(volume: number): void {
    this.effectsVolume = clampVolume(volume);
    this.applyGains();
  }

  nextOrderAckVariant(): number {
    const raw = Math.floor(this.random() * ORDER_ACK_NOTES.length);
    const index = Math.max(0, Math.min(ORDER_ACK_NOTES.length - 1, raw));
    const chosen = index === this.lastOrderAck ? (index + 1) % ORDER_ACK_NOTES.length : index;
    this.lastOrderAck = chosen;
    return chosen;
  }

  /**
   * Plays an event, unless its type is over its rate limit or too many voices are sounding.
   * Returns true when it was played.
   */
  play(event: SoundEvent, place?: SoundPlace): boolean {
    const context = this.context;
    const effects = this.effectsGain;
    if (!this.unlocked || !context || !effects || this.suspended) {
      return false;
    }
    if ((event.type === 'selection' || event.type === 'orderAck') && context.state !== 'running') {
      // A tap: the moment a browser allows audio back after an interruption (a call, another app).
      this.tryResume();
    }
    const gain = place ? clampVolume(place.gain) : 1;
    if (gain < MIN_GAIN) {
      return false;
    }
    const now = context.currentTime;
    if (!this.admit(event.type, now)) {
      return false;
    }
    this.played.push(event.type);
    while (this.played.length > 80) {
      this.played.shift();
    }
    const out = this.eventBus(context, effects, gain, place?.pan ?? 0);
    const length = this.voice(event, out, now);
    this.voiceEnds.push(now + length);
    return true;
  }

  /**
   * Music request: which faction's theme and whether a fight is on. Cheap to call every frame: only
   * a change of faction or of combat does anything.
   */
  setMusic(faction: MusicFaction, combat: boolean): void {
    const previous = this.musicRequest;
    if (previous && previous.faction === faction && previous.combat === combat) {
      return;
    }
    this.musicRequest = { faction, combat };
    if (!previous || previous.faction !== faction) {
      // A new theme starts at the top of a bar.
      this.step = 0;
    }
    this.applyMusicMix();
  }

  /** Schedules the music up to a little ahead of the audio clock. Called by the timer. */
  tickMusic(): void {
    const context = this.context;
    const request = this.musicRequest;
    if (!context || !request || !this.music || this.suspended || context.state === 'suspended' || context.state === 'closed') {
      return;
    }
    const now = context.currentTime;
    if (this.nextStepAt < now) {
      // First call, or the timer was held up: pick up again just ahead of now.
      this.nextStepAt = now + 0.05;
    }
    const theme = THEMES[request.faction];
    let guard = 0;
    while (this.nextStepAt < now + SCHEDULE_AHEAD_SEC && guard < 16) {
      this.scheduleStep(theme, this.step, this.nextStepAt, request.combat || this.nextStepAt < this.combatUntil);
      this.step = (this.step + 1) % (STEPS_PER_BAR * 8);
      this.nextStepAt += STEP_SEC;
      guard += 1;
    }
  }

  // ---- internals -------------------------------------------------------------------------------

  private tryResume(): void {
    const context = this.context;
    if (!context || this.suspended || context.state === 'running' || context.state === 'closed') {
      return;
    }
    try {
      void context.resume().catch(() => undefined);
    } catch {
      // Not allowed yet: the next gesture tries again.
    }
  }

  /** Rate limit per type and the global voice cap. */
  private admit(type: SoundType, now: number): boolean {
    const limit = LIMITS[type];
    let starts = this.recent.get(type);
    if (!starts) {
      starts = [];
      this.recent.set(type, starts);
    }
    let keep = 0;
    for (const at of starts) {
      if (now - at < LIMIT_WINDOW) {
        starts[keep] = at;
        keep += 1;
      }
    }
    starts.length = keep;
    const last = starts[starts.length - 1];
    if (last !== undefined && now - last < limit.gap) {
      return false;
    }
    if (starts.length >= limit.max) {
      return false;
    }
    let voices = 0;
    for (let i = 0; i < this.voiceEnds.length; i += 1) {
      const end = this.voiceEnds[i] ?? 0;
      if (end > now) {
        this.voiceEnds[voices] = end;
        voices += 1;
      }
    }
    this.voiceEnds.length = voices;
    const ui = type === 'selection' || type === 'orderAck' || type === 'alert';
    if (!ui && voices >= MAX_VOICES) {
      return false;
    }
    starts.push(now);
    return true;
  }

  /** A gain (and pan, when there is one) for one event's voices. */
  private eventBus(context: AudioContext, effects: GainNode, gain: number, pan: number): AudioNode {
    const bus = context.createGain();
    bus.gain.value = gain;
    const p = Math.max(-1, Math.min(1, Number.isFinite(pan) ? pan : 0));
    if (Math.abs(p) > 0.05 && typeof context.createStereoPanner === 'function') {
      const panner = context.createStereoPanner();
      panner.pan.value = p * 0.8;
      bus.connect(panner);
      panner.connect(effects);
    } else {
      bus.connect(effects);
    }
    return bus;
  }

  /** A random factor within plus or minus `amount` (8% by default), so repeats never sound identical. */
  private vary(amount = 0.08): number {
    return 1 + (this.random() * 2 - 1) * amount;
  }

  /** Builds one event's sound into `out`. Returns how long it lasts (s). */
  private voice(event: SoundEvent, out: AudioNode, t: number): number {
    const v = this.vary();
    switch (event.type) {
      case 'selection':
        this.osc(out, t, 'sine', 520 * v, 520 * v, 0.06, 0.18);
        this.osc(out, t + 0.04, 'sine', 780 * v, 780 * v, 0.07, 0.12);
        return 0.12;
      case 'orderAck': {
        const variant = this.nextOrderAckVariant();
        const pitch = ORDER_ACK_NOTES[variant] ?? ORDER_ACK_NOTES[0];
        this.osc(out, t, 'square', pitch, pitch, 0.075, 0.14);
        this.osc(out, t + 0.055, 'triangle', pitch * 1.25, pitch * 1.25, 0.09, 0.08);
        return 0.15;
      }
      case 'weapon':
        return this.weapon(out, t, event.weapon.toLowerCase(), event.alien === true, v);
      case 'impact': {
        const size = Math.min(2, Math.max(0.3, event.size));
        this.noise(out, t, 0.04, 0.35, 'bandpass', 3200 * v, 1800, 1.2);
        this.osc(out, t, 'triangle', 260 * v / Math.sqrt(size), 70, 0.12 + 0.05 * size, 0.22 * Math.min(1.4, size));
        this.noise(out, t + 0.01, 0.18 + 0.1 * size, 0.12 * size, 'lowpass', 1600, 300, 0.7);
        return 0.35;
      }
      case 'explosion': {
        const size = Math.min(2.5, Math.max(0.3, event.size));
        // Click, a body that drops from mid to low (still audible on a phone speaker), a sub thump
        // and a long rumbling tail of filtered noise.
        this.noise(out, t, 0.05, 0.5, 'bandpass', 2600 * v, 1400, 1);
        this.osc(out, t, 'triangle', 320 * v, 55, 0.28 + 0.1 * size, 0.35);
        this.osc(out, t, 'sine', 90 * v, 38, 0.35 + 0.12 * size, 0.4);
        this.noise(out, t + 0.02, 0.6 + 0.35 * size, 0.3 + 0.08 * size, 'lowpass', 2200 * v, 160, 0.8);
        return 1 + 0.4 * size;
      }
      case 'collapse':
        // A building coming down: a long falling rumble with crunches through it.
        this.noise(out, t, 1.8, 0.45, 'lowpass', 1400 * v, 120, 0.9);
        this.osc(out, t, 'triangle', 140 * v, 40, 1.4, 0.3);
        for (let i = 0; i < 4; i += 1) {
          const at = t + 0.15 + i * (0.18 + this.random() * 0.12);
          this.noise(out, at, 0.08, 0.3, 'bandpass', 900 + this.random() * 1400, 500, 1.5);
        }
        return 1.9;
      case 'dropBeam':
        this.osc(out, t, 'sine', 840 * v, 1260 * v, 0.45, 0.12);
        this.osc(out, t + 0.08, 'triangle', 420 * v, 630 * v, 0.45, 0.08);
        this.noise(out, t, 0.5, 0.08, 'highpass', 3000, 6000, 0.7);
        return 0.6;
      case 'touchdown': {
        const size = Math.min(2, Math.max(0.5, event.size ?? 1));
        // The build-arrival thump: a heavy low hit, a clank and a puff of dust.
        this.osc(out, t, 'sine', 120 * v, 42, 0.32 * size, 0.5);
        this.osc(out, t, 'triangle', 240 * v, 80, 0.16, 0.25);
        this.noise(out, t, 0.05, 0.35, 'bandpass', 1800 * v, 900, 1.2);
        this.noise(out, t + 0.03, 0.5, 0.16, 'lowpass', 900, 200, 0.7);
        return 0.6;
      }
      case 'mining':
        this.noise(out, t, 0.06, 0.18, 'bandpass', 1400 * v, 900, 2);
        this.osc(out, t, 'square', 220 * v, 160 * v, 0.06, 0.06);
        this.osc(out, t + 0.08, 'square', 180 * v, 140 * v, 0.05, 0.05);
        return 0.2;
      case 'delivery':
        // Cargo lifting off: a rising two-note chime.
        this.osc(out, t, 'triangle', 660 * v, 680 * v, 0.12, 0.12);
        this.osc(out, t + 0.09, 'triangle', 990 * v, 1020 * v, 0.18, 0.1);
        this.noise(out, t, 0.4, 0.06, 'bandpass', 900, 3200, 1);
        return 0.4;
      case 'oreTick': {
        // A bright coin tick; bigger deliveries ring a little higher.
        const lift = Math.min(1.4, 1 + Math.max(0, event.amount) / 200);
        this.osc(out, t, 'triangle', 1320 * lift * this.vary(0.03), 1320 * lift, 0.09, 0.16);
        this.osc(out, t + 0.05, 'sine', 1980 * lift * this.vary(0.03), 1980 * lift, 0.16, 0.12);
        return 0.25;
      }
      case 'pack':
        this.noise(out, t, 0.08, 0.14, 'bandpass', 1200 * v, 600, 1.4);
        this.osc(out, t, 'sawtooth', 200 * v, 110 * v, 0.16, 0.08);
        return 0.25;
      case 'deploy':
        // Hydraulics and a latch: a rising whine and two clanks.
        this.osc(out, t, 'sawtooth', 160 * v, 320 * v, 0.22, 0.07);
        this.noise(out, t + 0.12, 0.05, 0.25, 'bandpass', 2400 * v, 1500, 1.5);
        this.osc(out, t + 0.22, 'square', 360 * v, 300 * v, 0.08, 0.08);
        this.noise(out, t + 0.3, 0.05, 0.2, 'bandpass', 1900 * v, 1200, 1.5);
        return 0.45;
      case 'aircraftLaunch':
        this.noise(out, t, 0.7, 0.14, 'bandpass', 500 * v, 2400 * v, 1.2);
        this.osc(out, t, 'sawtooth', 160 * v, 330 * v, 0.6, 0.05);
        return 0.75;
      case 'aircraftLand':
        this.noise(out, t, 0.6, 0.12, 'bandpass', 2000 * v, 500 * v, 1.2);
        this.osc(out, t + 0.4, 'sine', 140 * v, 70, 0.2, 0.2);
        return 0.7;
      case 'alert': {
        const frequency = event.kind === 'underAttack' ? 980 : 720;
        this.osc(out, t, 'square', frequency, frequency, 0.12, 0.14);
        this.osc(out, t + 0.15, 'square', frequency * 0.75, frequency * 0.75, 0.12, 0.11);
        return 0.3;
      }
    }
    return 0.1;
  }

  private weapon(out: AudioNode, t: number, kind: string, alien: boolean, v: number): number {
    if (kind.includes('laser')) {
      this.osc(out, t, 'square', 1500 * v, 420 * v, 0.09, 0.07);
      this.osc(out, t, 'sine', 2200 * v, 900 * v, 0.07, 0.06);
      return 0.12;
    }
    if (kind.includes('lightning')) {
      this.noise(out, t, 0.14, 0.2, 'highpass', 2500 * v, 5000, 0.8);
      this.osc(out, t, 'sawtooth', 95 * v, 80 * v, 0.14, 0.08);
      return 0.18;
    }
    if (kind.includes('beam')) {
      this.osc(out, t, 'sawtooth', 70 * v, 60 * v, 0.35, 0.1);
      this.osc(out, t, 'square', 140 * v, 120 * v, 0.35, 0.05);
      this.noise(out, t, 0.35, 0.12, 'bandpass', 1200 * v, 800, 1);
      return 0.4;
    }
    if (kind.includes('shard')) {
      this.osc(out, t, 'sine', 1760 * v, 880 * v, 0.25, 0.08);
      this.osc(out, t, 'triangle', 2640 * v, 1320 * v, 0.2, 0.06);
      return 0.3;
    }
    if (kind.includes('missile')) {
      // A whoosh that rises as the motor lights.
      this.noise(out, t, 0.4, 0.2, 'bandpass', 700 * v, 2600 * v, 1.4);
      this.osc(out, t, 'sawtooth', 120 * v, 200 * v, 0.2, 0.04);
      return 0.45;
    }
    if (kind.includes('bomb')) {
      this.osc(out, t, 'sine', 1200 * v, 500 * v, 0.6, 0.05);
      return 0.6;
    }
    if (alien) {
      // Arcadian plasma: a zap that drops in pitch, with a crackle.
      this.osc(out, t, 'sawtooth', 900 * v, 260 * v, 0.12, 0.08);
      this.osc(out, t, 'sine', 420 * v, 140 * v, 0.14, 0.12);
      this.noise(out, t, 0.06, 0.12, 'highpass', 3000, 5000, 0.7);
      return 0.16;
    }
    const heavy = kind.includes('heavy') || kind.includes('shell') || kind.includes('artillery');
    const quick = kind.includes('auto');
    const body = heavy ? 150 : quick ? 330 : 230;
    const length = heavy ? 0.3 : quick ? 0.08 : 0.16;
    // Crack, a body that thumps down and a short tail.
    this.noise(out, t, quick ? 0.03 : 0.045, heavy ? 0.4 : 0.3, 'bandpass', (quick ? 4200 : 3000) * v, 1500, 1);
    this.osc(out, t, 'triangle', body * v, body * 0.3, length, heavy ? 0.32 : 0.22);
    this.noise(out, t + 0.01, length * 1.6, heavy ? 0.16 : 0.08, 'lowpass', 1400 * v, 250, 0.7);
    return length * 1.7 + 0.02;
  }

  private applyGains(): void {
    const context = this.context;
    if (!context) {
      return;
    }
    const now = context.currentTime;
    this.masterGain?.gain.setTargetAtTime(this.masterVolume, now, 0.02);
    this.musicGain?.gain.setTargetAtTime(this.musicVolume, now, 0.02);
    this.effectsGain?.gain.setTargetAtTime(this.effectsVolume, now, 0.02);
  }

  /** An oscillator swept from `f0` to `f1` with a short attack and an exponential decay. */
  private osc(
    out: AudioNode,
    start: number,
    type: OscillatorType,
    f0: number,
    f1: number,
    duration: number,
    volume: number,
    attack = 0.005,
  ): void {
    const context = this.context;
    if (!context) {
      return;
    }
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.type = type;
    oscillator.frequency.setValueAtTime(Math.max(20, f0), start);
    if (f1 !== f0) {
      oscillator.frequency.exponentialRampToValueAtTime(Math.max(20, f1), start + duration);
    }
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(Math.max(0.0001, volume), start + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    oscillator.connect(gain);
    gain.connect(out);
    oscillator.start(start);
    oscillator.stop(start + duration + 0.02);
  }

  /** One second of white noise, made once and played from a random point. */
  private noiseSource(context: AudioContext): AudioBuffer {
    if (!this.noiseBuffer) {
      const length = Math.max(1, Math.floor(context.sampleRate));
      const buffer = context.createBuffer(1, length, context.sampleRate);
      const data = buffer.getChannelData(0);
      for (let index = 0; index < data.length; index += 1) {
        data[index] = this.random() * 2 - 1;
      }
      this.noiseBuffer = buffer;
    }
    return this.noiseBuffer;
  }

  /** A burst of filtered noise; the filter sweeps from `f0` to `f1`. */
  private noise(
    out: AudioNode,
    start: number,
    duration: number,
    volume: number,
    filter: BiquadFilterType,
    f0: number,
    f1: number,
    q: number,
  ): void {
    const context = this.context;
    if (!context) {
      return;
    }
    const source = context.createBufferSource();
    source.buffer = this.noiseSource(context);
    source.loop = true;
    const gain = context.createGain();
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(Math.max(0.0001, volume), start + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    if (typeof context.createBiquadFilter === 'function') {
      const shaper = context.createBiquadFilter();
      shaper.type = filter;
      shaper.Q.value = q;
      shaper.frequency.setValueAtTime(Math.max(30, f0), start);
      if (f1 !== f0) {
        shaper.frequency.exponentialRampToValueAtTime(Math.max(30, f1), start + duration);
      }
      source.connect(shaper);
      shaper.connect(gain);
    } else {
      source.connect(gain);
    }
    gain.connect(out);
    const offset = this.random() * 0.8;
    source.start(start, offset);
    source.stop(start + duration + 0.02);
  }

  // ---- music ------------------------------------------------------------------------------------

  private buildMusicBus(): void {
    const context = this.context;
    const musicGain = this.musicGain;
    if (!context || !musicGain || this.music) {
      return;
    }
    const calm = context.createGain();
    const combat = context.createGain();
    calm.gain.value = 0.0001;
    combat.gain.value = 0.0001;
    calm.connect(musicGain);
    combat.connect(musicGain);
    this.music = { calm, combat };
    this.applyMusicMix();
  }

  private applyMusicMix(): void {
    const context = this.context;
    const music = this.music;
    const request = this.musicRequest;
    if (!context || !music || !request) {
      return;
    }
    const now = context.currentTime;
    // The calm layer stays under the fight (quieter) so the harmony carries on.
    music.calm.gain.setTargetAtTime(request.combat ? 0.45 : 1, now, MUSIC_FADE_TC);
    music.combat.gain.setTargetAtTime(request.combat ? 1 : 0.0001, now, MUSIC_FADE_TC);
    if (request.combat) {
      this.combatUntil = Number.POSITIVE_INFINITY;
    } else if (this.combatUntil > now) {
      this.combatUntil = now + COMBAT_TAIL_SEC;
    }
  }

  private startMusicTimer(): void {
    if (!this.autoSchedule || this.musicTimer !== null || this.suspended || !this.context) {
      return;
    }
    if (typeof setInterval !== 'function') {
      return;
    }
    this.musicTimer = setInterval(() => {
      this.tickMusic();
    }, SCHEDULE_TIMER_MS);
  }

  private stopMusicTimer(): void {
    if (this.musicTimer !== null) {
      clearInterval(this.musicTimer);
      this.musicTimer = null;
    }
  }

  /** Everything that plays on one step of the pattern. */
  private scheduleStep(theme: Theme, step: number, t: number, combat: boolean): void {
    const music = this.music;
    if (!music) {
      return;
    }
    const s = step % STEPS_PER_BAR;
    const bar = Math.floor(step / STEPS_PER_BAR);
    const chord = theme.chords[bar % theme.chords.length] ?? theme.chords[0] ?? [0];
    const root = theme.root;
    const calm = music.calm;
    // Calm: a held bass note at the top of the bar, a softer one halfway, an eighth-note pulse
    // an octave up (so a phone speaker carries it) and the arpeggio walking the chord.
    if (s === 0) {
      this.osc(calm, t, 'triangle', note(root, chord[0] ?? 0), note(root, chord[0] ?? 0), STEP_SEC * 10, 0.13, 0.04);
      this.osc(calm, t, 'sine', note(root * 2, chord[0] ?? 0), note(root * 2, chord[0] ?? 0), STEP_SEC * 8, 0.05, 0.05);
    } else if (s === 8) {
      this.osc(calm, t, 'triangle', note(root, chord[1] ?? 0), note(root, chord[1] ?? 0), STEP_SEC * 7, 0.08, 0.04);
    }
    if (s % 2 === 0) {
      const accent = s % 4 === 0 ? 1 : 0.6;
      this.osc(calm, t, 'triangle', note(root * 2, chord[0] ?? 0), note(root * 2, chord[0] ?? 0), STEP_SEC * 0.9, 0.04 * accent);
    }
    const arpIndex = theme.arp.indexOf(s);
    if (arpIndex >= 0) {
      const tone = chord[(arpIndex + bar) % chord.length] ?? 0;
      const f = note(root * 4, tone);
      this.osc(calm, t, theme.lead, f, f, STEP_SEC * 3, 0.035, 0.02);
      if (theme.lead === 'sine') {
        // Arcadian shimmer: a faint detuned partner an octave up.
        this.osc(calm, t, 'sine', f * 2.004, f * 2.004, STEP_SEC * 2.5, 0.012, 0.03);
      }
    }
    if (!combat) {
      return;
    }
    const fight = music.combat;
    if (theme.kick.includes(s)) {
      this.osc(fight, t, 'sine', 150, 45, 0.2, 0.42);
      this.noise(fight, t, 0.02, 0.12, 'bandpass', 3000, 2000, 1);
    }
    if (s === 4 || s === 12) {
      this.noise(fight, t, 0.16, 0.2, 'bandpass', 1900, 1200, 0.9);
      this.osc(fight, t, 'triangle', 200, 150, 0.08, 0.12);
    }
    if (s % 2 === 1) {
      this.noise(fight, t, 0.035, s % 4 === 3 ? 0.06 : 0.035, 'highpass', 7000, 7000, 0.7);
    }
    if (s % 2 === 0) {
      // Driving bass on every eighth, an octave and the root; phone speakers get the upper one.
      const f = note(root, chord[0] ?? 0);
      this.osc(fight, t, 'sawtooth', f, f, STEP_SEC * 0.85, 0.05);
      this.osc(fight, t, 'square', f * 2, f * 2, STEP_SEC * 0.6, 0.02);
    }
    if (s === 0 && bar % 2 === 0) {
      // A brass-like stab on the chord every other bar.
      for (const tone of chord.slice(0, 3)) {
        const f = note(root * 2, tone);
        this.osc(fight, t, 'sawtooth', f, f * 0.995, 0.3, 0.025, 0.01);
      }
    }
  }
}
