import { Capacitor } from '@capacitor/core';
import rawGameplay from '../data/gameplay.json';
import { parseGameplayConfig } from '../data/gameplaySchema';
import { AudioEngine, type AudioStatusView, type SoundEvent } from '../audio/audio';
import type { RenderFeedback } from '../render/feedback';
import { APP_VERSION } from '../platform/appInfo';
import {
  SEND_FAILURE_TEXT,
  fitPayload,
  sendBugReport,
  type BugReportPayload,
  type SendResult,
} from '../platform/bugReportSender';
import { HapticsService } from '../platform/haptics';
import { saveFileForPlayer } from '../platform/playerFiles';
import { createKvStore, StorageFullError, type KvStore } from '../platform/kv';
import { pushLog, recentLogs } from '../platform/logBuffer';
import {
  decodeSave,
  encodeSave,
  SaveManager,
  type LoadedSave,
  type LoadSaveResult,
  type SaveExtras,
} from '../platform/saves';
import { SettingsStore, type SettingsState } from '../platform/settings';
import type { WatchdogReport } from '../platform/watchdog';
import type { WorldState } from '../sim/types';
import { AUTOSAVE_CHECK_INTERVAL_MS, SIM_SPEED_NORMAL } from '../sim/tuning';
import { SIM_TICK_HZ } from '../sim/constants';
import { AlertCenter, type AlertKind, type AlertSnapshot } from '../ui/alerts';
import type {
  AutosaveSummary,
  BugReportInput,
  BugReportResult,
  GameApi,
  ImportSaveResult,
  LoadSlotResult,
  SaveActionResult,
  SaveSlotSummary,
} from './api';
import { GameSpeed } from './speed';
import { showNotice } from './notice';

export interface GameServicesHost {
  getWorld(): WorldState;
  /** `skirmish` is the setup record a skirmish save carries (see matchSetup). */
  loadWorld(world: WorldState, startMatch: boolean, skirmish?: unknown): void;
  /** The running skirmish's setup record, kept with its saves so Restart works after a load. */
  matchSetup?(): unknown;
  currentScreen(): string;
  inMatch(): boolean;
  setCameraTarget(x: number, z: number): void;
  /** Screen point of a map point, or null with no 3D view (used for the alert edge flash). */
  worldToScreen?(x: number, z: number): { x: number; y: number } | null;
  setSimSpeed(multiplier: number): void;
  getSimSpeed(): number;
  freezeReport(): WatchdogReport | null;
  applySettings(settings: SettingsState): void;
  /** A short name for what a saved world is playing (a mission's title, or "Skirmish"). */
  describeWorld?(world: WorldState): string;
  /** False when a save is full-game content and the game is not unlocked (load and import ask). */
  allowsSave?(world: WorldState, skirmish: unknown): boolean;
}

export interface GameServicesOptions {
  kv?: KvStore;
  settings?: SettingsStore;
  audio?: AudioEngine;
  /** Built from the stored Haptics setting when left out (tests pass one with a fake plugin). */
  haptics?: HapticsService;
  /** Posts a bug report to the report server (tests pass a fake). */
  sendReport?: (payload: BugReportPayload) => Promise<SendResult>;
  /** Puts a file where the player can reach it (tests pass a fake). */
  saveFile?: typeof saveFileForPlayer;
  /** Shows a short line to the player (a save that failed); tests pass a recorder. */
  notice?: (text: string) => void;
  mount?: HTMLElement;
  now?: () => number;
}

const MANUAL_SLOTS = 5;
const STORAGE_FULL = 'Storage is full. Delete a save or free some space.';
const LOCKED_SAVE = 'That save is from the full game. Unlock the full game to play it.';
/** A failing autosave is said at most this often (it is retried every few minutes). */
const AUTOSAVE_NOTICE_GAP_MS = 120_000;
/** The combat music holds this long after the last shot seen on screen. */
const COMBAT_MUSIC_HOLD_MS = 8000;
/** Kill moments (buzz and sim hold) at most this often. */
const KILL_MOMENT_GAP_MS = 1000;

function audioClockMs(): number {
  return typeof performance !== 'undefined' ? performance.now() : Date.now();
}

function newMatchId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Unknown error';
}

