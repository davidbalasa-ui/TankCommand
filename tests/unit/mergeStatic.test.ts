import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { mergeStaticMeshes } from '../../src/render/mergeStatic';

function box(material: THREE.Material, x: number, name = ''): THREE.Mesh {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), material);
  mesh.position.x = x;
  mesh.name = name;
  return mesh;
}

describe('structure mesh merging', () => {
  it('[PERF-03] static siblings that share a material become one mesh; named and animated parts stay', () => {
    const steel = new THREE.MeshStandardMaterial();
    const glass = new THREE.MeshStandardMaterial();
    const root = new THREE.Group();
    root.add(box(steel, 0, 'PlateA'), box(steel, 2, 'PlateB'), box(steel, 4, 'PlateC'), box(glass, 6, 'Window'));
    const pivot = new THREE.Group();
    pivot.name = 'TurretPivot';
    pivot.add(box(steel, 0, 'Shell'), box(steel, 1, 'Cap'));
    root.add(pivot);
    const spinner = box(steel, 8, 'Dish');
    spinner.userData.anim = { type: 'spin' };
    root.add(spinner);
    root.add(box(steel, 10, 'Barrel'));

    const before = new THREE.Box3().setFromObject(root);
    const removed = mergeStaticMeshes(root);
    expect(removed).toBe(3);
    // Three plates merged into one; window, pivot, spinner and the barrel are untouched.
    const meshes = root.children.filter((child) => child instanceof THREE.Mesh);
    expect(meshes.map((mesh) => mesh.name).sort()).toEqual(['Barrel', 'Dish', 'PlateA_merged', 'Window']);
    expect(root.getObjectByName('TurretPivot')?.children).toHaveLength(1);
    expect(root.getObjectByName('Dish')?.userData.anim).toBeDefined();
    // Nothing moved.
    const after = new THREE.Box3().setFromObject(root);
    expect(after.min.distanceTo(before.min)).toBeLessThan(1e-6);
    expect(after.max.distanceTo(before.max)).toBeLessThan(1e-6);
  });
});
