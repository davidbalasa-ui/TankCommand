import rawManifest from '../public/assets/manifest.json';
import { cutsceneFor, introFilmDue, playCutscene, playIntroFilm } from './ui/introFilm';
import { parseAssetManifest } from './assets/manifestSchema';
import { AssetRegistry } from './assets/registry';
import { applyEdition, detectEdition } from './assets/edition';
import { renameForEdition } from './ui/editionText';
import { createSkirmishWorld, loadSimData, type SimData } from './data/simData';
import { MISSIONS, MISSION_MAP_SEED, buildMissionWorld, missionsOf, nextMission } from './data/missions';
import { createKvStore, type KvStore } from './platform/kv';
import {
  ProgressStore,
  emptyProgress,
  mergeProgress,
  missionStatus,
  recordWin,
  setCampaignDifficulty,
  type CampaignDifficulty,
  type CampaignProgress,
} from './platform/progress';
import { betterMedal, medalFor, parTimeSec, type Medal } from './platform/medals';
import { padLines } from './ui/padLines';
import {
  loadRecords,
  recordSkirmish,
  saveRecords,
  type SkirmishMapRecord,
  type SkirmishOutcome,
  type SkirmishRecords,
} from './platform/skirmishRecords';
import { showNotice } from './game/notice';
import type { MapRow } from './data/mapSchema';
import type { MissionRow } from './sim/missionSchema';
import type { StructureRow } from './data/structureSchema';
import type { UnitRow } from './data/unitSchema';
import { createScreens } from './ui/screens';
import {
  ScreenRouter,
  type BuildItemView,
  type BriefingView,
  type CampaignId,
  type MissionListItem,
  type ObjectiveView,
  type ResultView,
  type SkirmishConfig,
  type DropQueueView,
  type HudHandle,
  type HudSnapshot,
  type ItemResearchView,
  type KitView,
  type PlacementView,
  type ResearchQueueView,
  type RendererHandle,
  type ScreenContext,
  type ScreenId,
  type WorkerActions,
} from './ui/router';
import { InputController, type IssuedCommand } from './ui/input';
import { hashWorld, snapshot } from './sim/world';
import type {
  CommandOutcome,
  DepositState,
  PlayerId,
  ResearchNode,
  SimStructureType,
  SimUnitType,
  Stance,
  WorldState,
} from './sim/types';
import { validateCommand, type Command } from './sim/commands';
import { FixedStepLoop } from './sim/loop';
import { SIM_TICK_HZ } from './sim/constants';
import {
  DEPOSIT_PICK_RADIUS,
  RUBBLE_TTL_SEC,
  UNIT_CAP,
  WRECK_TTL_SEC,
} from './sim/tuning';
import {
  Watchdog,
  installGlobalErrorCapture,
  type WatchdogReport,
} from './platform/watchdog';
import { App as CapacitorApp } from '@capacitor/app';
import { Capacitor } from '@capacitor/core';
import { bindLifecycleToBrowserAndCapacitor, type Lifecycle } from './platform/lifecycle';
import { pushLog } from './platform/logBuffer';
import {
  DEFAULT_SETTINGS,
  type SettingsState,
} from './platform/settings';
import type { RenderStats, RenderView, ScreenBounds } from './render/renderer';
import type { AlertKind, AlertSnapshot } from './ui/alerts';
import type { AudioStatusView } from './audio/audio';
import type {
  ImportSaveResult,
  LoadSlotResult,
  SaveActionResult,
  SaveSlotSummary,
} from './game/api';
import { GameServices } from './game/services';
import { FpsMeter } from './ui/fpsMeter';
import { addStructure, addUnit, placementValidity, structureAtPoint } from './sim/spawn';
import { isItemUnlocked, researchDone, researchPlan, researchRejection, researchStatus, unlockingNode } from './sim/research';
import { missionAllows } from './sim/triggers';
import { upgradeRejection } from './sim/upgrades';
import { UPGRADE_COST_METAL, UPGRADE_COST_ORE } from './sim/tuning';
import { perceivedUnits } from './sim/vision';
import { addAi, stepWithAi } from './ai/driver';
import { missionMarkers } from './sim/triggers';
import type { AiDifficulty, StructureState } from './sim/types';
import type { BaseAction, BaseView, ResearchNodeView } from './ui/basePanel';
import type { UpgradeKind } from './sim/types';
import { needsFullGame, type ContentRef } from './data/fullGame';
import { PurchaseService } from './platform/purchases';
import { CloudProgressSync } from './platform/cloudProgress';

export type { IssuedCommand } from './ui/input';

export interface UnitView {
  id: number;
  owner: PlayerId;
  typeId: string;
  x: number;
  z: number;
  hp: number;
  selected: boolean;
  stance: Stance;
  orderKind: string;
  pathPoints: number;
  queued: boolean;
  orderX: number | null;
  orderZ: number | null;
  jobKind: string | null;
  jobStage: string | null;
  jobTargetId: number | null;
  jobSource: string | null;
  load: number;
  workerKind: string | null;
}

export interface CameraView {
  targetX: number;
  targetZ: number;
  distance: number;
  yaw: number;
  pitch: number;
}

export interface QualityView {
  level: number;
  pixelRatio: number;
  shadows: boolean;
}

export interface StructureView {
  id: number;
  owner: PlayerId;
  typeId: string;
  kind: string;
  x: number;
  z: number;
  hp: number;
  maxHp: number;
}

interface PlacementState {
  kitId: number;
  structureTypeId: string;
  name: string;
  x: number;
  z: number;
  valid: boolean;
  /** Why it can't go here (placementValidity's reason), or null when it can. */
  reason: string | null;
}

/**
 * A command the player actually issues. Everything except the test/debug
 * commands counts, so new order kinds from later packages are blocked while
 * paused without touching this list.
 */
function isPlayerOrder(command: Command): boolean {
  return command.kind !== 'noop' && !command.kind.startsWith('debug.');
}

/** How far the title camera's target sits to the screen-left of the fight, keeping it clear of the menu. */
const TITLE_SIDE_OFFSET = 10;
/** Where the title fight centres, metres from the pad toward the raiders. */
const TITLE_FIGHT_REACH = 14;
/** The title camera's pitch: well below the in-match range, for a cinematic, near-ground view. */
const TITLE_PITCH = (15 * Math.PI) / 180;
/** How close the title camera sits: near enough that the tanks read as machines, not counters. */
const TITLE_DISTANCE = 29;
/**
 * The title scene's light: last light of the day, the sun low behind the fight so hulls catch a
 * warm rim and throw long shadows toward the camera, under a deep blue sky. `sunOffset` is filled
 * in per view, from the camera's heading.
 */
const TITLE_MOOD = {
  skyZenith: '#070d1f',
  skyMid: '#3a2f5c',
  skyHorizon: '#f29a55',
  skyHorizonBand: 0.11,
  haze: '#8e6a5c',
  sunColor: 0xffb47a,
  sunIntensity: 3.4,
  skyLight: 0x7f95d8,
  groundLight: 0x2a1f1c,
  ambientIntensity: 0.42,
  reflectionIntensity: 0.4,
} as const;

/** Why research or an upgrade can't start, in the player's words (the sim gives codes). */
const PLAIN_REASONS: Record<string, string> = {
  unknownNode: 'Not available',
  alreadyDone: 'Done',
  alreadyResearching: 'Researching',
  researchBusy: 'After the current research',
  unaffordable: 'Cannot afford',
  unknownTarget: 'Not available',
  notAvailable: 'Not for this vehicle',
  alreadyHave: 'Owned',
  notResearched: 'Not researched',
};

function plainReason(code: string | null): string | null {
  return code === null ? null : (PLAIN_REASONS[code] ?? 'Not available');
}

/** The slow-motion finish: sim speed and how long it lasts before the results come up. */
const FINALE_SPEED = 0.3;
const FINALE_MS = 1500;
/** How fast the camera settles on the final kill (time constant, ms). */
const FINALE_CAMERA_MS = 260;
/** A kill this many ticks before the end still counts as the final one (a mission ending on a trigger). */
const FINAL_KILL_TICKS = SIM_TICK_HZ * 3;
const SIM_DT = 1 / SIM_TICK_HZ;

/** A skirmish's setup as kept with its saves (see GameServicesHost.matchSetup). */
interface SkirmishSetupRecord {
  config: SkirmishConfig;
  mapId: string | undefined;
  fog: boolean;
  ai: boolean;
}

function parseSkirmishSetup(value: unknown): SkirmishSetupRecord | null {
  if (typeof value !== 'object' || value === null) {
    return null;
  }
  const record = value as Partial<SkirmishSetupRecord>;
  const config = record.config;
  const faction = (f: unknown): f is 'human' | 'alien' => f === 'human' || f === 'alien';
  const level = (d: unknown): d is AiDifficulty => d === 'easy' || d === 'normal' || d === 'hard';
  if (
    typeof config !== 'object' ||
    config === null ||
    !faction(config.faction) ||
    !Array.isArray(config.opponents) ||
    config.opponents.length === 0 ||
    !config.opponents.every(
      (o) =>
        typeof o === 'object' &&
        o !== null &&
        faction(o.faction) &&
        level(o.difficulty) &&
        (o.personality === undefined || ['balanced', 'rusher', 'turtle'].includes(o.personality)),
    ) ||
    !['low', 'normal', 'high'].includes(config.resources) ||
    !['padOnly', 'padForce'].includes(config.force) ||
    typeof record.fog !== 'boolean' ||
    typeof record.ai !== 'boolean' ||
    (record.mapId !== undefined && typeof record.mapId !== 'string')
  ) {
    return null;
  }
  return {
    config: { ...config, opponents: config.opponents.map((o) => ({ ...o })) },
    mapId: record.mapId,
    fog: record.fog,
    ai: record.ai,
  };
}