function deviceInfo(): BugReportPayload['device'] {
  if (typeof navigator === 'undefined') {
    return { userAgent: 'unknown', platform: 'unknown', language: 'unknown', screen: 'unknown' };
  }
  return {
    userAgent: navigator.userAgent,
    platform: navigator.platform,
    language: navigator.language,
    screen:
      typeof window === 'undefined'
        ? 'unknown'
        : `${window.screen.width}x${window.screen.height}`,
  };
}

export class GameServices implements GameApi {
  public readonly api: GameApi = this;
  private readonly host: GameServicesHost;
  private readonly kv: KvStore;
  private readonly manager: SaveManager;
  private readonly settingsStore: SettingsStore;
  private readonly audioEngine: AudioEngine;
  private readonly haptics: HapticsService;
  private readonly sendReport: (payload: BugReportPayload) => Promise<SendResult>;
  private readonly saveFile: typeof saveFileForPlayer;
  private readonly notice: (text: string) => void;
  private lastAutosaveNoticeAt = -Infinity;
  private readonly alertsCenter: AlertCenter;
  private readonly speed = new GameSpeed();
  private readonly autosaveMs: number;
  private readonly autosaveTimer: number;
  private lastAutoAt = 0;
  private lastSaveResult: SaveActionResult | null = null;
  private lastLoadResult: LoadSlotResult | null = null;
  private lastImportResult: ImportSaveResult | null = null;
  private lastReport: { fileName: string; content: string } | null = null;
  private lastSendResult: BugReportResult | null = null;
  private forceStorageFull = false;
  /** The running match: every save of it carries this id, so its autosaves go when it ends. */
  private matchId: string | null = null;
  /** The autosave slot the running match was loaded from (old saves carry no match id). */
  private loadedAutoSlot: string | null = null;
  /** Autosave writes still in flight; clearing a match's autosaves waits for them. */
  private readonly autoWrites = new Set<Promise<unknown>>();
  /** When a shot was last fired on screen (for the combat music). */
  private lastVisibleShotAt = Number.NEGATIVE_INFINITY;
  private lastKillMomentAt = Number.NEGATIVE_INFINITY;
  private musicFaction: 'human' | 'alien' = 'human';

  constructor(host: GameServicesHost, options: GameServicesOptions = {}) {
    this.host = host;
    this.kv = options.kv ?? createKvStore();
    this.manager = new SaveManager(this.kv, { gameVersion: APP_VERSION });
    this.settingsStore = options.settings ?? new SettingsStore();
    this.audioEngine = options.audio ?? new AudioEngine();
    this.haptics = options.haptics ?? new HapticsService(this.settingsStore.getValue('haptics'));
    this.sendReport = options.sendReport ?? ((payload) => sendBugReport(payload));
    this.saveFile = options.saveFile ?? saveFileForPlayer;
    this.notice = options.notice ?? showNotice;
    this.alertsCenter = new AlertCenter({
      host: options.mount ?? document.body,
      onJump: (x, z) => {
        this.host.setCameraTarget(x, z);
      },
      locate: (x, z) => this.host.worldToScreen?.(x, z) ?? null,
      onAlert: (alert) => {
        this.audioEngine.play({ type: 'alert', kind: alert.kind });
        void this.haptics.alert();
      },
      now: options.now,
    });
    const gameplay = parseGameplayConfig(rawGameplay);
    this.autosaveMs = gameplay.autosaveMinutes * 60_000;
    this.host.setSimSpeed(this.speed.multiplier);
    this.applySettings(this.settingsStore.get());
    this.settingsStore.subscribe((state) => {
      this.applySettings(state);
    });
    this.lastAutoAt = Date.now();
    this.autosaveTimer = window.setInterval(() => {
      void this.maybeAutosave();
    }, AUTOSAVE_CHECK_INTERVAL_MS);
    this.alertsCenter.setEnabled(false);
  }

  settings(): Readonly<SettingsState> {
    return this.settingsStore.get();
  }

  setSetting<K extends keyof SettingsState>(key: K, value: SettingsState[K]): void {
    this.settingsStore.set(key, value);
  }

  simSpeed(): number {
    return this.host.getSimSpeed();
  }

  speedLabel(): string {
    return this.speed.label;
  }

  cycleSpeed(): void {
    this.speed.cycle();
    this.host.setSimSpeed(this.speed.multiplier);
  }

