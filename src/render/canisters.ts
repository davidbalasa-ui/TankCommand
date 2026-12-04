// Sealed ore and metal canisters: stacked beside a deposit by miners, carried off by haulers, and
// spilled on the ground when a miner or hauler is destroyed. Every canister on the map is drawn
// with two instanced meshes (a dark metal body and its glowing band and cap), so a field full of
// them costs two draw calls. About 60 triangles each.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const MAX = 160;
// Drawn a little over life size so a canister still reads on a phone at the normal camera height.
const READ_SCALE = 1.35;
export const CANISTER_HEIGHT = 1.15;
const ORE_GLOW = new THREE.Color(0xff5fc8);
const METAL_GLOW = new THREE.Color(0x5fd8ff);

function bodyGeometry(): THREE.BufferGeometry {
  const body = new THREE.CylinderGeometry(0.4, 0.42, CANISTER_HEIGHT, 8, 1);
  body.translate(0, CANISTER_HEIGHT / 2, 0);
  const rim = new THREE.CylinderGeometry(0.46, 0.46, 0.12, 8, 1, true);
  rim.translate(0, 0.08, 0);
  const merged = mergeGeometries([body.toNonIndexed(), rim.toNonIndexed()], false);
  merged.computeVertexNormals();
  return merged;
}

function glowGeometry(): THREE.BufferGeometry {
  // A band round the middle and a lit window on the cap.
  const band = new THREE.CylinderGeometry(0.44, 0.44, 0.2, 8, 1, true);
  band.translate(0, CANISTER_HEIGHT * 0.55, 0);
  const cap = new THREE.CylinderGeometry(0.2, 0.26, 0.08, 6, 1);
  cap.translate(0, CANISTER_HEIGHT + 0.03, 0);
  return mergeGeometries([band.toNonIndexed(), cap.toNonIndexed()], false);
}

export class CanisterField {
  private readonly body: THREE.InstancedMesh;
  private readonly glow: THREE.InstancedMesh;
  private count = 0;
  private readonly matrix = new THREE.Matrix4();
  private readonly quat = new THREE.Quaternion();
  private readonly euler = new THREE.Euler();
  private readonly pos = new THREE.Vector3();
  private readonly scale = new THREE.Vector3();
  private readonly color = new THREE.Color();

  constructor(scene: THREE.Scene) {
    this.body = new THREE.InstancedMesh(
      bodyGeometry(),
      new THREE.MeshStandardMaterial({ color: 0x5a6272, roughness: 0.4, metalness: 0.6, flatShading: true }),
      MAX,
    );
    this.glow = new THREE.InstancedMesh(glowGeometry(), new THREE.MeshBasicMaterial({ color: 0xffffff }), MAX);
    for (const mesh of [this.body, this.glow]) {
      mesh.count = 0;
      mesh.frustumCulled = false;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      scene.add(mesh);
    }
    this.body.castShadow = true;
    this.glow.setColorAt(0, ORE_GLOW);
  }

  begin(): void {
    this.count = 0;
  }

  /**
   * One canister standing at (x, y, z) (y = its base), turned by `yaw`, tipped over by `tilt`
   * (π/2 lies it on its side), with its glow scaled by `bright` (0..1.5).
   */
  add(x: number, y: number, z: number, yaw: number, tilt: number, cargo: 'ore' | 'metal', bright = 1, size = 1): void {
    if (this.count >= MAX) {
      return;
    }
    this.euler.set(tilt, yaw, 0, 'YXZ');
    this.quat.setFromEuler(this.euler);
    // Lying down, lift it by its radius so it rests on its side.
    const scale = size * READ_SCALE;
    this.pos.set(x, y + Math.sin(tilt) * 0.42 * scale, z);
    this.scale.setScalar(scale);
    this.matrix.compose(this.pos, this.quat, this.scale);
    this.body.setMatrixAt(this.count, this.matrix);
    this.glow.setMatrixAt(this.count, this.matrix);
    this.color.copy(cargo === 'ore' ? ORE_GLOW : METAL_GLOW).multiplyScalar(Math.max(0.15, bright));
    this.glow.setColorAt(this.count, this.color);
    this.count += 1;
  }

  end(): void {
    this.body.count = this.count;
    this.glow.count = this.count;
    this.body.instanceMatrix.needsUpdate = true;
    this.glow.instanceMatrix.needsUpdate = true;
    if (this.glow.instanceColor) {
      this.glow.instanceColor.needsUpdate = true;
    }
  }
}