export class App {
  public readonly router: ScreenRouter;
  private readonly registry: AssetRegistry;
  private readonly unitTypes: ReadonlyMap<string, SimUnitType>;
  private readonly structureTypes: ReadonlyMap<string, SimStructureType>;
  private readonly unitRows: UnitRow[];
  private readonly structureRows: StructureRow[];
  private readonly researchTree: ReadonlyMap<string, ResearchNode>;
  private readonly mapData: MapRow;
  private readonly mapRows: MapRow[];
  private world: WorldState;
  private readonly fpsMeter = new FpsMeter();
  private viewCache: { source: WorldState; view: WorldState } | null = null;
  private pendingCommands: Command[] = [];
  private readonly fixed: FixedStepLoop;
  private readonly watchdog: Watchdog;
  private lastFreeze: WatchdogReport | null = null;
  private lifecycle: Lifecycle | null = null;
  private renderView: RenderView | null = null;
  private input: InputController | null = null;
  private raf = 0;
  private checkTimer = 0;
  private lastFrame = 0;
  private paused = false;
  private uiPaused = false;
  private lifecyclePaused = false;
  private lifecyclePauseScreen: ScreenId | null = null;
  private freezeSimUntil = 0;
  private selectedIds: number[] = [];
  private simSpeedMultiplier = 1;
  private missionAttempts = 0;
  /**
   * The next start is a new pick (a mission chosen from the list or Next, or Start on the
   * skirmish setup), not a restart of the match being played: restarts keep its settings.
   */
  private freshStart = true;
  /** How the running skirmish was set up; null for a loaded old save that does not say. */
  private matchSetup: SkirmishSetupRecord | null = null;
  private queueModeValue = false;
  private selectModeValue = false;
  private attackMoveArmedValue = false;
  private patrolArmedValue = false;
  private leftHandedValue = false;
  private fogValue = true;
  private aiValue = true;
  private mapIdValue: string | undefined;
  private readonly simData: SimData;
  private mode: { kind: 'skirmish' } | { kind: 'mission'; id: string } = { kind: 'skirmish' };
  private skirmishConfig: SkirmishConfig = {
    mapId: '',
    faction: 'human',
    opponents: [{ faction: 'alien', difficulty: 'normal' }],
    resources: 'normal',
    force: 'padForce',
    fog: true,
  };
  private campaignValue: CampaignId | null = null;
  private selectedMissionId: string | null = null;
  private progress: CampaignProgress = emptyProgress();
  private readonly kv: KvStore;
  private readonly progressStore: ProgressStore;
  /** Skirmish wins, fastest wins and streaks per map; null until read (or when unreadable). */
  private skirmishRecords: SkirmishRecords | null = null;
  /** What the last finished skirmish added to its map's record (for the results screen). */
  private lastSkirmishOutcome: SkirmishOutcome | null = null;
  /** The medal of the last won mission, and whether it beat the one it had before. */
  private lastMedal: { medal: Medal | null; isNew: boolean } | null = null;
  /** The player chose a campaign difficulty in this run (it then wins over the stored one). */
  private difficultyPicked = false;
  /** Where the latest kill happened (structure or unit), for the slow-motion finish. */
  private lastKill: { x: number; z: number; tick: number } | null = null;
  /** The slow-motion finish being played (the results wait for it), and whether it has been. */
  private finale: { until: number; focus: { x: number; z: number } | null } | null = null;
  private finalePlayed = false;
  private resultRecorded = false;
  private cutsceneShown = false;
  private matchActive = false;
  private dropPadId: number | null = null;
  private placementState: PlacementState | null = null;
  private readonly controlGroups = new Map<number, number[]>();
  private hud: HudHandle | null = null;
  private services: GameServices | null = null;
  /** The "full game unlock" purchase (everything is unlocked on the web). */
  readonly purchases = new PurchaseService();
  /** Google Play Games cloud saves of the campaign progress (Play build only; optional sign-in). */
  readonly cloud = new CloudProgressSync();

  constructor(root: HTMLElement) {
    this.registry = new AssetRegistry(applyEdition(parseAssetManifest(rawManifest), detectEdition()));
    const data = loadSimData(this.registry);
    this.simData = data;
    this.kv = createKvStore();
    this.progressStore = new ProgressStore(this.kv);
    void this.progressStore.load().then((loaded) => {
      // A mission may have been won (or the difficulty changed) before the read finished. The
      // stored difficulty stands unless the player picked one since start-up.
      const merged = mergeProgress(this.progress, loaded.progress);
      this.progress = this.difficultyPicked ? merged : { ...merged, difficulty: loaded.progress.difficulty };
      if (loaded.source === 'backup') {
        pushLog('warn', 'Campaign progress recovered from its backup copy');
      } else if (loaded.source === 'unreadable') {
        pushLog('error', 'Campaign progress could not be read');
        showNotice('Your campaign progress could not be read. It will be tried again before anything is saved.');
      }
      void this.cloud.start(() => this.progress).then((merged) => {
        this.takeCloudProgress(merged);
      });
    });
    void loadRecords(this.kv).then((records) => {
      this.skirmishRecords = records;
    });
    this.mapData = data.mapData;
    this.mapRows = data.mapRows;
    this.unitTypes = data.unitTypes;
    this.structureTypes = data.structureTypes;
    this.unitRows = data.unitRows;
    this.structureRows = data.structureRows;
    this.researchTree = data.researchTree;
    renameForEdition([data.unitRows, data.structureRows, data.structureTypes.values()]);
    this.world = this.newSkirmish();
    try {
      this.leftHandedValue = window.localStorage.getItem('setting.leftHanded') === 'true';
      this.fogValue = window.localStorage.getItem('setting.fog') !== 'revealed';
      this.aiValue = window.localStorage.getItem('setting.ai') !== 'off';
      this.mapIdValue = window.localStorage.getItem('setting.map') ?? undefined;
      this.skirmishConfig = { ...this.skirmishConfig, mapId: this.mapIdValue ?? '', fog: this.fogValue };
    } catch {
      this.leftHandedValue = false;
    }
    this.fixed = new FixedStepLoop({
      tickHz: SIM_TICK_HZ,
      maxStepsPerFrame: 20,
      step: () => {
        this.stepSimulation();
      },
    });
    this.watchdog = new Watchdog({
      now: () => performance.now(),
      freezeMs: 2000,
      recoverMs: 5000,
      onFreeze: (report) => {
        this.lastFreeze = report;
      },
      onRecover: () => {
        this.router.go('recovery');
      },
    });

    this.router = new ScreenRouter(root, createScreens(), (router): ScreenContext => ({
      router,
      api: this.services?.api,
      go: (id) => {
        this.go(id);
      },
      pauseSim: (paused) => {
        this.pauseSim(paused);
      },
      attachRenderer: (canvas) => this.attachRenderer(canvas),
      attachTitleBackdrop: (canvas) => this.attachTitleBackdrop(canvas),
      getWorld: () => this.viewWorld(),
      selection: () => this.selection(),
      setSelection: (ids) => {
        this.setSelection(ids);
      },
      issueStop: () => {
        this.stopSelected();
      },
      deselect: () => {
        this.setSelection([]);
      },
      sendCommand: (command) => this.sendCommand(command),
      getCamera: () => this.camera(),
      cameraFootprint: () => this.cameraFootprint(),
      setCameraTarget: (x, z) => {
        this.setCamera({ targetX: x, targetZ: z });
      },
      isLeftHanded: () => this.leftHandedValue,
      isFogOn: () => this.fogValue,
      setFogOn: (value) => {
        this.setFogOn(value);
      },
      setLeftHanded: (value) => {
        this.setLeftHanded(value);
      },
      isQueueMode: () => this.queueModeValue,
      setQueueMode: (value) => {
        this.queueModeValue = value;
      },
      isAttackMoveArmed: () => this.attackMoveArmedValue,
      setAttackMoveArmed: (value) => {
        this.attackMoveArmedValue = value;
        if (value) {
          this.patrolArmedValue = false;
        }
      },
      isPatrolArmed: () => this.patrolArmedValue,
      setPatrolArmed: (value) => {
        this.patrolArmedValue = value;
        if (value) {
          this.attackMoveArmedValue = false;
        }
      },
      assignGroup: (group) => {
        this.assignGroup(group);
      },
      clearGroup: (group) => {
        this.clearGroup(group);
      },
      selectGroup: (group) => {
        this.selectGroup(group);
      },
      centerGroup: (group) => {
        this.centerGroup(group);
      },
      groupMembers: (group) => this.groupMembers(group),
      registerHud: (hud) => {
        this.hud = hud;
      },
      getBuildItems: () => this.buildItems(),
      thumbnail: (kind, typeId) => this.renderView?.thumbnail(kind, typeId) ?? null,
      itemName: (typeId) => this.itemName(typeId),
      itemRole: (typeId) => this.itemRole(typeId),
      isSelectMode: () => this.selectModeValue,
      setSelectMode: (value) => {
        this.selectModeValue = value;
      },
      getOwnPads: () => this.ownPads(),
      getSelectedPadId: () => this.currentDropPadId(),
      setSelectedPad: (id) => {
        this.setSelectedPad(id);
      },
      buyItem: (itemId) => this.buyItem(itemId),
      getDropQueue: () => this.dropQueue(),
      getResearchQueue: () => this.researchQueue(),
      cancelOrder: (orderId) => {
        this.cancelOrder(orderId);
      },
      getKits: () => this.kits(),
      startPlacement: (kitId) => this.startPlacement(kitId),
      getPlacement: () => this.placement(),
      confirmPlacement: () => this.confirmPlacement(),
      cancelPlacement: () => {
        this.cancelPlacement();
      },
      chooseCampaign: (campaign) => {
        this.campaignValue = campaign;
      },
      getCampaign: () => this.campaignValue,
      getDifficulty: () => this.progress.difficulty,
      setDifficulty: (difficulty) => {
        this.difficultyPicked = true;
        this.progress = setCampaignDifficulty(this.progress, difficulty);
        this.persistProgress();
      },
      inMatch: () => this.matchActive,
      getMissionList: () => this.missionList(),
      chooseMission: (id) => this.chooseMission(id),
      getBriefing: () => this.briefing(),
      getObjectives: () => this.objectives(),
      getResultView: () => this.resultView(),
      canRestart: () => this.mode.kind === 'mission' || this.matchSetup !== null,
      chooseNextMission: () => this.chooseNextMission(),
      getSkirmishConfig: () => this.skirmishConfig,
      getSkirmishRecord: (mapId) => this.skirmishRecord(mapId),
      setSkirmishConfig: (config) => {
        this.skirmishConfig = config;
      },
      getSkirmishMaps: () =>
        this.mapRows.filter((row) => !row.campaignOnly).map((row) => ({
          id: row.id,
          name: row.name,
          preview: {
            size: row.size,
            cellSize: row.cellSize,
            seed: 1,
            starts: row.starts,
            deposits: row.deposits,
            features: row.features ?? null,
          },
          fullGame: this.lockedByPurchase({ kind: 'skirmishMap', mapId: row.id }),
        })),
      beginSkirmish: () => {
        this.freshStart = true;
        this.mode = { kind: 'skirmish' };
        this.fogValue = this.skirmishConfig.fog;
        const chosen = this.skirmishConfig.mapId || this.mapIdValue;
        // The setup screen sends a locked map to the unlock screen; this only guards a stale choice.
        this.mapIdValue =
          chosen && this.lockedByPurchase({ kind: 'skirmishMap', mapId: chosen }) ? undefined : chosen;
      },
      purchases: this.purchases,
      cloudSave: {
        available: () => this.cloud.available(),
        state: () => this.cloud.state(),
        playerName: () => this.cloud.playerName(),
        signIn: () =>
          this.cloud.signIn(() => this.progress).then((merged) => {
            this.takeCloudProgress(merged);
          }),
        syncNow: () =>
          this.cloud.sync(() => this.progress).then((merged) => {
            this.takeCloudProgress(merged);
          }),
        subscribe: (listener) => this.cloud.subscribe(listener),
      },
      getBaseView: () => this.baseView(),
      baseAction: (action) => this.baseAction(action),
      getWorkerActions: () => this.workerActions(),
      salvageSelected: () => {
        this.salvageSelected();
      },
    }));

    this.services = new GameServices({
      getWorld: () => this.world,
      loadWorld: (world, startMatch, skirmish) => {
        this.loadWorld(world, startMatch, skirmish);
      },
      matchSetup: () => (this.world.mission ? undefined : (this.matchSetup ?? undefined)),
      currentScreen: () => this.router.current(),
      inMatch: () => this.matchActive,
      setCameraTarget: (x, z) => {
        this.setCamera({ targetX: x, targetZ: z });
      },
      worldToScreen: (x, z) => this.renderView?.worldToScreen(x, z) ?? null,
      setSimSpeed: (multiplier) => {
        this.simSpeedMultiplier = Math.min(8, Math.max(0.5, multiplier));
      },
      getSimSpeed: () => this.simSpeedMultiplier,
      freezeReport: () => this.lastFreeze,
      applySettings: (settings) => {
        this.applySettings(settings);
      },
      describeWorld: (world) => {
        const id = world.mission?.def.id;
        return id ? (MISSIONS.find((item) => item.id === id)?.title ?? 'Campaign') : 'Skirmish';
      },
      allowsSave: (world, skirmish) => !this.saveNeedsFullGame(world, skirmish),
    });
    this.leftHandedValue = this.services.settings().leftHanded;
  }