  setSpeedMultiplier(multiplier: number): void {
    this.speed.setMultiplier(multiplier);
    this.host.setSimSpeed(this.speed.multiplier);
  }

  async saveToSlot(slot: string): Promise<SaveActionResult> {
    const label = /^manual-\d+$/.test(slot) ? `slot ${slot.slice('manual-'.length)}` : slot;
    return this.writeSave(() => this.manager.save(slot, this.host.getWorld(), this.extras()), `Saved to ${label}.`);
  }

  async quitSave(): Promise<SaveActionResult> {
    const result = await this.writeSave(
      async () => {
        await this.trackAutosave(this.manager.autosave(this.host.getWorld(), this.extras()));
      },
      'Saved. Tap Continue on the title screen to play on.',
    );
    if (result.status === 'ok') {
      this.lastAutoAt = Date.now();
    }
    return result;
  }

  async deleteSlot(slot: string): Promise<SaveActionResult> {
    try {
      await this.manager.remove(slot);
      return { status: 'ok', message: 'Save deleted.' };
    } catch (error) {
      return { status: 'error', message: `Delete failed: ${errorMessage(error)}` };
    }
  }

  async loadFromSlot(slot: string): Promise<LoadSlotResult> {
    const loaded = await this.manager.load(slot);
    if (loaded.status === 'ok' && this.host.allowsSave?.(loaded.save.world, loaded.save.meta.skirmish) === false) {
      const locked: LoadSlotResult = { status: 'locked', message: LOCKED_SAVE };
      this.lastLoadResult = locked;
      return locked;
    }
    const result = this.fromLoadResult(loaded);
    if (result.status === 'ok' && loaded.status === 'ok') {
      this.matchId = loaded.save.meta.matchId ?? newMatchId();
      this.loadedAutoSlot = slot.startsWith('auto-') ? slot : null;
      if (this.loadedAutoSlot && !loaded.save.meta.matchId) {
        // An autosave from before match ids: stamp it with this match's id, so it goes with the
        // match's other autosaves even after a Save & quit and another Continue.
        try {
          await this.manager.save(slot, loaded.save.world, { matchId: this.matchId, ...(loaded.save.meta.skirmish !== undefined ? { skirmish: loaded.save.meta.skirmish } : {}) });
        } catch {
          // Storage trouble: the loaded slot is still cleared by loadedAutoSlot when this run ends.
        }
      }
      this.host.loadWorld(loaded.save.world, !this.host.inMatch(), loaded.save.meta.skirmish);
      result.savedAtIso = loaded.save.meta.savedAtIso;
    }
    this.lastLoadResult = result;
    return result;
  }

  async listSaveSlots(): Promise<SaveSlotSummary[]> {
    const summaries: SaveSlotSummary[] = [];
    for (let index = 1; index <= MANUAL_SLOTS; index += 1) {
      const slot = `manual-${index}`;
      const loaded = await this.manager.load(slot);
      if (loaded.status === 'ok') {
        const world = loaded.save.world;
        summaries.push({
          slot,
          savedAtIso: loaded.save.meta.savedAtIso,
          status: 'ok',
          title: this.describe(world),
          playSeconds: Math.floor(world.tick / SIM_TICK_HZ),
        });
      } else {
        summaries.push({ slot, savedAtIso: null, status: loaded.status });
      }
    }
    return summaries;
  }

  async latestAutosave(): Promise<AutosaveSummary | null> {
    // The newest autosave wins, but only of a match that can still be played on.
    const preferred = await this.manager.latestAutosaveSlot();
    const slots = (await this.manager.listSlots()).filter((slot) => slot.startsWith('auto-'));
    let best: { slot: string; save: LoadedSave } | null = null;
    for (const slot of slots) {
      const loaded = await this.manager.load(slot);
      if (loaded.status !== 'ok' || loaded.save.world.result !== null) {
        continue;
      }
      if (slot === preferred) {
        best = { slot, save: loaded.save };
        break;
      }
      if (!best || loaded.save.meta.savedAtIso > best.save.meta.savedAtIso) {
        best = { slot, save: loaded.save };
      }
    }
    if (!best) {
      return null;
    }
    const world = best.save.world;
    return {
      slot: best.slot,
      savedAtIso: best.save.meta.savedAtIso,
      mode: world.mission ? 'mission' : 'skirmish',
      playSeconds: Math.floor(world.tick / SIM_TICK_HZ),
      title: this.describe(world),
    };
  }

