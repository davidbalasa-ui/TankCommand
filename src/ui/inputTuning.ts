/** A mouse drag past this many pixels starts a box (left button) or a pan (right / middle). */
export const BOX_DRAG_THRESHOLD = 6;
/**
 * A finger must travel this far before it pans or draws a box. It matches TAP_MAX_MOVE, so there
 * is no band where a touch is neither a tap nor a useful pan (Android's own touch slop is ~8 dp).
 */
export const TOUCH_DRAG_THRESHOLD = 10;
export const TAP_MAX_MOVE = 10;
export const TAP_MAX_MS = 500;
export const DOUBLE_TAP_MS = 300;
export const DOUBLE_TAP_DISTANCE = 30;
export const LONG_PRESS_MS = 400;
export const MIN_PINCH_DISTANCE = 0.01;
/** A pinch only turns the map once the fingers have twisted this far (radians, about 10°). */
export const PINCH_ROTATE_DEADZONE = (10 * Math.PI) / 180;
export const GROUP_LONG_PRESS_MS = 450;
/** A second tap on a group tile this soon centres the camera on the group. */
export const GROUP_DOUBLE_TAP_MS = 350;
export const KEY_ROTATE_SPEED = 1.2;
export const MOUSE_ROTATE_SPEED = 0.005;
/** An armed Attack or Patrol button that is not used turns itself off after this long. */
export const CLEAR_ARMED_AFTER_MS = 8000;

// Camera glide after a flick. Speeds are in camera-distances per second, so a flick feels the
// same zoomed in or out.
/** Only the last part of a drag counts toward the flick speed. */
export const FLING_WINDOW_MS = 100;
/** A finger that rests this long before lifting means "stop here": no glide. */
export const FLING_HOLD_MS = 60;
/** Slower than this is a drag, not a flick. */
export const FLING_MIN_SPEED = 0.35;
export const FLING_MAX_SPEED = 4;
/** The glide slows by e every this many seconds. */
export const FLING_DECAY_SEC = 0.3;
export const FLING_STOP_SPEED = 0.04;
/** The drag samples behind a flick must cover at least this long. */
export const FLING_MIN_SPAN_MS = 24;
