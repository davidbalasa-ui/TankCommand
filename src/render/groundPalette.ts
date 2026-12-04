import { detectEdition, type Edition } from '../assets/edition';

// Ground colours per edition. Classic keeps the original green-and-tan land. Fun uses a cool,
// slightly alien teal land with warm sand slopes and blue-grey rock: purple Xylos and gold
// Arcadians both stand out against it, so neither faction blends into the ground.

export interface GroundPalette {
  valley: number;
  meadow: number;
  tan: number;
  rock: number;
  blockedRock: number;
  outerGrass: number;
  outerDry: number;
  outerRock: number;
  skirt: number;
  far: number;
}

const CLASSIC: GroundPalette = {
  valley: 0x4c6b33,
  meadow: 0x82904c,
  tan: 0xb79b69,
  rock: 0x93938f,
  blockedRock: 0x60594d,
  outerGrass: 0x5f7a3c,
  outerDry: 0x8d8455,
  outerRock: 0x7d7a70,
  skirt: 0x3c4234,
  far: 0x2f3529,
};

const FUN: GroundPalette = {
  valley: 0x2e6b63,
  meadow: 0x5c9a7a,
  tan: 0xc9a46a,
  rock: 0x8592a3,
  blockedRock: 0x4b5262,
  outerGrass: 0x3d7a6a,
  outerDry: 0x9c8e62,
  outerRock: 0x6f7b8c,
  skirt: 0x2c4244,
  far: 0x213235,
};

export function groundPalette(edition: Edition = detectEdition()): GroundPalette {
  return edition === 'fun' ? FUN : CLASSIC;
}