  /** Saves the campaign progress on the device, then (when signed in) to the cloud. */
  private persistProgress(): void {
    this.writeProgress();
    void this.cloud.push(() => this.progress).then((merged) => {
      this.takeCloudProgress(merged);
    });
  }

  /** Writes the progress on the device; a failure is said to the player, never swallowed. */
  private writeProgress(): void {
    void this.progressStore.save(this.progress).then(
      (written) => {
        // Anything recovered from a copy that could not be read before is kept here too.
        this.progress = mergeProgress(this.progress, written);
      },
      (error: unknown) => {
        const reason = error instanceof Error ? error.message : String(error);
        pushLog('error', `Progress not saved: ${reason}`);
        showNotice('Your campaign progress could not be saved on this device. It will be tried again after the next mission.');
      },
    );
  }

  /** The cloud copy added progress this device did not have: keep it here too. */
  private takeCloudProgress(merged: CampaignProgress | null): void {
    if (!merged) {
      return;
    }
    // Merge again: a mission may have been won while the cloud call was out.
    this.progress = mergeProgress(this.progress, merged);
    this.writeProgress();
  }

  start(): void {
    void this.purchases.init().then(() => {
      // From now on a change is news (the cached flag loading at start is not).
      let unlocked = this.purchases.isUnlocked();
      this.purchases.subscribe(() => {
        const now = this.purchases.isUnlocked();
        if (now && !unlocked) {
          this.services?.feel('success');
          showNotice('The full game is unlocked. Thank you!');
        }
        unlocked = now;
      });
    });
    if (introFilmDue()) {
      // First launch: the opening film, then the title (the title's own opening plays after it).
      void playIntroFilm().then(() => {
        this.router.start('title');
      });
    } else {
      this.router.start('title');
    }
    this.lifecycle = bindLifecycleToBrowserAndCapacitor();
    this.lifecycle.on('pause', () => {
      this.services?.setAudioSuspended(true);
      this.pauseLifecycle();
      void this.services?.onBackground();
    });
    this.lifecycle.on('resume', () => {
      this.services?.setAudioSuspended(false);
      this.resumeLifecycle();
      // A pending payment may have gone through, or a code been redeemed, while away.
      void this.purchases.recheck();
    });
    this.lifecycle.on('back', () => {
      this.handleAndroidBack();
    });
    this.installAudioUnlock();
    window.addEventListener('keydown', this.onKeyDown);
    installGlobalErrorCapture(window, (error) => {
      console.error(error.message);
      pushLog('error', `${error.kind}: ${error.message}${error.stack ? `\n${error.stack.slice(0, 400)}` : ''}`);
    });
  }

  go(id: ScreenId): void {
    if (id === 'results' && this.beginFinale()) {
      // The results come up when the slow-motion finish ends (see frame).
      return;
    }
    if (id !== 'results') {
      this.finale = null;
    }
    pushLog('info', `Screen: ${id}`);
    if (id === 'loading') {
      this.startSkirmish();
    }
    if (id === 'title' || id === 'results') {
      this.matchActive = false;
    }
    if (id === 'results') {
      void this.services?.finishMatch();
      // A won act-ending mission: its film plays over the results screen, once.
      const film = this.resultView().cutscene;
      if (film && !this.cutsceneShown) {
        this.cutsceneShown = true;
        void playCutscene(film);
      }
    }
    this.router.go(id);
    this.services?.setMatchActive(this.matchActive && id !== 'results');
  }

  snapshot(): WorldState {
    return { ...snapshot(this.world) };
  }

  worldHash(): string {
    return hashWorld(this.world);
  }

  sendCommand(command: unknown): boolean {
    const validated = validateCommand(command);
    if (!validated) {
      return false;
    }
    const order = isPlayerOrder(validated);
    // GAME-01 refuses *orders* while paused. Debug-only commands (`noop`,
    // `debug.addCounter`) are not orders, so they stay accepted — HOOK-02
    // uses them specifically to steer the sim while the pause gate is up.
    if (this.paused && order) {
      return false;
    }
    const stamped = this.stampCommand(validated);
    this.pendingCommands.push(stamped);
    if (stamped.kind === 'move' || stamped.kind === 'attackMove') {
      this.renderView?.pulseMarker(stamped.x, stamped.z);
    }
    if (order) {
      this.services?.playSound({ type: 'orderAck' });
    }
    return true;
  }

  private stampCommand(command: Command): Command {
    const earliest = this.world.tick + 1;
    if (command.tick >= earliest) {
      return command;
    }
    return { ...command, tick: earliest };
  }

  // The world as the player may see it: hidden enemy units and structures are removed, remembered
  // structures come back as ghosts. Renderer, HUD, minimap and the test hook use this only.
  viewWorld(): WorldState {
    const world = this.world;
    if (!world.fogEnabled) {
      return world;
    }
    if (this.viewCache && this.viewCache.source === world) {
      return this.viewCache.view;
    }
    const perceived = perceivedUnits(world, 1);
    const ghosts: StructureState[] = perceived.ghosts.flatMap((ghost) => {
      const type = world.structureTypes.get(ghost.typeId);
      if (!type) {
        return [];
      }
      return [
        {
          id: ghost.id,
          owner: ghost.owner,
          typeId: ghost.typeId,
          x: ghost.x,
          z: ghost.z,
          hp: type.hp,
          containers: 0,
          fill: 0,
          depositId: null,
          upgrades: [],
          reloadLeft: 0,
          turretHeading: 0,
          work: null,
        },
      ];
    });
    const view: WorldState = {
      ...world,
      units: perceived.units,
      structures: [...perceived.structures, ...ghosts],
    };
    this.viewCache = { source: world, view };
    return view;
  }

  units(): UnitView[] {
    return this.viewWorld().units.map((unit) => {
      let orderX: number | null = null;
      let orderZ: number | null = null;
      const order = unit.order;
      if (order.kind === 'move' || order.kind === 'attackMove') {
        orderX = order.x;
        orderZ = order.z;
      } else if (order.kind === 'attack') {
        const targetUnit = this.world.units.find((item) => item.id === order.targetId);
        const targetStructure = this.world.structures.find((item) => item.id === order.targetId);
        if (targetUnit) {
          orderX = targetUnit.x;
          orderZ = targetUnit.z;
        } else if (targetStructure) {
          orderX = targetStructure.x;
          orderZ = targetStructure.z;
        }
      }
      const type = this.world.unitTypes.get(unit.typeId);
      return {
        id: unit.id,
        owner: unit.owner,
        typeId: unit.typeId,
        x: unit.x,
        z: unit.z,
        hp: unit.hp,
        selected: this.selectedIds.includes(unit.id),
        stance: unit.stance,
        orderKind: order.kind,
        pathPoints: unit.path.length,
        queued:
          (order.kind === 'move' || order.kind === 'attackMove') && order.queue,
        orderX,
        orderZ,
        jobKind: unit.job?.kind ?? null,
        jobStage: unit.job?.stage ?? null,
        jobTargetId: unit.job?.targetId ?? null,
        jobSource: unit.job?.kind === 'tug' ? (unit.job.source ?? 'station') : null,
        load: unit.job?.load ?? 0,
        workerKind: type?.workerKind ?? null,
      };
    });
  }

  structures(): StructureView[] {
    return this.viewWorld().structures.map((structure) => {
      const type = this.world.structureTypes.get(structure.typeId);
      return {
        id: structure.id,
        owner: structure.owner,
        typeId: structure.typeId,
        kind: type?.kind ?? 'pad',
        x: structure.x,
        z: structure.z,
        hp: structure.hp,
        maxHp: type?.hp ?? Math.max(1, structure.hp),
      };
    });
  }

  deposits(): DepositState[] {
    return this.world.deposits.map((deposit) => ({ ...deposit }));
  }

  resources(): Array<{
    player: PlayerId;
    ore: number;
    metal: number;
    oreGathered: number;
    metalGathered: number;
    unitsBuilt: number;
    unitsLost: number;
  }> {
    return this.world.resources.map((stats) => ({ ...stats }));
  }

  selection(): number[] {
    return [...this.selectedIds];
  }

  lastGroundPick(): { x: number; z: number } | null {
    return this.input?.getLastGroundPick() ?? null;
  }

  lastIssuedCommand(): IssuedCommand | null {
    return this.input?.getLastIssuedCommand() ?? null;
  }

  lastFreezeReport(): WatchdogReport | null {
    return this.lastFreeze;
  }

  lastCommandOutcome(): CommandOutcome | null {
    return this.world.lastCommandOutcome;
  }

  quality(): QualityView {
    return this.renderView?.quality() ?? { level: 0, pixelRatio: 1, shadows: false };
  }

  unitScreenCentre(id: number): { x: number; y: number } | null {
    return this.renderView?.unitScreenCentre(id) ?? null;
  }

  unitScreenBounds(id: number): ScreenBounds | null {
    return this.renderView?.unitScreenBounds(id) ?? null;
  }

  unitIsOnScreen(id: number): boolean {
    return this.renderView?.unitIsOnScreen(id) ?? false;
  }

  groundPickAt(x: number, y: number): { x: number; z: number } | null {
    return this.renderView?.pickGround(x, y) ?? null;
  }

  setSelection(ids: number[]): void {
    const valid = new Set(
      this.world.units.filter((unit) => unit.owner === 1).map((unit) => unit.id),
    );
    const next = [...new Set(ids)].filter((id) => valid.has(id));
    const previous = this.selectedIds;
    const changed =
      previous.length !== next.length ||
      next.some((id, index) => id !== previous[index]);
    this.selectedIds = next;
    if (changed && next.length > 0) {
      this.services?.playSound({ type: 'selection' });
    }
    this.hud?.refresh();
  }

  worldToScreen(x: number, z: number): { x: number; y: number } {
    return this.renderView?.worldToScreen(x, z) ?? { x: 0, y: 0 };
  }

  camera(): CameraView {
    const info = this.renderView?.cameraInfo();
    if (info) {
      return {
        targetX: info.targetX,
        targetZ: info.targetZ,
        distance: info.distance,
        yaw: info.yaw,
        pitch: info.pitch,
      };
    }
    return { targetX: 0, targetZ: 0, distance: 60, yaw: 0, pitch: 0 };
  }

  cameraFootprint(): Array<{ x: number; z: number }> {
    return this.renderView?.cameraFootprint() ?? [];
  }

  orderPaths(): Array<{ unitId: number; points: number; queued: boolean }> {
    return this.renderView?.orderPaths() ?? [];
  }

  inputState(): { longPressReady: boolean } {
    return { longPressReady: this.input?.isLongPressReady() ?? false };
  }

  hudSnapshot(): HudSnapshot | null {
    return this.hud?.snapshot() ?? null;
  }

  alerts(): AlertSnapshot[] {
    return this.services?.alerts() ?? [];
  }

  simSpeed(): number {
    return this.simSpeedMultiplier;
  }

  isSimPaused(): boolean {
    return this.paused;
  }

  settings(): SettingsState {
    return this.services?.settings() ?? DEFAULT_SETTINGS;
  }

  audioStatus(): AudioStatusView {
    return this.services?.audioStatus() ?? {
      unlocked: false,
      contextAvailable: false,
      masterVolume: 0,
      musicVolume: 0,
      effectsVolume: 0,
      played: [],
    };
  }

