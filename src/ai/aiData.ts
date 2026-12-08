import type { AiDifficulty } from '../sim/types';

// Difficulty data. Every value is a placeholder until Stage 0. No difficulty gets a resource bonus.
export interface AiDifficultyData {
  strategicEveryTicks: number;
  attackThresholdValue: number;
  reserveOre: number;
  minersWanted: number;
  focusFire: boolean;
  retreatLossFraction: number;
  fightersPerTurret: number;
  /** Researches new units and towers (one at a time, like the player). */
  research: boolean;
  maxStations: number;
  defends: boolean;
  // Air: build an air base once the army has this many fighting units (0 = never use aircraft).
  airBaseAfterFighters: number;
  // Aircraft launch together once this many are parked and ready.
  airStrikeSize: number;
  /** The air-base threshold in missions (they were scripted round these, so they keep them). */
  missionAirBaseAfterFighters: number;
  // The rest only applies in skirmish: missions are scripted round the plain behaviour above.
  /** Research starts once the army has this many fighting units (ore is saved up for it). */
  researchAfterFighters: number;
  /** The research nodes this level ever takes, in its default order (names without the faction). */
  researchOrder: readonly string[];
  /** 0 = buys an even mix whatever it sees; 1 = fully answers the enemy units it has seen. */
  counterWeight: number;
  /** Units in the miner-raiding squad (the scout, then hover tanks); 0 = never raids. */
  raidSize: number;
  /** Seconds between raids. */
  raidEverySec: number;
  /** No main attack before this match time, s (gives the player room to set up). */
  firstAttackSec: number;
  /**
   * Skirmish attack threshold (army value) at the start; it grows with match time
   * (SKIRMISH_WAVE_GROWTH), so early waves are probes and later ones real pushes.
   */
  skirmishAttackValue: number;
  /** Earliest match time for a second landing pad by a far ore field, s (0 = never expands). */
  expandAfterSec: number;
  maxPads: number;
  /** Miners wanted in skirmish (the fields there are bigger than most missions'). */
  skirmishMiners: number;
  /** Extra miners wanted for each pad past the first. */
  minersPerExtraPad: number;
  /** Buys fire-rate and armour upgrades with spare metal. */
  upgrades: boolean;
  /** Pulls an attack back when it meets a clearly stronger force, not only after heavy losses. */
  smartRetreat: boolean;
  /** Sends badly damaged units home (to a repair unit when it has one). */
  woundedRetreat: boolean;
  /** Repair units kept with the army once Field Repair is done. */
  repairers: number;
}

export const AI_DATA: Record<AiDifficulty, AiDifficultyData> = {
  easy: {
    strategicEveryTicks: 100,
    attackThresholdValue: 1500,
    reserveOre: 0,
    minersWanted: 1,
    focusFire: false,
    retreatLossFraction: 0.6,
    fightersPerTurret: 99,
    research: false,
    maxStations: 1,
    defends: false,
    airBaseAfterFighters: 0,
    airStrikeSize: 2,
    missionAirBaseAfterFighters: 0,
    researchAfterFighters: 6,
    researchOrder: ['hover_drive', 'missiles', 'heavy_armor'],
    counterWeight: 0,
    raidSize: 0,
    raidEverySec: 0,
    firstAttackSec: 270,
    skirmishAttackValue: 450,
    expandAfterSec: 0,
    maxPads: 1,
    skirmishMiners: 2,
    minersPerExtraPad: 0,
    upgrades: false,
    smartRetreat: false,
    woundedRetreat: false,
    repairers: 0,
  },
  normal: {
    strategicEveryTicks: 40,
    attackThresholdValue: 700,
    reserveOre: 40,
    minersWanted: 2,
    focusFire: true,
    retreatLossFraction: 0.6,
    fightersPerTurret: 5,
    research: true,
    maxStations: 2,
    defends: true,
    airBaseAfterFighters: 5,
    airStrikeSize: 2,
    missionAirBaseAfterFighters: 8,
    researchAfterFighters: 4,
    researchOrder: ['hover_drive', 'missiles', 'heavy_armor', 'sensors', 'aviation', 'heavy_ordnance', 'field_repair', 'fortifications'],
    counterWeight: 0.6,
    raidSize: 1,
    raidEverySec: 90,
    firstAttackSec: 120,
    skirmishAttackValue: 650,
    expandAfterSec: 420,
    maxPads: 2,
    skirmishMiners: 3,
    minersPerExtraPad: 1,
    upgrades: false,
    smartRetreat: true,
    woundedRetreat: true,
    repairers: 1,
  },
  hard: {
    strategicEveryTicks: 30,
    // Hard waits for a bigger first wave than Normal (and Normal's earlier, smaller attack breaks
    // on it), then rolls on: with 800 it traded evenly and Normal won as often as Hard.
    attackThresholdValue: 1000,
    reserveOre: 60,
    // A third miner costs the early army more than it earns back before the first fights: with
    // three, Hard lost every soak match to Normal.
    minersWanted: 2,
    focusFire: true,
    retreatLossFraction: 0.7,
    fightersPerTurret: 4,
    research: true,
    maxStations: 2,
    defends: true,
    airBaseAfterFighters: 4,
    airStrikeSize: 2,
    missionAirBaseAfterFighters: 6,
    researchAfterFighters: 3,
    researchOrder: ['missiles', 'heavy_armor', 'heavy_ordnance', 'sensors', 'aviation', 'hover_drive', 'field_repair', 'fortifications'],
    counterWeight: 1,
    raidSize: 3,
    raidEverySec: 60,
    firstAttackSec: 100,
    skirmishAttackValue: 700,
    expandAfterSec: 300,
    maxPads: 3,
    skirmishMiners: 4,
    minersPerExtraPad: 2,
    upgrades: true,
    smartRetreat: true,
    woundedRetreat: true,
    repairers: 2,
  },
};