  /** A new match is starting: its saves get a fresh match id. */
  beginMatch(): void {
    this.matchId = newMatchId();
    this.loadedAutoSlot = null;
    // Every new match starts at normal speed (Fast left on in the last one is a surprise here).
    this.speed.setMultiplier(SIM_SPEED_NORMAL);
    this.host.setSimSpeed(this.speed.multiplier);
  }

  /** The running match ended: its autosaves can't be played on, so Continue stops offering them. */
  async finishMatch(): Promise<void> {
    await this.discardMatch();
  }

  /**
   * Drops the running match's autosaves (it ended, was restarted or was quit without saving), so
   * Continue never offers it: every autosave carrying its id, the autosave it was loaded from
   * (a save from before match ids has none), and any autosave holding a finished result.
   */
  async discardMatch(): Promise<void> {
    const finished = this.matchId;
    const loadedSlot = this.loadedAutoSlot;
    this.matchId = null;
    this.loadedAutoSlot = null;
    // An autosave still being written would otherwise land after the clean-up.
    while (this.autoWrites.size > 0) {
      await Promise.allSettled([...this.autoWrites]);
    }
    const slots = (await this.manager.listSlots()).filter((slot) => slot.startsWith('auto-'));
    for (const slot of slots) {
      const loaded = await this.manager.load(slot);
      if (loaded.status !== 'ok') {
        continue;
      }
      const id = loaded.save.meta.matchId;
      const ended =
        loaded.save.world.result !== null ||
        (finished !== null && id === finished) ||
        (slot === loadedSlot && (id === undefined || id === finished));
      if (ended) {
        await this.manager.remove(slot);
      }
    }
  }

  async resumeLastGame(): Promise<LoadSlotResult> {
    const latest = await this.latestAutosave();
    if (!latest) {
      const result: LoadSlotResult = { status: 'missing', message: 'No autosave found.' };
      this.lastLoadResult = result;
      return result;
    }
    return this.loadFromSlot(latest.slot);
  }

  /** The running match as save text (with its match id and skirmish setup, so Restart works after import). */
  exportSave(): Promise<string> {
    return Promise.resolve(
      encodeSave(this.host.getWorld(), {
        gameVersion: APP_VERSION,
        savedAtIso: new Date().toISOString(),
        ...this.extras(),
      }),
    );
  }

  /**
   * Writes a save file the player can keep or move to another phone: the match being played, or
   * from the title screen the game Continue would load. Says where the file went.
   */
  async exportSaveFile(): Promise<SaveActionResult> {
    let text: string;
    if (this.host.inMatch()) {
      text = await this.exportSave();
    } else {
      const latest = await this.latestAutosave();
      const loaded = latest ? await this.manager.load(latest.slot) : null;
      if (!loaded || loaded.status !== 'ok') {
        return { status: 'error', message: 'There is no game to export yet. Start or continue a game first.' };
      }
      text = encodeSave(loaded.save.world, { ...loaded.save.meta, savedAtIso: new Date().toISOString() });
    }
    const stamp = new Date().toISOString().slice(0, 19).replace(/[T:]/g, '-');
    const written = await this.saveFile(`tankcommand-save-${stamp}.json`, text);
    if (!written.ok) {
      return { status: 'error', message: `Export failed. ${written.message}` };
    }
    pushLog('info', `Save exported to ${written.where}`);
    return { status: 'ok', message: `Save exported: ${written.where}.` };
  }