  buildItems(): BuildItemView[] {
    const faction = this.factionFor(1);
    const pads = this.ownPads();
    const stats = this.sideStats(1);
    const ownUnits = this.world.units.filter((unit) => unit.owner === 1 && unit.hp > 0).length;
    const queuedUnits = this.world.dropQueue.filter(
      (order) => order.owner === 1 && order.itemKind === 'unit',
    ).length;
    const disabled = (
      kind: 'unit' | 'structure',
      ore: number,
      metal: number,
      itemId: string,
    ): string | null => {
      if (!isItemUnlocked(this.world, 1, itemId)) {
        return 'Research first';
      }
      if (pads.length === 0) {
        return 'No landing pad';
      }
      if (kind === 'unit' && ownUnits + queuedUnits >= UNIT_CAP) {
        return 'Unit cap reached';
      }
      if (!stats || stats.ore < ore || stats.metal < metal) {
        return 'Cannot afford';
      }
      return null;
    };
    const items: BuildItemView[] = [];
    for (const row of this.unitRows) {
      if (row.faction !== faction || this.world.unitTypes.get(row.id)?.deploysTo || !missionAllows(this.world, 1, row.id)) {
        continue;
      }
      items.push({
        id: row.id,
        name: row.name,
        roleLabel: row.roleLabel,
        kind: 'unit',
        ore: row.cost.ore,
        metal: row.cost.metal,
        deliverySec: row.deliverySec,
        disabledReason: disabled('unit', row.cost.ore, row.cost.metal, row.id),
        research: this.itemResearch(row.id),
      });
    }
    for (const row of this.structureRows) {
      // Missions can hold items back so each one adds a single new idea; those are not listed.
      if (row.faction !== faction || row.buyable === false || !missionAllows(this.world, 1, row.id)) {
        continue;
      }
      items.push({
        id: row.id,
        name: row.name,
        roleLabel: row.roleLabel,
        kind: 'structure',
        ore: row.cost.ore,
        metal: row.cost.metal,
        deliverySec: row.deliverySec,
        disabledReason: disabled('structure', row.cost.ore, row.cost.metal, row.id),
        research: this.itemResearch(row.id),
      });
    }
    return items;
  }

  /** The research a locked card starts (undefined when the item is unlocked). */
  private itemResearch(itemId: string): ItemResearchView | undefined {
    const node = unlockingNode(this.world, 1, itemId);
    return node ? this.researchView(node.id) : undefined;
  }

  private researchView(nodeId: string): ItemResearchView | undefined {
    const plan = researchPlan(this.world, 1, nodeId);
    const first = plan?.[0];
    if (!plan || !first) {
      return undefined;
    }
    const status = researchStatus(this.world, 1);
    const chain = [status.active?.node.id, ...status.queue.map((item) => item.id)];
    const running = plan.some((step) => chain.includes(step.id));
    const busy = status.active !== null || status.queue.length > 0;
    const stats = this.sideStats(1);
    const short = !stats || stats.ore < first.cost.ore || stats.metal < first.cost.metal;
    const names = plan.map((step) => step.name);
    const active = status.active;
    return {
      nodeId,
      label: `Research ${names.join(', then ')}`,
      ore: first.cost.ore,
      metal: first.cost.metal,
      timeSec: first.timeSec,
      state: running ? 'running' : busy ? 'busy' : short ? 'short' : 'ready',
      progress: running && active && active.node.timeSec > 0 ? 1 - active.left / active.node.timeSec : 0,
    };
  }

  /** The side's research for the top queue strip: the running step, then those waiting. */
  researchQueue(): ResearchQueueView[] {
    const status = researchStatus(this.world, 1);
    const picture = (unlocks: readonly string[]): string | null =>
      unlocks.find((id) => !id.includes('_packed')) ?? null;
    const views: ResearchQueueView[] = [];
    if (status.active) {
      const node = status.active.node;
      views.push({
        nodeId: node.id,
        name: node.name,
        pictureId: picture(node.unlocks),
        progress: node.timeSec > 0 ? 1 - status.active.left / node.timeSec : 1,
        remainingSec: status.active.left,
        waiting: false,
      });
    }
    for (const node of status.queue) {
      views.push({
        nodeId: node.id,
        name: node.name,
        pictureId: picture(node.unlocks),
        progress: 0,
        remainingSec: node.timeSec,
        waiting: true,
      });
    }
    return views;
  }

  baseView(): BaseView {
    const world = this.world;
    const stats = this.sideStats(1);
    const faction = this.factionFor(1);
    const own = world.structures.filter((item) => item.owner === 1 && item.hp > 0);
    const done = researchDone(world, 1);
    const status = researchStatus(world, 1);
    const queued = status.queue.map((node) => node.id);
    const itemNames = (ids: readonly string[]): string =>
      ids.filter((id) => missionAllows(world, 1, id)).map((id) => this.itemName(id)).join(', ');
    // The research building shows the same unlocks as the locked cards: only research that
    // unlocks something this match offers.
    const nodes = [...world.researchTree.values()]
      .filter((node) => node.faction === faction && (done.has(node.id) || itemNames(node.unlocks) !== ''))
      .map((node) => {
        const view = this.researchView(node.id);
        let state: ResearchNodeView['state'] = 'available';
        let reason: string | null = null;
        if (done.has(node.id)) {
          state = 'done';
        } else if (status.active?.node.id === node.id) {
          state = 'researching';
        } else if (queued.includes(node.id)) {
          state = 'queued';
        } else if (view?.state === 'busy' || view?.state === 'running') {
          reason = 'After the current research';
        } else if (view?.state === 'short') {
          reason = 'Cannot afford';
        } else {
          reason = plainReason(researchRejection(world, 1, node.id));
        }
        return {
          id: node.id,
          name: node.name,
          unlocks: itemNames(node.unlocks),
          label: view?.label ?? `Research ${node.name}`,
          ore: view?.ore ?? node.cost.ore,
          metal: view?.metal ?? node.cost.metal,
          timeSec: view?.timeSec ?? node.timeSec,
          state,
          reason,
          progress:
            state === 'researching' && status.active && node.timeSec > 0
              ? 1 - status.active.left / node.timeSec
              : state === 'done'
                ? 1
                : 0,
        };
      });
    const structures = own
      .filter((item) => world.structureTypes.get(item.typeId)?.kind !== 'pad')
      .map((item) => {
        const type = world.structureTypes.get(item.typeId);
        return {
          id: item.id,
          name: type?.name ?? item.typeId,
          kind: type?.kind ?? 'pad',
          hpPercent: type ? Math.round((item.hp / type.hp) * 100) : 100,
          busy: item.work?.kind ?? null,
          canPack: Boolean(type?.packedUnitId),
          canDismantle: true,
        };
      });
    const units = this.selectedIds
      .map((id) => world.units.find((unit) => unit.id === id && unit.owner === 1 && unit.hp > 0))
      .filter((unit): unit is NonNullable<typeof unit> => unit !== undefined)
      .map((unit) => {
        const type = world.unitTypes.get(unit.typeId);
        const labels: Record<UpgradeKind, string> = { fireRate: 'Fire rate', armor: 'Armor', stealth: 'Stealth' };
        const kinds = (type?.upgrades ?? []).filter(
          (kind): kind is UpgradeKind => kind === 'fireRate' || kind === 'armor' || kind === 'stealth',
        );
        const upgrades = kinds.map((kind) => {
          const have = unit.upgrades.includes(kind);
          const code = have ? null : upgradeRejection(world, 1, unit.id, kind);
          return {
            kind,
            label: `${labels[kind]} · ${UPGRADE_COST_ORE} ore, ${UPGRADE_COST_METAL} metal`,
            have,
            reason: plainReason(code),
          };
        });
        return {
          id: unit.id,
          name: this.itemName(unit.typeId),
          hpPercent: type ? Math.round((unit.hp / type.hp) * 100) : 100,
          canDeploy: Boolean(type?.deploysTo),
          deployReason: null,
          upgrades,
        };
      });
    return {
      researchBusy: status.active !== null || status.queue.length > 0,
      nodes,
      structures,
      units,
      ore: stats?.ore ?? 0,
      metal: stats?.metal ?? 0,
    };
  }

  baseAction(action: BaseAction): boolean {
    const base = { tick: this.world.tick + 1, issuer: 1 };
    switch (action.kind) {
      case 'research':
        return this.sendCommand({ ...base, kind: 'research', nodeId: action.nodeId });
      case 'cancelResearch':
        return this.sendCommand({ ...base, kind: 'cancelResearch' });
      case 'pack':
        return this.sendCommand({ ...base, kind: 'pack', structureId: action.structureId });
      case 'dismantle':
        return this.sendCommand({ ...base, kind: 'dismantle', structureId: action.structureId });
      case 'deploy':
        return this.sendCommand({ ...base, kind: 'deploy', unitId: action.unitId });
      case 'upgrade':
        return this.sendCommand({
          ...base,
          kind: 'upgrade',
          targetId: action.targetId,
          upgrade: action.upgrade,
        });
    }
  }

  dropQueue(): DropQueueView[] {
    const pads = this.world.structures
      .filter((item) => item.owner === 1 && item.hp > 0 && this.world.structureTypes.get(item.typeId)?.kind === 'pad')
      .map((item) => item.id);
    const orders = this.world.dropQueue.filter((order) => order.owner === 1).sort((a, b) => a.id - b.id);
    // Each pad is its own line: an order behind another on its pad waits for that one to land.
    const lines = padLines(orders, pads);
    return orders.map((order, index) => ({
      id: order.id,
      itemId: order.itemId,
      name: this.itemName(order.itemId),
      remainingSec: order.remainingSec,
      totalSec: order.totalSec,
      progress: order.totalSec > 0 ? 1 - order.remainingSec / order.totalSec : 1,
      padId: order.padId,
      ...lines[index],
    }));
  }

  dropState(): {
    queue: DropQueueView[];
    kits: KitView[];
    selectedPadId: number | null;
    unitCount: number;
    unitCap: number;
  } {
    return {
      queue: this.dropQueue(),
      kits: this.kits(),
      selectedPadId: this.currentDropPadId(),
      unitCount: this.world.units.filter((unit) => unit.owner === 1 && unit.hp > 0).length,
      unitCap: UNIT_CAP,
    };
  }

  kits(): KitView[] {
    return this.world.pendingKits
      .filter((kit) => kit.owner === 1)
      .map((kit) => ({
        id: kit.id,
        structureTypeId: kit.structureTypeId,
        name: this.world.structureTypes.get(kit.structureTypeId)?.name ?? kit.structureTypeId,
      }));
  }

  ownPads(): Array<{ id: number; x: number; z: number }> {
    return this.world.structures
      .filter((structure) => {
        if (structure.owner !== 1 || structure.hp <= 0) {
          return false;
        }
        return this.world.structureTypes.get(structure.typeId)?.kind === 'pad';
      })
      .map((structure) => ({ id: structure.id, x: structure.x, z: structure.z }));
  }

  setSelectedPad(id: number): void {
    if (this.ownPads().some((pad) => pad.id === id)) {
      this.dropPadId = id;
      this.hud?.refresh();
    }
  }

  currentDropPadId(): number | null {
    const pads = this.ownPads();
    if (this.dropPadId !== null && pads.some((pad) => pad.id === this.dropPadId)) {
      return this.dropPadId;
    }
    return pads[0]?.id ?? null;
  }

  buyItem(itemId: string): boolean {
    const padId = this.currentDropPadId();
    if (padId === null) {
      return false;
    }
    const ok = this.sendCommand({
      kind: 'buy',
      itemId,
      padId,
      tick: this.world.tick + 1,
      issuer: 1,
    });
    if (ok) {
      this.dropPadId = padId;
    }
    return ok;
  }

