// Structure models arrive as many small meshes (the Fun edition's missile battery has 15), and each
// one is a draw call, twice with shadows. Static meshes that sit side by side under the same node
// and share a material can be drawn as one: their geometry is baked into a single mesh in that
// node's space, so anything that moves the node still moves them all.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

/** Nodes the game finds by name (aiming, firing, unfolding, the Shard's heart): never merged away. */
const NAMED_PART = /^(TurretPivot|GunsPivot|Core|Carrier|Base|Plane|Muzzle|Flash|Msl|Barrel|Tube|Launch)/;

function mergeable(object: THREE.Object3D): object is THREE.Mesh {
  if (!(object instanceof THREE.Mesh) || object instanceof THREE.InstancedMesh || object instanceof THREE.SkinnedMesh) {
    return false;
  }
  if (object.children.length > 0 || Array.isArray(object.material) || NAMED_PART.test(object.name)) {
    return false;
  }
  // Extras (moving parts, fold-out poses, charge glow) mark a mesh the game animates on its own.
  if (Object.keys(object.userData ?? {}).length > 0) {
    return false;
  }
  const geometry = object.geometry as THREE.BufferGeometry;
  return Object.keys(geometry.morphAttributes).length === 0;
}

/** Same material and the same vertex layout: these meshes can share one geometry. */
function layoutKey(mesh: THREE.Mesh): string {
  const geometry = mesh.geometry as THREE.BufferGeometry;
  const attributes = Object.keys(geometry.attributes)
    .sort()
    .map((name) => {
      const attribute = geometry.getAttribute(name);
      return `${name}:${attribute.itemSize}:${attribute.normalized ? 1 : 0}`;
    })
    .join(',');
  const material = mesh.material as THREE.Material;
  return `${material.uuid}|${geometry.index ? 'i' : 'n'}|${attributes}|${mesh.castShadow ? 1 : 0}${mesh.receiveShadow ? 1 : 0}|${mesh.visible ? 1 : 0}`;
}

/**
 * Merges sibling static meshes that share a material, everywhere under `root`. Returns how many
 * meshes were removed (so the draw calls saved, per structure, without shadows).
 */
export function mergeStaticMeshes(root: THREE.Object3D): number {
  const parents: THREE.Object3D[] = [];
  root.traverse((node) => {
    if (node.children.length > 1) {
      parents.push(node);
    }
  });
  let removed = 0;
  for (const parent of parents) {
    const groups = new Map<string, THREE.Mesh[]>();
    for (const child of parent.children) {
      if (!mergeable(child)) {
        continue;
      }
      const key = layoutKey(child);
      const list = groups.get(key) ?? [];
      list.push(child);
      groups.set(key, list);
    }
    for (const list of groups.values()) {
      if (list.length < 2) {
        continue;
      }
      const baked = list.map((mesh) => {
        mesh.updateMatrix();
        const geometry = (mesh.geometry as THREE.BufferGeometry).clone();
        geometry.applyMatrix4(mesh.matrix);
        return geometry;
      });
      const merged = mergeGeometries(baked, false);
      for (const geometry of baked) {
        geometry.dispose();
      }
      if (!merged) {
        continue;
      }
      const first = list[0] as THREE.Mesh;
      const mesh = new THREE.Mesh(merged, first.material);
      mesh.name = `${first.name || 'Merged'}_merged`;
      mesh.castShadow = first.castShadow;
      mesh.receiveShadow = first.receiveShadow;
      mesh.visible = first.visible;
      for (const part of list) {
        parent.remove(part);
      }
      parent.add(mesh);
      removed += list.length - 1;
    }
  }
  return removed;
}
