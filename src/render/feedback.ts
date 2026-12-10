import type { SoundEvent, SoundPlace } from '../audio/audio';

/**
 * What the battlefield view reports back to the rest of the game as it draws: sounds where things
 * happen, fights the player can see (for the combat music) and big kills (for the kill moment).
 */
export interface RenderFeedback {
  /** A sound at a spot: its gain from distance and zoom, its pan from where it is on screen. */
  sound(event: SoundEvent, place: SoundPlace): void;
  /** A shot was fired on screen. */
  combatSeen(): void;
  /** A big kill on screen: 1 is a heavy vehicle or aircraft, 2 a building. */
  bigKill(weight: number): void;
}