  async importSave(text: string): Promise<ImportSaveResult> {
    const decoded = decodeSave(text);
    if (!decoded.ok) {
      const result: ImportSaveResult =
        decoded.reason === 'incompatible'
          ? { status: 'incompatible', message: 'That save is incompatible with this version.' }
          : { status: 'invalid', message: 'That file is not a valid TankCommand save.' };
      this.lastImportResult = result;
      return result;
    }
    if (this.forceStorageFull) {
      const result: ImportSaveResult = { status: 'full', message: STORAGE_FULL };
      this.lastImportResult = result;
      return result;
    }
    if (this.host.allowsSave?.(decoded.world, decoded.meta.skirmish) === false) {
      const result: ImportSaveResult = { status: 'locked', message: LOCKED_SAVE };
      this.lastImportResult = result;
      return result;
    }
    const matchId = decoded.meta.matchId ?? newMatchId();
    const extras = { matchId, ...(decoded.meta.skirmish !== undefined ? { skirmish: decoded.meta.skirmish } : {}) };
    // An import goes into the first empty manual slot. With none free it becomes the latest
    // autosave rather than overwriting one of the player's own saves.
    let slot: string | null = null;
    let autoSlot: string | null = null;
    for (let index = 1; index <= MANUAL_SLOTS && slot === null; index += 1) {
      if ((await this.manager.load(`manual-${index}`)).status === 'missing') {
        slot = `manual-${index}`;
      }
    }
    try {
      if (slot) {
        await this.manager.save(slot, decoded.world, extras);
      } else {
        autoSlot = await this.trackAutosave(this.manager.autosave(decoded.world, extras));
      }
    } catch (error) {
      const result: ImportSaveResult =
        error instanceof StorageFullError
          ? { status: 'full', message: STORAGE_FULL }
          : { status: 'error', message: `Import failed: ${errorMessage(error)}` };
      this.lastImportResult = result;
      return result;
    }
    this.matchId = matchId;
    this.loadedAutoSlot = autoSlot;
    this.host.loadWorld(decoded.world, !this.host.inMatch(), decoded.meta.skirmish);
    // Say where it went: a manual slot, or (all five full) the autosaves that Continue reads.
    const where = slot
      ? ` into slot ${slot.slice('manual-'.length)}`
      : '. All five slots are full, so tap Continue on the title screen to play it';
    const result: ImportSaveResult = { status: 'ok', message: `Save imported${where}.` };
    this.lastImportResult = result;
    return result;
  }

  playSound(event: SoundEvent): void {
    this.audioEngine.play(event);
    if (event.type === 'selection') {
      void this.haptics.selection();
    } else if (event.type === 'orderAck') {
      void this.haptics.order();
    }
  }

  unlockAudio(): void {
    this.audioEngine.unlock();
  }

  audioStatus(): AudioStatusView {
    return this.audioEngine.status();
  }

  setMusic(faction: 'human' | 'alien', combat: boolean): void {
    this.audioEngine.setMusic(faction, combat);
  }

  /** The app went to the background (true) or came back (false): audio stops and starts with it. */
  setAudioSuspended(suspended: boolean): void {
    this.audioEngine.setSuspended(suspended);
  }

  /**
   * What the battlefield view calls as it draws: sounds where they happen, fights on screen (for
   * the combat music) and the kill moment for big kills (a sound is already playing; this adds a
   * buzz and a brief hold of the sim through `freeze`, at most once a second).
   */
  renderFeedback(freeze: (ms: number) => void): RenderFeedback {
    return {
      sound: (event, place) => {
        this.audioEngine.play(event, place);
      },
      combatSeen: () => {
        this.lastVisibleShotAt = audioClockMs();
      },
      bigKill: (weight) => {
        const now = audioClockMs();
        if (now - this.lastKillMomentAt < KILL_MOMENT_GAP_MS) {
          return;
        }
        this.lastKillMomentAt = now;
        void this.haptics.order();
        freeze(weight >= 2 ? 60 : 40);
      },
    };
  }

  raiseAlert(kind: AlertKind, x: number, z: number, message?: string): void {
    this.alertsCenter.raiseAlert(kind, x, z, message);
  }

  alerts(): AlertSnapshot[] {
    return this.alertsCenter.list();
  }

  jumpToAlert(id: number): void {
    const alert = this.alertsCenter.get(id);
    if (alert) {
      this.host.setCameraTarget(alert.x, alert.z);
    }
  }

  /** Haptics for the moments that matter (see HapticsService). */
  feel(event: 'ownStructureLost' | 'enemyStructureDestroyed' | 'success'): void {
    if (event === 'success') {
      void this.haptics.success();
    } else {
      void this.haptics.structureFell(event === 'ownStructureLost');
    }
  }

