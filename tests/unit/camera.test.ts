import { describe, expect, it } from 'vitest';
import { RtsCamera } from '../../src/render/camera';
import { generateMap, heightAt } from '../../src/sim/map';
import {
  CAMERA_MAX_DISTANCE,
  CAMERA_MAX_PITCH_DEG,
  CAMERA_MIN_DISTANCE,
  CAMERA_MIN_PITCH_DEG,
} from '../../src/sim/tuning';

describe('camera', () => {
  it('[CAM-01] target, distance and pitch clamp and interpolate', () => {
    const camera = new RtsCamera(160);
    camera.setTarget(1000, -1000);
    expect(camera.targetX).toBe(80);
    expect(camera.targetZ).toBe(-80);

    camera.setDistance(1);
    expect(camera.distance).toBe(CAMERA_MIN_DISTANCE);
    expect((camera.pitch * 180) / Math.PI).toBeCloseTo(CAMERA_MIN_PITCH_DEG, 5);

    camera.setDistance(1000);
    expect(camera.distance).toBe(CAMERA_MAX_DISTANCE);
    expect((camera.pitch * 180) / Math.PI).toBeCloseTo(CAMERA_MAX_PITCH_DEG, 5);

    camera.setDistance((CAMERA_MIN_DISTANCE + CAMERA_MAX_DISTANCE) / 2);
    const pitch = (camera.pitch * 180) / Math.PI;
    expect(pitch).toBeGreaterThan(CAMERA_MIN_PITCH_DEG);
    expect(pitch).toBeLessThan(CAMERA_MAX_PITCH_DEG);
  });

  it('[CAM-02] the camera never goes below terrain plus three', () => {
    const map = generateMap(42);
    const camera = new RtsCamera(map.size);
    for (let i = 0; i < 1000; i += 1) {
      const targetX = -75 + (i % 151);
      const targetZ = -75 + ((i * 7) % 151);
      camera.setTarget(targetX, targetZ);
      camera.setDistance(CAMERA_MIN_DISTANCE + (i % 129));
      camera.rotate(i * 0.37);
      const position = camera.position((x, z) => heightAt(map, x, z));
      expect(position.y).toBeGreaterThanOrEqual(heightAt(map, position.x, position.z) + 3 - 0.000001);
    }
  });
});

describe('camera sensitivity setting', () => {
  it('[SET-01] camera sensitivity scales rotate and zoom, not pan', () => {
    const normal = new RtsCamera(256);
    const fast = new RtsCamera(256);
    fast.setSensitivity(2);
    normal.rotate(0.2);
    fast.rotate(0.2);
    expect(fast.info().yaw - normal.info().yaw).toBeCloseTo(0.2, 5);
    const startNormal = normal.info().distance;
    normal.zoomBy(0.9);
    fast.zoomBy(0.9);
    expect(normal.info().distance).toBeCloseTo(startNormal * 0.9, 5);
    expect(fast.info().distance).toBeCloseTo(startNormal * 0.81, 5);
    normal.pan(3, 4);
    fast.pan(3, 4);
    expect(fast.info().targetX).toBeCloseTo(normal.info().targetX, 5);
    expect(fast.info().targetZ).toBeCloseTo(normal.info().targetZ, 5);
  });
});

describe('camera shake', () => {
  it('[CAM-03] trauma shakes the camera, is capped, drains in under half a second and can be turned off', () => {
    const camera = new RtsCamera(200);
    const out = { x: 0, y: 0, z: 0 };
    expect(camera.shakeOffset(out)).toEqual({ x: 0, y: 0, z: 0 });
    camera.addTrauma(0.6);
    camera.addTrauma(0.9);
    expect(camera.trauma).toBe(1);
    let peak = 0;
    for (let i = 0; i < 10; i += 1) {
      camera.updateShake(0.016);
      const o = camera.shakeOffset(out);
      peak = Math.max(peak, Math.hypot(o.x, o.y, o.z));
    }
    expect(peak).toBeGreaterThan(0.05);
    // Never more than a few percent of the camera distance.
    expect(peak).toBeLessThan(camera.distance * 0.05);
    camera.updateShake(0.5);
    expect(camera.trauma).toBe(0);
    expect(Math.hypot(camera.shakeOffset(out).x, out.y, out.z)).toBe(0);
    camera.setShakeStrength(0);
    camera.addTrauma(1);
    expect(camera.trauma).toBe(0);
  });
});
