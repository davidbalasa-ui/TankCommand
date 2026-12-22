// Fun edition scenery: the same eight prop models, recoloured in the shader. Rocks turn slate-violet
// with thin glowing seams, plants and fronds get light in their upper parts. No new meshes or
// textures, so it costs no art memory.
import * as THREE from 'three';

export type FunPropKind = 'rock' | 'plant' | 'dead' | 'frond';

export interface FunPropLook {
  /** Multiplies the model's own colour. */
  tint: readonly [number, number, number];
  glow: number;
  kind: FunPropKind;
}

const ROCK: FunPropLook = { tint: [0.82, 0.78, 1.08], glow: 0x8a4dff, kind: 'rock' };

export const FUN_PROP_LOOKS: Readonly<Record<string, FunPropLook>> = {
  'prop.nature.boulder': ROCK,
  'prop.nature.rock_cluster': { ...ROCK, glow: 0x35d8c8 },
  'prop.nature.slab': ROCK,
  'prop.nature.cliff': ROCK,
  'prop.nature.shrub': { tint: [0.75, 0.95, 1.15], glow: 0xff5ad1, kind: 'plant' },
  'prop.nature.grass': { tint: [0.7, 1.08, 1.15], glow: 0x4dffd2, kind: 'plant' },
  'prop.nature.dead_tree': { tint: [0.9, 0.8, 1.15], glow: 0x35d8c8, kind: 'dead' },
  'prop.nature.tendril': { tint: [1.0, 0.8, 1.2], glow: 0xff5ad1, kind: 'frond' },
};

/** Height (model metres) at which a plant or tree is fully lit. */
const GLOW_HEIGHT: Record<FunPropKind, number> = { rock: 1, plant: 0.55, dead: 2.2, frond: 1.5 };

/** Adds the Fun glow to a shader that already has the fog varying vFogXZ. */
export function addFunGlow(shader: { vertexShader: string; fragmentShader: string; uniforms: Record<string, THREE.IUniform> }, look: FunPropLook): void {
  shader.uniforms.uFunGlow = { value: new THREE.Color(look.glow) };
  shader.uniforms.uFunTint = { value: new THREE.Vector3(...look.tint) };
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', '#include <common>\nvarying vec3 vFunP;')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFunP = transformed;');
  const top = GLOW_HEIGHT[look.kind].toFixed(2);
  // Rocks: thin seams where two slanted waves cross zero. Plants: brighter toward the tips.
  const mask =
    look.kind === 'rock'
      ? 'float funWave = sin(vFunP.x * 3.1 + vFunP.y * 4.3 + sin(vFunP.z * 2.7) * 1.6); float funMask = (1.0 - smoothstep(0.02, 0.11, abs(funWave))) * 0.7;'
      : `float funMask = smoothstep(0.35, 1.0, vFunP.y / ${top}) * 0.55;`;
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', '#include <common>\nvarying vec3 vFunP;\nuniform vec3 uFunGlow;\nuniform vec3 uFunTint;')
    .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb *= uFunTint;')
    .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\n{ ${mask} totalEmissiveRadiance += uFunGlow * funMask; }`);
}