/** How much of each kind of unit an army wants before it has seen anything (index: UnitClass). */
export const BASE_MIX: Readonly<Record<string, number>> = {
  light: 3,
  hover: 1.5,
  missile: 1,
  heavy: 1.5,
  artillery: 0.8,
};

/** How much of the mix is aircraft once an airfield has room (before counters). */
export const AIR_MIX = 1.5;
/** Artillery joins the mix once the army has this many fighting units in front of it. */
export const ARTILLERY_AFTER_FIGHTERS = 4;

/** Skirmish waves grow by this fraction of their first size per minute of match time... */
export const SKIRMISH_WAVE_GROWTH = 0.12;
/** ...up to this multiple of it. */
export const SKIRMISH_WAVE_MAX = 1.8;

/** A skirmish side whose ore income has stopped this long throws its army in (no stalemates), s. */
export const STALLED_INCOME_SEC = 75;

/** How long a retreated army waits at home before it attacks again, s. */
export const REGROUP_SEC = 25;
/** Enemy strength near an attack, as a multiple of its own, that makes it pull back (smart retreat). */
export const OUTMATCHED_RATIO = 1.4;
/** Raiders head home below this fraction of their hit points. */
export const RAID_RETREAT_HP = 0.45;
/** Artillery stops this far short of the target, m. */
export const ARTILLERY_STANDOFF = 16;

// The order the computer researches in (node names without the faction): the units it fights with
// first, then towers, sensors and air.
export const AI_RESEARCH_ORDER = [
  'missiles',
  'heavy_armor',
  'fortifications',
  'hover_drive',
  'heavy_ordnance',
  'sensors',
  'field_repair',
  'aviation',
];

export const TACTICAL_EVERY_TICKS = 2;
export const RETREAT_HP_FRACTION = 0.3;
export const DEFEND_RADIUS = 35;
export const KIT_RING_RADIUS = 16;
export const UNIT_ORDER_PERIOD = 10; // a unit gets at most one tactical order per 10 tactical steps

/** How far past its pad's rally point (toward the map centre) the AI parks units it sends home, m. */
export const HOME_PAST_RALLY = 8;

/**
 * How much one match's computer opponent differs from the next (drawn from the world seed, so a
 * replay or a save plays out the same). Every range is centred on the plain behaviour, so each
 * difficulty stays as strong on average.
 */
export const AI_VARIETY = {
  /** The attack threshold is scaled by a fresh factor in this range for every attack. */
  attackScaleMin: 0.8,
  attackScaleMax: 1.2,
  /** Per unit type preference in the army mix (a weight of 1.25 buys about a quarter more of it). */
  mixWeightMin: 0.8,
  mixWeightMax: 1.25,
  /** Chance an attack swings out round one side instead of going straight at the target. */
  flankChance: 2 / 3,
  /** Sideways offset of the flank waypoint, as a fraction of the distance to the target. */
  flankOffsetMin: 0.15,
  flankOffsetMax: 0.35,
  /** No flanking when the target is closer than this, m. */
  flankMinDistance: 40,
  /** A flank route may be at most this much longer than the direct route. */
  flankMaxDetour: 1.6,
  /** Targets count as comparable within this factor (plus the slack in metres) of the nearest. */
  targetSlackFactor: 1.3,
  targetSlackMetres: 10,
  /** Scout waypoints shift by up to this fraction of the map size. */
  scoutJitter: 0.06,
};