  async saveBugReport(input: BugReportInput): Promise<BugReportResult> {
    const save = input.includeSave
      ? encodeSave(this.host.getWorld(), {
          gameVersion: APP_VERSION,
          savedAtIso: new Date().toISOString(),
          ...this.extras(),
        })
      : null;
    const content = JSON.stringify(
      {
        version: APP_VERSION,
        createdAt: new Date().toISOString(),
        message: input.message,
        includeSave: input.includeSave,
        device: deviceInfo(),
        lastFreezeReport: this.host.freezeReport(),
        logs: recentLogs(200),
        save,
      },
      null,
      2,
    );
    const fileName = `bug-report-${Date.now()}.json`;
    // Somewhere the player can open and share it (Documents on the phone), not the app's own folder.
    const written = await this.saveFile(fileName, content);
    if (!written.ok) {
      return { status: 'error', message: `Could not save the report. ${written.message}` };
    }
    this.lastReport = { fileName, content };
    pushLog('info', `Bug report saved to ${written.where}`);
    return { status: 'ok', message: `Saved to ${written.where}`, fileName: written.where, content };
  }

  async sendBugReport(input: BugReportInput): Promise<BugReportResult> {
    if (input.message.trim().length === 0) {
      return { status: 'error', message: 'Describe what went wrong first.' };
    }
    const freeze = this.host.freezeReport();
    const platform = Capacitor.getPlatform();
    const payload: BugReportPayload = {
      message: input.message,
      version: APP_VERSION,
      platform: platform === 'android' || platform === 'ios' ? platform : 'web',
      device: deviceInfo(),
      lastFreeze: freeze ? `${freeze.channel} stalled for ${Math.round(freeze.stalledMs)} ms` : null,
      logs: recentLogs(200),
      save: input.includeSave
        ? encodeSave(this.host.getWorld(), { gameVersion: APP_VERSION, savedAtIso: new Date().toISOString(), ...this.extras() })
        : null,
    };
    const sent = await this.sendReport(payload);
    if (sent.ok) {
      pushLog('info', 'Bug report sent');
      // fitPayload drops a save too big to send, and the server says if it could not attach one;
      // either way the player ticked it, so say so.
      const saveLeftOut =
        payload.save !== null && (fitPayload(payload).save === null || sent.saveAttached === false);
      const result: BugReportResult = {
        status: 'sent',
        message: saveLeftOut
          ? 'Report sent, but the save file was too big to go with it. Thank you!'
          : 'Report sent. Thank you!',
      };
      this.lastSendResult = result;
      return result;
    }
    const reason = SEND_FAILURE_TEXT[sent.reason];
    const saved = await this.saveBugReport(input);
    const result: BugReportResult =
      saved.status === 'ok'
        ? {
            status: 'notSent',
            message: `Not sent: ${reason}. Saved on this device instead${saved.fileName ? `, in ${saved.fileName}` : ''}.`,
            ...(saved.fileName ? { fileName: saved.fileName } : {}),
            ...(saved.content ? { content: saved.content } : {}),
          }
        : { status: 'error', message: `Not sent: ${reason}. ${saved.message}` };
    this.lastSendResult = result;
    return result;
  }

  lastSendOutcome(): BugReportResult | null {
    return this.lastSendResult;
  }

  lastFreezeReport(): WatchdogReport | null {
    return this.host.freezeReport();
  }

  logs(): string[] {
    return recentLogs(200);
  }

  version(): string {
    return APP_VERSION;
  }

  setMatchActive(active: boolean): void {
    this.alertsCenter.setEnabled(active);
  }

  observe(world: WorldState): void {
    if (!this.host.inMatch()) {
      this.alertsCenter.setEnabled(false);
      this.audioEngine.setMusic(this.musicFaction, false);
      return;
    }
    this.alertsCenter.setEnabled(true);
    this.alertsCenter.update(world);
    // Combat music only for a fight on screen, held a while after the last shot seen so it does not
    // flutter between volleys. The theme is the player's own side's.
    const combat = audioClockMs() - this.lastVisibleShotAt < COMBAT_MUSIC_HOLD_MS;
    const faction = world.factions.find((entry) => entry.player === 1)?.faction === 'alien' ? 'alien' : 'human';
    this.musicFaction = faction;
    this.audioEngine.setMusic(faction, combat);
  }

  resetAlerts(world?: WorldState): void {
    this.alertsCenter.reset(world);
  }