  cancelOrder(orderId: number): void {
    this.sendCommand({
      kind: 'cancel',
      orderId,
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  startPlacement(kitId: number): boolean {
    const kit = this.world.pendingKits.find((item) => item.id === kitId && item.owner === 1);
    if (!kit) {
      return false;
    }
    const type = this.world.structureTypes.get(kit.structureTypeId);
    if (!type) {
      return false;
    }
    // Start where the player is looking (the nearest spot there that fits), so the building shows
    // up on screen ready to drag, not somewhere off by the pad.
    const view = this.renderView?.cameraInfo();
    const pad = this.ownPads()[0];
    const around = view ? { x: view.targetX, z: view.targetZ } : pad ? { x: pad.x + 8, z: pad.z - 8 } : { x: 0, z: 0 };
    const spot = this.nearestPlacementSpot(type, around.x, around.z) ?? around;
    this.placementState = {
      kitId,
      structureTypeId: type.id,
      name: type.name,
      x: spot.x,
      z: spot.z,
      valid: false,
      reason: null,
    };
    this.previewPlacement(spot.x, spot.z);
    this.hud?.refresh();
    return true;
  }

  /** Snaps a building's centre so its footprint lines up with the map cells. */
  private snapToCells(type: SimStructureType, x: number, z: number): { x: number; z: number } {
    const cell = this.world.map.cellSize;
    const snap = (value: number, cells: number): number => {
      const offset = cells % 2 === 0 ? 0 : cell / 2;
      return Math.round((value - offset) / cell) * cell + offset;
    };
    return { x: snap(x, type.footprint.cellsX), z: snap(z, type.footprint.cellsZ) };
  }

  /** The closest cell-aligned spot to (x, z), within a short search, where the building fits. */
  private nearestPlacementSpot(type: SimStructureType, x: number, z: number): { x: number; z: number } | null {
    const cell = this.world.map.cellSize;
    let best: { x: number; z: number } | null = null;
    let bestDistance = Number.POSITIVE_INFINITY;
    for (let ring = 0; ring <= 12; ring += 1) {
      for (let iz = -ring; iz <= ring; iz += 1) {
        for (let ix = -ring; ix <= ring; ix += 1) {
          if (Math.max(Math.abs(ix), Math.abs(iz)) !== ring) {
            continue;
          }
          const spot = this.snapToCells(type, x + ix * cell * 2, z + iz * cell * 2);
          const distance = Math.hypot(spot.x - x, spot.z - z);
          if (distance < bestDistance && placementValidity(this.world, 1, type, spot.x, spot.z).valid) {
            best = spot;
            bestDistance = distance;
          }
        }
      }
      if (best) {
        return best;
      }
    }
    return null;
  }

  /** A screen point on, or within a finger's width of, the building being placed. */
  private placementHit(clientX: number, clientY: number): boolean {
    const placement = this.placementState;
    const view = this.renderView;
    const type = placement ? this.world.structureTypes.get(placement.structureTypeId) : undefined;
    if (!placement || !view || !type) {
      return false;
    }
    const half = (Math.max(type.footprint.cellsX, type.footprint.cellsZ) * this.world.map.cellSize) / 2;
    const centre = view.worldToScreen(placement.x, placement.z);
    const edge = view.worldToScreen(placement.x + half, placement.z);
    const edge2 = view.worldToScreen(placement.x, placement.z + half);
    const radius = Math.max(
      Math.hypot(edge.x - centre.x, edge.y - centre.y),
      Math.hypot(edge2.x - centre.x, edge2.y - centre.y),
    );
    // Generous: at least a fingertip (36 px) around even a small building, and its full footprint.
    return Math.hypot(clientX - centre.x, clientY - centre.y) <= Math.max(36, radius * 1.25);
  }

  previewPlacement(x: number, z: number, lifted = false): void {
    const placement = this.placementState;
    if (!placement) {
      return;
    }
    const type = this.world.structureTypes.get(placement.structureTypeId);
    if (!type) {
      return;
    }
    const snapped = this.snapToCells(type, x, z);
    const validity = placementValidity(this.world, 1, type, snapped.x, snapped.z);
    let px = snapped.x;
    let pz = snapped.z;
    if (validity.valid && type.buildOnMetalDeposit && validity.depositId !== null) {
      const deposit = this.world.deposits.find((item) => item.id === validity.depositId);
      if (deposit) {
        px = deposit.x;
        pz = deposit.z;
      }
    }
    const changed = placement.valid !== validity.valid || placement.reason !== (validity.valid ? null : validity.reason);
    this.placementState = {
      ...placement,
      x: px,
      z: pz,
      valid: validity.valid,
      reason: validity.valid ? null : validity.reason,
    };
    this.renderView?.showPlacement(type.id, px, pz, validity.valid, lifted);
    if (changed) {
      this.hud?.refresh();
    }
  }

  confirmPlacement(): boolean {
    const placement = this.placementState;
    if (!placement || !placement.valid) {
      return false;
    }
    const ok = this.sendCommand({
      kind: 'placeKit',
      kitId: placement.kitId,
      x: placement.x,
      z: placement.z,
      tick: this.world.tick + 1,
      issuer: 1,
    });
    if (ok) {
      this.cancelPlacement();
    }
    return ok;
  }

  cancelPlacement(): void {
    this.placementState = null;
    this.renderView?.clearPlacement();
    this.hud?.refresh();
  }

  placement(): PlacementView | null {
    if (!this.placementState) {
      return null;
    }
    return { ...this.placementState };
  }

  workerActions(): WorkerActions {
    let canMine = false;
    let canAssign = false;
    let canSalvage = false;
    for (const id of this.selectedIds) {
      const unit = this.world.units.find((item) => item.id === id);
      if (!unit) {
        continue;
      }
      const type = this.world.unitTypes.get(unit.typeId);
      if (type?.workerKind === 'oreMiner') {
        canMine = true;
      }
      if (type?.workerKind === 'tug') {
        canAssign = true;
      }
      if (type && type.workerKind && type.salvageRefundPercent > 0) {
        canSalvage = true;
      }
    }
    return { canMine, canAssign, canSalvage };
  }

  mineAt(depositId: number): boolean {
    const ids = this.selectedIds.filter((id) => {
      const unit = this.world.units.find((item) => item.id === id);
      const type = unit ? this.world.unitTypes.get(unit.typeId) : undefined;
      return type?.workerKind === 'oreMiner';
    });
    if (ids.length === 0) {
      return false;
    }
    return this.sendCommand({
      kind: 'mine',
      unitIds: ids,
      depositId,
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  assignAt(stationId: number): boolean {
    const ids = this.selectedIds.filter((id) => {
      const unit = this.world.units.find((item) => item.id === id);
      const type = unit ? this.world.unitTypes.get(unit.typeId) : undefined;
      return type?.workerKind === 'tug';
    });
    if (ids.length === 0) {
      return false;
    }
    return this.sendCommand({
      kind: 'assign',
      unitIds: ids,
      stationId,
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  haulAt(depositId: number): boolean {
    const ids = this.selectedIds.filter((id) => {
      const unit = this.world.units.find((item) => item.id === id);
      const type = unit ? this.world.unitTypes.get(unit.typeId) : undefined;
      return type?.workerKind === 'tug';
    });
    if (ids.length === 0) {
      return false;
    }
    return this.sendCommand({
      kind: 'haul',
      unitIds: ids,
      depositId,
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  attackStructure(structureId: number): boolean {
    if (this.selectedIds.length === 0) {
      return false;
    }
    return this.sendCommand({
      kind: 'attack',
      unitIds: this.selectedIds,
      targetId: structureId,
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  salvageSelected(): void {
    const ids = this.selectedIds.filter((id) => {
      const unit = this.world.units.find((item) => item.id === id);
      const type = unit ? this.world.unitTypes.get(unit.typeId) : undefined;
      return type !== undefined && type.workerKind !== null && type.salvageRefundPercent > 0;
    });
    if (ids.length === 0) {
      return;
    }
    this.sendCommand({
      kind: 'salvage',
      unitIds: ids,
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  /** The deposit nearest the point within the pick radius (not the first one listed: sites sit close). */
  depositAt(x: number, z: number): { id: number; kind: 'ore' | 'metal' } | null {
    let best: { id: number; kind: 'ore' | 'metal' } | null = null;
    let bestDistance = DEPOSIT_PICK_RADIUS;
    for (const deposit of this.world.deposits) {
      const distance = Math.hypot(deposit.x - x, deposit.z - z);
      if (distance <= bestDistance) {
        best = { id: deposit.id, kind: deposit.kind };
        bestDistance = distance;
      }
    }
    return best;
  }

  structureAt(x: number, z: number): { id: number; owner: PlayerId; kind: string } | null {
    const structure = structureAtPoint(this.viewWorld(), x, z);
    if (!structure) {
      return null;
    }
    const type = this.world.structureTypes.get(structure.typeId);
    return { id: structure.id, owner: structure.owner, kind: type?.kind ?? 'pad' };
  }

  setSimSpeed(multiplier: number): void {
    this.simSpeedMultiplier = Math.min(8, Math.max(0.5, multiplier));
  }

  setCamera(info: Partial<CameraView>): void {
    this.renderView?.setCamera(info);
  }

  setEdgeScroll(enabled: boolean): void {
    this.input?.setEdgeScroll(enabled);
  }

  setQueueMode(value: boolean): void {
    this.queueModeValue = value;
    this.hud?.refresh();
  }

  queueMode(): boolean {
    return this.queueModeValue;
  }

  setAttackMoveArmed(value: boolean): void {
    this.attackMoveArmedValue = value;
    this.hud?.refresh();
  }

  attackMoveArmed(): boolean {
    return this.attackMoveArmedValue;
  }

  setLeftHanded(value: boolean): void {
    this.leftHandedValue = value;
    try {
      window.localStorage.setItem('setting.leftHanded', value ? 'true' : 'false');
    } catch {
      // Storage can be unavailable; the setting still applies for this session.
    }
    this.services?.setSetting('leftHanded', value);
    this.hud?.refresh();
  }

  setFogOn(value: boolean): void {
    this.fogValue = value;
    // The skirmish setup screen starts from this value (it overrides fogValue on Start).
    this.skirmishConfig = { ...this.skirmishConfig, fog: value };
    try {
      window.localStorage.setItem('setting.fog', value ? 'on' : 'revealed');
    } catch {
      // Storage can be unavailable; the setting still applies for this session.
    }
  }

  fogOn(): boolean {
    return this.fogValue;
  }

  leftHanded(): boolean {
    return this.leftHandedValue;
  }

  assignGroup(group: number): void {
    if (group < 1 || group > 9) {
      return;
    }
    this.controlGroups.set(group, [...this.selectedIds]);
  }

  clearGroup(group: number): void {
    this.controlGroups.delete(group);
  }

  selectGroup(group: number): void {
    const ids = this.controlGroups.get(group);
    if (ids) {
      this.setSelection(ids);
    }
  }

  centerGroup(group: number): void {
    this.selectGroup(group);
    this.centerSelection();
  }

  groupMembers(group: number): number[] {
    return [...(this.controlGroups.get(group) ?? [])];
  }

  centerSelection(): void {
    const selected = this.world.units.filter((unit) => this.selectedIds.includes(unit.id));
    if (selected.length === 0) {
      return;
    }
    const x = selected.reduce((sum, unit) => sum + unit.x, 0) / selected.length;
    const z = selected.reduce((sum, unit) => sum + unit.z, 0) / selected.length;
    this.setCamera({ targetX: x, targetZ: z });
  }

  renderStats(): RenderStats {
    if (!this.renderView) {
      return { loadedModels: [], meshCount: 0, drawCalls: 0,
        triangles: 0, frame: 0, units: 0 };
    }
    return this.renderView.stats();
  }

  freezeSim(ms: number): void {
    this.freezeSimUntil = performance.now() + Math.max(0, ms);
  }

  pauseSim(paused: boolean): void {
    this.uiPaused = paused;
    this.applyPauseState();
  }

  pressAndroidBack(): void {
    this.handleAndroidBack();
  }

  requestAutosave(): Promise<void> {
    return this.services?.requestAutosave() ?? Promise.resolve();
  }

  async latestAutosaveSlot(): Promise<string | null> {
    return (await this.services?.latestAutosave())?.slot ?? null;
  }

  listSaveSlots(): Promise<SaveSlotSummary[]> {
    return this.services?.listSaveSlots() ?? Promise.resolve([]);
  }

  lastSaveOutcome(): SaveActionResult | null {
    return this.services?.lastSaveOutcome() ?? null;
  }

  lastLoadOutcome(): LoadSlotResult | null {
    return this.services?.lastLoadOutcome() ?? null;
  }

  lastImportOutcome(): ImportSaveResult | null {
    return this.services?.lastImportOutcome() ?? null;
  }

  lastBugReport(): { fileName: string; content: string } | null {
    return this.services?.lastBugReport() ?? null;
  }

  async writeRawSave(slot: string, text: string): Promise<void> {
    await this.services?.writeRawSave(slot, text);
  }

  setStorageFullForTest(value: boolean): void {
    this.services?.setStorageFullForTest(value);
  }

  /**
   * Test-only stress scene: fills the map with `perSide` ground units for the player and twice
   * that for the enemy (standing in for two NPC teams), lined up to fight across the middle.
   * Returns how many units were added.
   */
  /** Test-only: the AI plays `player` from now on (whole-match browser playthroughs). */
  autoplayForTest(player: number, difficulty: AiDifficulty): void {
    addAi(this.world, player, difficulty);
  }

  stressSpawnForTest(perSide: number, withEnemies = true): number {
    const world = this.world;
    const ground = (faction: string) =>
      [...world.unitTypes.values()].filter((type) => type.faction === faction && !type.air && type.weapon && !type.workerKind);
    const human = ground('human');
    const alien = ground('alien');
    const half = world.map.size / 2;
    let added = 0;
    const place = (owner: number, types: typeof human, count: number, z0: number, dir: number) => {
      const columns = 16;
      for (let i = 0; i < count; i += 1) {
        const type = types[i % types.length];
        if (!type) {
          return;
        }
        const x = (-columns / 2 + (i % columns) + 0.5) * (half / 10);
        const z = z0 + dir * Math.floor(i / columns) * 5;
        if (addUnit(world, { owner, typeId: type.id, x, z, heading: dir > 0 ? Math.PI / 2 : -Math.PI / 2 })) {
          added += 1;
        }
      }
    };
    place(1, human, perSide, half * 0.12, 1);
    if (withEnemies) {
      place(2, alien, perSide, -half * 0.12, -1);
      place(2, human, perSide, -half * 0.12 - Math.ceil(perSide / 16) * 5, -1);
    }
    return added;
  }

  spawnUnitForTest(typeId: string, owner: number, x: number, z: number, heading = 0): number | null {
    return addUnit(this.world, { owner, typeId, x, z, heading })?.id ?? null;
  }

  spawnStructureForTest(typeId: string, owner: number, x: number, z: number): number | null {
    return addStructure(this.world, { owner, typeId, x, z })?.id ?? null;
  }

  raiseAlertForTest(kind: AlertKind, x: number, z: number): void {
    this.services?.raiseAlert(kind, x, z);
  }

  unlockAudio(): void {
    this.services?.unlockAudio();
  }

  private itemRole(itemId: string): string | undefined {
    const unit = this.unitRows.find((row) => row.id === itemId) as { roleLabel?: string } | undefined;
    const structure = this.world.structureTypes.get(itemId) as { roleLabel?: string } | undefined;
    return unit?.roleLabel ?? structure?.roleLabel;
  }

  private itemName(itemId: string): string {
    // Units only carry their id on `SimUnitType`, so the display name comes from
    // the raw data sheet. Structure types carry their own name. The previous
    // implementation used `unitTypes.get(id)?.id`, which returned the raw id
    // (e.g. `unit.human.scout`) for any unit entry, so the queue row showed the
    // internal id instead of the friendly "Scout".
    return (
      this.unitRows.find((row) => row.id === itemId)?.name ??
      this.world.structureTypes.get(itemId)?.name ??
      itemId
    );
  }

  private factionFor(player: PlayerId): 'human' | 'alien' {
    return (
      this.world.factions.find((entry) => entry.player === player)?.faction ??
      (player === 1 ? 'human' : 'alien')
    );
  }

  private sideStats(player: PlayerId) {
    return this.world.resources.find((stats) => stats.player === player);
  }

  private newSkirmish(): WorldState {
    // A restart replays the running match's setup (also after loading its save); a new start
    // takes the setup screen's.
    const setup =
      !this.freshStart && this.matchSetup
        ? this.matchSetup
        : { config: this.skirmishConfig, mapId: this.mapIdValue, fog: this.fogValue, ai: this.aiValue };
    this.matchSetup = { config: { ...setup.config, opponents: setup.config.opponents.map((o) => ({ ...o })) }, mapId: setup.mapId, fog: setup.fog, ai: setup.ai };
    const config = setup.config;
    // One side per start: a two-player map takes one AI (the setup screen offers no more).
    const mapRow = this.mapRows.find((row) => row.id === setup.mapId) ?? this.mapRows[0];
    const seats = Math.max(1, (mapRow?.starts.length ?? 3) - 1);
    const specs = [
      { player: 1, faction: config.faction, controller: 'human' as const },
      ...config.opponents.slice(0, seats).map((opponent, index) => ({
        player: index + 2,
        faction: opponent.faction,
        controller: 'ai' as const,
        difficulty: opponent.difficulty,
        personality: opponent.personality,
      })),
    ];
    // A fresh seed every match (the first after a launch too), so no two starts play out alike.
    const world = createSkirmishWorld(this.simData, this.matchSeed(), specs, {
      fog: setup.fog,
      mapId: setup.mapId,
      resources: config.resources,
      force: config.force,
    });
    if (!setup.ai) {
      world.aiStates = [];
    }
    this.dropPadId = null;
    this.placementState = null;
    return world;
  }

  private newMission(id: string): WorldState {
    const row = MISSIONS.find((mission) => mission.id === id);
    if (!row) {
      return this.newSkirmish();
    }
    // A restart or retry of the mission being played keeps its difficulty (a loaded save's may
    // differ from the campaign's current one); a fresh pick uses the campaign's.
    const current = this.world.mission?.def.id === id && !this.freshStart ? this.world.mission : null;
    const difficulty = current ? (current.def.difficulty ?? 'normal') : this.difficultyFor(row);
    // The fog toggle is a skirmish option: campaign missions are always played under fog.
    const world = buildMissionWorld(this.simData, row, this.missionSeed(), { fog: true, difficulty });
    if (!this.aiValue) {
      world.aiStates = [];
    }
    this.dropPadId = null;
    this.placementState = null;
    return world;
  }

  // A fresh world seed for every mission attempt (start, retry, next), so the computer opponents and
  // the dice play out differently each time. The app may use the clock; the sim only sees the seed,
  // which the world (and so every save) keeps.
  private missionSeed(): number {
    return this.matchSeed();
  }

  private matchSeed(): number {
    this.missionAttempts += 1;
    const mixed = Math.imul((Date.now() % 0x7fffffff) ^ Math.imul(this.missionAttempts, 0x9e3779b1), 0x85ebca6b) >>> 0;
    return (mixed % 0x7ffffffe) + 1;
  }

  /** Training is the same for everyone; the story campaigns follow the chosen difficulty. */
  private difficultyFor(row: MissionRow): CampaignDifficulty {
    return row.campaign === 'training' ? 'normal' : this.progress.difficulty;
  }

  private missionList(): MissionListItem[] {
    if (!this.campaignValue) {
      return [];
    }
    const missions = missionsOf(this.campaignValue);
    return missions.map((mission) => ({
      id: mission.id,
      title: mission.title,
      order: mission.order,
      status: missionStatus(this.progress, missions, mission.id),
      // Training is the same on every difficulty, so it shows none.
      bestDifficulty: mission.campaign === 'training' ? undefined : this.progress.completed[mission.id]?.bestDifficulty,
      fullGame: this.lockedByPurchase({ kind: 'mission', campaign: mission.campaign, order: mission.order }),
      medal: medalFor(this.progress.completed[mission.id], mission) ?? undefined,
    }));
  }

  /** True when the item is part of the full game and the player has not unlocked it. */
  private lockedByPurchase(item: ContentRef): boolean {
    return needsFullGame(item, this.purchases.isUnlocked());
  }

  private chooseMission(id: string): boolean {
    const mission = MISSIONS.find((item) => item.id === id);
    if (!mission) {
      return false;
    }
    const status = missionStatus(this.progress, missionsOf(mission.campaign), id);
    if (status === 'locked' || this.lockedByPurchase({ kind: 'mission', campaign: mission.campaign, order: mission.order })) {
      return false;
    }
    this.selectedMissionId = id;
    this.mode = { kind: 'mission', id };
    this.freshStart = true;
    return true;
  }

  private chooseNextMission(): boolean {
    const current = MISSIONS.find((item) => item.id === this.selectedMissionId);
    const next = current ? nextMission(current) : null;
    return next ? this.chooseMission(next.id) : false;
  }

  private briefing(): BriefingView | null {
    const mission = MISSIONS.find((item) => item.id === this.selectedMissionId);
    const map = mission ? this.mapRows.find((row) => row.id === mission.mapId) : undefined;
    if (!mission || !map) {
      return null;
    }
    return {
      title: mission.title,
      text: mission.briefing,
      objectives: mission.objectives.map((o) => ({ text: o.text, kind: o.kind })),
      difficulty: mission.campaign === 'training' ? undefined : this.difficultyFor(mission),
      map: {
        size: map.size,
        cellSize: map.cellSize,
        // The ground every attempt at this mission is played on.
        seed: MISSION_MAP_SEED,
        starts: map.starts,
        deposits: map.deposits,
        features: map.features ?? null,
      },
    };
  }

  private objectives(): ObjectiveView[] {
    return (this.world.mission?.objectives ?? []).map((o) => ({ ...o }));
  }

  private resultView(): ResultView {
    const mission = this.world.mission;
    if (!mission) {
      return {
        mission: false,
        won: false,
        title: null,
        reason: null,
        hasNext: false,
        campaignComplete: false,
        epilogue: null,
        skirmishRecord: this.lastSkirmishOutcome,
      };
    }
    const row = MISSIONS.find((item) => item.id === mission.def.id);
    const won = this.world.result?.winner === mission.humanSide;
    const next = row ? nextMission(row) : null;
    const hasNext = next !== null;
    const alien = row?.sides.find((side) => side.player === mission.humanSide)?.faction === 'alien';
    const campaignComplete = won && !hasNext && row !== undefined && row.campaign !== 'training';
    // A mission with no base for the player (a few tanks) is lost with its forces, not a base.
    const hadBase = row?.structures.some((item) => item.side === mission.humanSide) ?? true;
    const reasons: Record<string, string> = {
      timeout: 'Time ran out.',
      defeated: hadBase ? 'Your base was lost.' : 'Your forces were destroyed.',
      padLost: alien ? 'Your Landing Ring was destroyed.' : 'Your landing pad was destroyed.',
      colonyLost: 'A colony fell.',
      bossEscaped: 'Your target escaped through the pass.',
      columnEscaped: 'The tank column got through the pass.',
      convoyEscaped: 'The convoy escaped.',
      convoyLost: 'A Bulwark was lost.',
      radarLost: 'The Watchman radar was destroyed.',
      vipLost: 'The supply hauler was destroyed.',
      nestFound: 'They found your nest.',
      ferriersLost: 'The laden Ferriers were lost.',
      spotterLost: 'Your Seer was destroyed.',
    };
    return {
      mission: true,
      won,
      title: row?.title ?? null,
      reason: mission.failReason ? (reasons[mission.failReason] ?? 'The mission failed.') : null,
      hasNext,
      nextNeedsFullGame: next !== null && this.lockedByPurchase({ kind: 'mission', campaign: next.campaign, order: next.order }),
      campaignComplete,
      epilogue: campaignComplete ? (row?.epilogue ?? null) : null,
      cutscene: won && row ? cutsceneFor(row.campaign, row.order) : null,
      // Optional closing line of a won mission (missions may not have one).
      debrief: won ? debriefOf(row) : null,
      difficulty: row?.campaign === 'training' ? undefined : (mission.def.difficulty ?? 'normal'),
      medal: won ? (this.lastMedal?.medal ?? (row ? medalFor(this.progress.completed[row.id], row) : null)) : null,
      newMedal: won && (this.lastMedal?.isNew ?? false),
      parSec: row ? parTimeSec(row) : undefined,
    };
  }

  private recordMissionResult(): void {
    const mission = this.world.mission;
    if (!mission || !this.world.result || this.resultRecorded) {
      return;
    }
    this.resultRecorded = true;
    if (this.world.result.winner === mission.humanSide) {
      const row = MISSIONS.find((item) => item.id === mission.def.id);
      const before = row ? medalFor(this.progress.completed[mission.def.id], row) : null;
      this.progress = recordWin(this.progress, mission.def.id, this.world.tick / SIM_TICK_HZ, mission.def.difficulty ?? 'normal');
      const after = row ? medalFor(this.progress.completed[mission.def.id], row) : null;
      this.lastMedal = { medal: after, isNew: betterMedal(after, before) };
      this.persistProgress();
    }
  }

  /** A saved match of full-game content (a locked mission or map) while the game is not unlocked. */
  private saveNeedsFullGame(world: WorldState, skirmish: unknown): boolean {
    const missionId = world.mission?.def.id;
    if (missionId) {
      const row = MISSIONS.find((item) => item.id === missionId);
      return row !== undefined && this.lockedByPurchase({ kind: 'mission', campaign: row.campaign, order: row.order });
    }
    const mapId = parseSkirmishSetup(skirmish)?.mapId;
    return mapId !== undefined && this.lockedByPurchase({ kind: 'skirmishMap', mapId });
  }

  /** Back to a clean slate between matches: no groups, armed orders or finish left from the last one. */
  private resetMatchState(): void {
    this.controlGroups.clear();
    this.queueModeValue = false;
    this.selectModeValue = false;
    this.attackMoveArmedValue = false;
    this.patrolArmedValue = false;
    this.finale = null;
    this.finalePlayed = false;
    this.lastKill = null;
    this.lastMedal = null;
    this.lastSkirmishOutcome = null;
  }

  /** The skirmish map being played (the setup's, else the default first map). */
  private skirmishMapId(): string | undefined {
    return this.matchSetup?.mapId ?? this.mapRows[0]?.id;
  }

  /** The record of one skirmish map on this device (null before the first match there). */
  skirmishRecord(mapId: string): SkirmishMapRecord | null {
    return this.skirmishRecords?.maps[mapId] ?? null;
  }

  /** A finished skirmish against the computer counts toward its map's record, once. */
  private recordSkirmishResult(): void {
    const result = this.world.result;
    if (this.world.mission || !result || this.resultRecorded) {
      return;
    }
    this.resultRecorded = true;
    const mapId = this.skirmishMapId();
    // A match with the computer switched off (a test setup) or loaded without its setup is not a record.
    if (!mapId || !this.matchSetup?.ai || !this.skirmishRecords) {
      return;
    }
    const step = recordSkirmish(this.skirmishRecords, mapId, result.winner === 1, this.world.tick / SIM_TICK_HZ);
    this.skirmishRecords = step.records;
    this.lastSkirmishOutcome = step.outcome;
    void saveRecords(this.kv, step.records).catch((error: unknown) => {
      pushLog('error', `Skirmish records not saved: ${error instanceof Error ? error.message : String(error)}`);
    });
  }

  /**
   * Starts the slow-motion finish when a match ends with the battlefield on screen: the sim runs at
   * a third of its speed and the camera eases onto the final kill, then the results come up.
   * False when it has played already (or there is nothing to show it on).
   */
  private beginFinale(): boolean {
    if (this.finalePlayed || !this.matchActive || !this.renderView || this.paused || !this.world.result) {
      return false;
    }
    this.finalePlayed = true;
    const kill = this.lastKill;
    const focus = kill && this.world.tick - kill.tick <= FINAL_KILL_TICKS ? { x: kill.x, z: kill.z } : null;
    this.finale = { until: performance.now() + FINALE_MS, focus };
    return true;
  }

  /** One frame of the finish: ease the camera; at the end, on to the results. */
  private stepFinale(now: number, elapsed: number): void {
    const finale = this.finale;
    if (!finale) {
      return;
    }
    if (now >= finale.until) {
      this.finale = null;
      this.go('results');
      return;
    }
    if (finale.focus && this.renderView) {
      const camera = this.renderView.getCamera();
      const k = 1 - Math.exp(-elapsed / FINALE_CAMERA_MS);
      this.setCamera({
        targetX: camera.targetX + (finale.focus.x - camera.targetX) * k,
        targetZ: camera.targetZ + (finale.focus.z - camera.targetZ) * k,
      });
    }
  }

  /**
   * After a sim step: structures that fell this tick thump the phone (yours heavy, the enemy's
   * firm), and the newest kill is remembered for the slow-motion finish. No allocation unless
   * something fell.
   */
  private noticeKills(before: WorldState, after: WorldState): void {
    const freshRubble = RUBBLE_TTL_SEC - 1.5 * SIM_DT;
    for (const rubble of after.rubble) {
      if (rubble.ttl < freshRubble) {
        continue;
      }
      this.lastKill = { x: rubble.x, z: rubble.z, tick: after.tick };
      const fallen = before.structures.find((structure) => structure.x === rubble.x && structure.z === rubble.z);
      if (fallen) {
        this.services?.feel(fallen.owner === 1 ? 'ownStructureLost' : 'enemyStructureDestroyed');
      }
    }
    if (this.lastKill?.tick === after.tick) {
      return;
    }
    const freshWreck = WRECK_TTL_SEC - 1.5 * SIM_DT;
    for (const wreck of after.wrecks) {
      if (wreck.ttl >= freshWreck) {
        this.lastKill = { x: wreck.x, z: wreck.z, tick: after.tick };
      }
    }
  }

  private startSkirmish(): void {
    this.resetMatchState();
    this.resultRecorded = false;
    this.cutsceneShown = false;
    this.world = this.mode.kind === 'mission' ? this.newMission(this.mode.id) : this.newSkirmish();
    this.freshStart = false;
    this.pendingCommands = [];
    this.selectedIds = [];
    this.fixed.reset();
    this.lastFreeze = null;
    this.renderView?.clearPlacement();
    this.matchActive = true;
    this.services?.resetAlerts(this.world);
    this.services?.setMatchActive(true);
    this.services?.beginMatch();
    const what = this.world.mission ? `mission ${this.world.mission.def.id} (${this.world.mission.def.difficulty ?? 'normal'})` : `skirmish on ${this.skirmishMapId() ?? 'default map'}`;
    pushLog('info', `Match start: ${what}, seed ${this.world.seed}`);
  }

  private loadWorld(world: WorldState, startMatch: boolean, skirmish?: unknown): void {
    this.resetMatchState();
    this.world = world;
    // A save remembers whether it was a mission, so Retry, Next and progress work after loading.
    this.mode = world.mission ? { kind: 'mission', id: world.mission.def.id } : { kind: 'skirmish' };
    // Restart replays the loaded match: a mission keeps its own difficulty, a skirmish the setup
    // its save carries (a skirmish saved before setups were kept can't be restarted).
    this.freshStart = false;
    this.matchSetup = world.mission ? null : parseSkirmishSetup(skirmish);
    if (world.mission) {
      this.selectedMissionId = world.mission.def.id;
      this.campaignValue = MISSIONS.find((item) => item.id === world.mission?.def.id)?.campaign ?? this.campaignValue;
    }
    this.resultRecorded = world.result !== null;
    this.pendingCommands = [];
    this.selectedIds = [];
    this.fixed.reset();
    this.lastFreeze = null;
    this.dropPadId = null;
    this.placementState = null;
    this.renderView?.clearPlacement();
    this.services?.resetAlerts(world);
    if (startMatch) {
      this.matchActive = true;
      this.router.start('inGame');
      this.services?.setMatchActive(true);
    } else {
      this.hud?.refresh();
    }
  }

  private stopSelected(): void {
    if (this.selectedIds.length === 0) {
      return;
    }
    this.sendCommand({
      kind: 'stop',
      unitIds: [...this.selectedIds],
      tick: this.world.tick + 1,
      issuer: 1,
    });
  }

  /**
   * Title screen background: a separate demo skirmish drawn by its own renderer. Arcadian raids
   * keep rolling in on a Terran pad and its defenders (see titleBattle.ts), and the camera drifts
   * slowly along the fight line, keeping the action to the right of the menu column. It only runs
   * while the title is the top screen and is skipped on the low quality level.
   */
  private attachTitleBackdrop(canvas: HTMLCanvasElement): Promise<() => void> {
    const settings = this.services?.settings();
    if (settings?.graphicsQuality === 'low') {
      return Promise.resolve(() => undefined);
    }
    return Promise.all([import('./render/renderer'), import('./titleBattle')]).then(
      ([mod, scene]) => {
        const world = createSkirmishWorld(
          this.simData,
          7,
          [
            { player: 1, faction: 'human', controller: 'human' },
            { player: 2, faction: 'alien', controller: 'ai', difficulty: 'normal' },
          ],
          { fog: false, mapId: this.mapIdValue, resources: 'normal', force: 'padForce' },
        );
        const battle = new scene.TitleBattle(world);
        const { x: padX, z: padZ, approach } = battle.focus;
        const baseYaw = Math.atan2(-Math.sin(approach), Math.cos(approach));
        // The sun sits beyond the fight and off to screen-right, low in the sky.
        const sunOffset: [number, number, number] = [
          Math.sin(baseYaw) * 52 - Math.cos(baseYaw) * 58,
          21,
          Math.cos(baseYaw) * 52 + Math.sin(baseYaw) * 58,
        ];
        const view = new mod.RenderView(canvas, this.registry, battle.current(), { ...TITLE_MOOD, sunOffset });
        // Low and side-on, so the hills behind the fight show; no health bars on scenery.
        view.setShotPitch(TITLE_PITCH);
        view.setHealthBarsHidden(true);
        // The canvas stays invisible (CSS) until the models are in, then fades up; the gradient
        // behind it shows meanwhile, never the grey placeholder tanks.
        void view.whenReady().then(() => {
          canvas.classList.add('ready');
        });
        // The middle of the fight: a little past the defenders' line, toward the raiders.
        const fightX = padX + Math.cos(approach) * TITLE_FIGHT_REACH;
        const fightZ = padZ + Math.sin(approach) * TITLE_FIGHT_REACH;
        const started = performance.now();
        let last = started;
        let raf = 0;
        let disposed = false;
        const frame = (now: number): void => {
          raf = 0;
          if (disposed) {
            return;
          }
          const dt = (now - last) / 1000;
          last = now;
          if (this.router.current() === 'title' && document.visibilityState === 'visible') {
            const t = (now - started) / 1000;
            // Side-on to the raid line, swaying slowly so both sides and the pad stay in shot.
            const sway = Math.sin(t * 0.045) * 0.45;
            const yaw = baseYaw + sway;
            // The camera's screen-left, in world x/z (the camera looks along (sin yaw, cos yaw)).
            const leftX = Math.cos(yaw);
            const leftZ = -Math.sin(yaw);
            const alpha = battle.advance(dt);
            view.setCamera({
              targetX: fightX + leftX * TITLE_SIDE_OFFSET,
              targetZ: fightZ + leftZ * TITLE_SIDE_OFFSET,
              distance: TITLE_DISTANCE,
              yaw,
            });
            view.render(alpha, battle.current());
          }
          raf = window.requestAnimationFrame(frame);
        };
        raf = window.requestAnimationFrame(frame);
        return () => {
          disposed = true;
          if (raf !== 0) {
            window.cancelAnimationFrame(raf);
          }
          view.dispose();
          view.releaseContext();
        };
      },
      () => () => undefined,
    );
  }

  private attachRenderer(canvas: HTMLCanvasElement): Promise<RendererHandle> {
    return import('./render/renderer').then(
      (mod) => {
        const view = new mod.RenderView(canvas, this.registry, this.world);
        this.renderView = view;
        this.input = new InputController({
          canvas,
          renderView: view,
          getWorld: () => this.world,
          getSelection: () => this.selectedIds,
          setSelection: (ids) => {
            this.setSelection(ids);
          },
          sendCommand: (command) => this.sendCommand(command),
          getQueueMode: () => this.queueModeValue,
          isSelectMode: () => this.selectModeValue,
          getAttackMoveArmed: () => this.attackMoveArmedValue,
          getPatrolArmed: () => this.patrolArmedValue,
          clearPatrol: () => {
            this.patrolArmedValue = false;
          },
          clearAttackMove: () => {
            this.attackMoveArmedValue = false;
          },
          setAttackMoveArmed: (value) => {
            this.attackMoveArmedValue = value;
          },
          assignGroup: (group) => {
            this.assignGroup(group);
          },
          selectGroup: (group) => {
            this.selectGroup(group);
          },
          centerGroup: (group) => {
            this.centerGroup(group);
          },
          jumpToLatestAlert: () => {
            const latest = this.alerts().at(-1);
            if (latest) {
              this.setCamera({ targetX: latest.x, targetZ: latest.z });
            }
          },
          getDepositAt: (x, z) => this.depositAt(x, z),
          getStructureAt: (x, z) => this.structureAt(x, z),
          onMineOrder: (depositId) => this.mineAt(depositId),
          onAssignOrder: (stationId) => this.assignAt(stationId),
          onHaulOrder: (depositId) => this.haulAt(depositId),
          onAttackStructure: (structureId) => this.attackStructure(structureId),
          onOwnStructureTap: (structure) => this.hud?.openForStructure?.(structure) ?? false,
          onEmptyTap: () => {
            this.hud?.closeDrawers?.();
          },
          setSelectMode: (value) => {
            this.selectModeValue = value;
          },
          isPlacementActive: () => this.placementState !== null,
          previewPlacement: (x, z, lifted) => {
            this.previewPlacement(x, z, lifted);
          },
          placementCentre: () => (this.placementState ? { x: this.placementState.x, z: this.placementState.z } : null),
          placementHit: (clientX, clientY) => this.placementHit(clientX, clientY),
          confirmPlacement: () => {
            const ok = this.confirmPlacement();
            this.hud?.refresh();
            return ok;
          },
          cancelPlacement: () => {
            this.cancelPlacement();
          },
        });
        if (this.services) {
          this.applySettings(this.services.settings());
          this.services.setMusic(this.factionFor(1), false);
          view.setFeedback(this.services.renderFeedback((ms) => {
            this.freezeSim(ms);
          }));
        }
        // Hold the match (sim and drawing) until the models are in, so no placeholder boxes show.
        const ready = view.whenReady().then(() => {
          if (this.renderView === view) {
            this.startLoop();
          }
        });
        return {
          error: null,
          ready,
          dispose: (): void => {
            if (this.renderView === view) {
              this.stopLoop();
              this.input?.dispose();
              this.input = null;
              view.dispose();
              this.renderView = null;
            }
          },
        };
      },
      () => ({
        error: '3D rendering is unavailable on this device.',
        dispose: (): void => undefined,
      }),
    );
  }

  private readonly onKeyDown = (event: KeyboardEvent): void => {
    // Not during the brief loading screen: going back from there would leave a ghost match.
    if (event.key === 'Escape' && this.router.current() !== 'loading') {
      this.router.back();
    }
  };

  private installAudioUnlock(): void {
    const unlock = (): void => {
      this.services?.unlockAudio();
      // Keep listening until the browser actually lets the audio run.
      if (this.services && !this.services.audioStatus().running) {
        return;
      }
      window.removeEventListener('pointerdown', unlock);
      window.removeEventListener('touchstart', unlock);
      window.removeEventListener('keydown', unlock);
    };
    window.addEventListener('pointerdown', unlock);
    window.addEventListener('touchstart', unlock);
    window.addEventListener('keydown', unlock);
  }

  private pauseLifecycle(): void {
    this.lifecyclePauseScreen = this.router.current();
    this.lifecyclePaused = true;
    this.applyPauseState();
  }

  private resumeLifecycle(): void {
    const before = this.lifecyclePauseScreen;
    this.lifecyclePaused = false;
    this.lifecyclePauseScreen = null;
    // Coming back to a running match opens the pause card first, so the battle doesn't restart
    // under the player's thumb before they have looked at the screen.
    if (before === 'inGame' && this.matchActive && !this.world.result && this.router.current() === 'inGame') {
      this.go('pause');
    }
    this.applyPauseState();
  }

  /** Android Back: in a match it opens the pause card (Back again resumes); on the title screen it leaves the app. */
  private handleAndroidBack(): void {
    // The opening film is playing: Back skips it, like its Skip button.
    const skipFilm = document.querySelector<HTMLButtonElement>('.intro-film-skip');
    if (skipFilm) {
      skipFilm.click();
      return;
    }
    if (this.router.current() === 'loading') {
      return;
    }
    if (this.router.current() === 'title') {
      if (Capacitor.isNativePlatform()) {
        void CapacitorApp.exitApp();
      }
      return;
    }
    this.router.back();
  }

  private applyPauseState(): void {
    const next = this.uiPaused || this.lifecyclePaused;
    if (next === this.paused) {
      return;
    }
    this.paused = next;
    if (next) {
      this.watchdog.setSuspended(true);
      this.stopLoop();
    } else {
      this.watchdog.setSuspended(false);
      this.startLoop();
    }
  }

  private applySettings(settings: SettingsState): void {
    document.documentElement.dataset.textSize = settings.textSize;
    document.documentElement.classList.toggle('text-large', settings.textSize === 'large');
    document.documentElement.classList.toggle('quality-low', settings.graphicsQuality === 'low');
    this.leftHandedValue = settings.leftHanded;
    this.input?.setEdgeScroll(settings.edgeScroll);
    this.renderView?.setQualityPreference(settings.graphicsQuality);
    this.renderView?.setHealthBarsMode(settings.healthBars);
    this.renderView?.setColorBlindMode(settings.colourBlind);
    this.fpsMeter.setEnabled(settings.showFps);
    this.renderView?.getCamera().setSensitivity(settings.cameraSensitivity);
    this.hud?.refresh();
  }

  private startLoop(): void {
    if (this.raf !== 0 || !this.renderView || this.paused) {
      return;
    }
    this.lastFrame = performance.now();
    this.watchdog.beat('sim');
    this.watchdog.beat('render');
    this.checkTimer = window.setInterval(() => {
      this.watchdog.check();
    }, 250);
    this.raf = window.requestAnimationFrame(this.frame);
  }

  private stopLoop(): void {
    if (this.raf !== 0) {
      window.cancelAnimationFrame(this.raf);
      this.raf = 0;
    }
    if (this.checkTimer !== 0) {
      window.clearInterval(this.checkTimer);
      this.checkTimer = 0;
    }
  }

  private readonly frame = (now: number): void => {
    this.raf = 0;
    if (this.paused || !this.renderView) {
      return;
    }

    this.watchdog.beat('render');

    const elapsed = now - this.lastFrame;
    this.lastFrame = now;
    const frozen = now < this.freezeSimUntil;
    let alpha = 0;

    if (!frozen) {
      const speed = this.finale ? FINALE_SPEED : this.simSpeedMultiplier;
      const result = this.fixed.advance(elapsed * speed);
      alpha = result.alpha;
      if (result.steps > 0) {
        this.watchdog.beat('sim');
      }
    }

    this.input?.update(elapsed);
    this.stepFinale(now, elapsed);
    if (!this.renderView) {
      return;
    }
    this.pruneSelection();
    this.watchdog.check();
    this.services?.observe(this.world);
    this.renderView.setSelection(this.selectedIds);
    const vision = this.world.vision.find((item) => item.player === 1);
    this.renderView.setPerception(
      this.world.fogEnabled && vision
        ? { cells: vision.cells, cols: this.world.map.cols, rows: this.world.map.rows }
        : null,
      vision?.contacts ?? [],
    );
    this.renderView.setObjectiveMarkers(missionMarkers(this.world.mission));
    this.renderView.render(alpha, this.viewWorld());
    this.fpsMeter.frame(now, () => {
      const stats = this.renderView?.stats();
      return stats ? `${this.world.units.length} units · ${stats.drawCalls} draws · ${Math.round(stats.triangles / 1000)}k tris` : '';
    });
    this.raf = window.requestAnimationFrame(this.frame);
  };

  private pruneSelection(): void {
    this.selectedIds = this.selectedIds.filter((id) =>
      this.world.units.some((unit) => unit.id === id && unit.owner === 1),
    );
  }

  private stepSimulation(): void {
    const nextTick = this.world.tick + 1;
    const due = this.pendingCommands.filter((command) => command.tick === nextTick);
    const before = this.world;
    this.world = stepWithAi(this.world, due);
    this.pendingCommands = this.pendingCommands.filter((command) => command.tick > nextTick);
    this.pruneSelection();
    this.noticeKills(before, this.world);
    if (!before.result && this.world.result) {
      const winner = this.world.mission ? this.world.mission.humanSide : 1;
      if (this.world.result.winner === winner) {
        this.services?.feel('success');
      }
    }
    this.recordMissionResult();
    this.recordSkirmishResult();
    if (this.placementState && !this.world.pendingKits.some((kit) => kit.id === this.placementState?.kitId)) {
      this.placementState = null;
      this.renderView?.clearPlacement();
    }
  }
}

export function createApp(root: HTMLElement): App {
  return new App(root);
}

/** A mission's optional `debrief` line, read defensively (older data has none). */
function debriefOf(row: unknown): string | null {
  const value = (row as { debrief?: unknown } | undefined)?.debrief;
  return typeof value === 'string' && value.trim() !== '' ? value : null;
}