  async maybeAutosave(): Promise<void> {
    if (!this.host.inMatch()) {
      return;
    }
    if (Date.now() - this.lastAutoAt < this.autosaveMs) {
      return;
    }
    await this.autosaveNow();
  }

  async onBackground(): Promise<void> {
    if (!this.host.inMatch()) {
      return;
    }
    await this.autosaveNow();
  }

  async requestAutosave(): Promise<void> {
    await this.autosaveNow();
  }

  lastSaveOutcome(): SaveActionResult | null {
    return this.lastSaveResult;
  }

  lastLoadOutcome(): LoadSlotResult | null {
    return this.lastLoadResult;
  }

  lastImportOutcome(): ImportSaveResult | null {
    return this.lastImportResult;
  }

  lastBugReport(): { fileName: string; content: string } | null {
    return this.lastReport;
  }

  async writeRawSave(slot: string, text: string): Promise<void> {
    await this.kv.set(`save:${slot}`, text);
  }

  setStorageFullForTest(value: boolean): void {
    this.forceStorageFull = value;
  }

  dispose(): void {
    window.clearInterval(this.autosaveTimer);
    this.alertsCenter.dispose();
  }

  private trackAutosave<T>(write: Promise<T>): Promise<T> {
    this.autoWrites.add(write);
    const settle = (): void => {
      this.autoWrites.delete(write);
    };
    write.then(settle, settle);
    return write;
  }

  private async autosaveNow(): Promise<void> {
    // No match id: the match is being discarded or has ended, and nothing of it should be kept.
    if (this.matchId === null) {
      return;
    }
    try {
      await this.trackAutosave(this.manager.autosave(this.host.getWorld(), this.extras()));
      this.lastAutoAt = Date.now();
    } catch (error) {
      this.lastSaveResult =
        error instanceof StorageFullError
          ? { status: 'full', message: STORAGE_FULL }
          : { status: 'error', message: `Autosave failed: ${errorMessage(error)}` };
      pushLog('error', `Autosave failed: ${errorMessage(error)}`);
      // Said, not swallowed: the player should know Continue will not have this match.
      const now = Date.now();
      if (now - this.lastAutosaveNoticeAt >= AUTOSAVE_NOTICE_GAP_MS) {
        this.lastAutosaveNoticeAt = now;
        this.notice(error instanceof StorageFullError ? `Autosave failed. ${STORAGE_FULL}` : 'Autosave failed. Save from the pause menu to be safe.');
      }
    }
  }

  private extras(): SaveExtras {
    const skirmish = this.host.matchSetup?.();
    return {
      ...(this.matchId ? { matchId: this.matchId } : {}),
      ...(skirmish !== undefined ? { skirmish } : {}),
    };
  }

  private describe(world: WorldState): string {
    return this.host.describeWorld?.(world) ?? (world.mission ? 'Campaign' : 'Skirmish');
  }

  private async writeSave(write: () => Promise<void>, okMessage: string): Promise<SaveActionResult> {
    let result: SaveActionResult;
    if (this.forceStorageFull) {
      result = { status: 'full', message: STORAGE_FULL };
    } else {
      try {
        await write();
        result = { status: 'ok', message: okMessage };
      } catch (error) {
        result =
          error instanceof StorageFullError
            ? { status: 'full', message: STORAGE_FULL }
            : { status: 'error', message: `Save failed: ${errorMessage(error)}` };
      }
    }
    this.lastSaveResult = result;
    return result;
  }

  private applySettings(state: SettingsState): void {
    this.audioEngine.setMasterVolume(state.masterVolume);
    this.audioEngine.setMusicVolume(state.musicVolume);
    this.audioEngine.setEffectsVolume(state.effectsVolume);
    this.haptics.setEnabled(state.haptics);
    this.host.applySettings(state);
  }

  private fromLoadResult(loaded: LoadSaveResult): LoadSlotResult {
    switch (loaded.status) {
      case 'ok':
        return { status: 'ok', message: 'Save loaded.' };
      case 'missing':
        return { status: 'missing', message: 'That save slot is empty.' };
      case 'corrupt':
        return { status: 'corrupt', message: 'That save is corrupt and could not be loaded.' };
      case 'incompatible':
        return {
          status: 'incompatible',
          message: 'That save is incompatible with this version.',
        };
    }
  }
}
