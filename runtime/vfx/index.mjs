import * as lightning from './lightning.mjs';
import * as fire from './fire.mjs';
import * as smoke from './smoke.mjs';
import * as trail from './weapon-trail.mjs';
import * as shockwave from './shockwave.mjs';
import * as destruction from './destruction.mjs';
import * as energy from './energy.mjs';
import * as particles from './particles.mjs';
import * as atmosphere from './atmosphere.mjs';
import * as spirit from './spirit.mjs';
import * as camera from './camera-fx.mjs';
import * as sound from './sound.mjs';
import * as wind from './wind.mjs';
import { QUALITY } from './core.mjs';
import { createWeaponSkill as compose } from './weapon-skill.mjs';

export { QUALITY };
export { PRESETS } from './presets.mjs';
export const { createLightning } = lightning;
export const { createFire } = fire;
export const { createSmoke } = smoke;
export const { createWeaponTrail } = trail;
export const { createShockwave } = shockwave;
export const { createDestruction } = destruction;
export const { createEnergy } = energy;
export const { createParticles } = particles;
export const { createAtmosphere } = atmosphere;
export const { createSpirit } = spirit;
export const { createCameraFx } = camera;
export const { createSound } = sound;
export const { createWind } = wind;

const entries = [lightning, fire, smoke, trail, shockwave, destruction, energy, particles, atmosphere, spirit, camera, sound, wind];
export const META = Object.freeze(Object.fromEntries(entries.map(({ META }) => [META.id, META])));
export const CATALOGUE = Object.freeze({ modules: Object.freeze(Object.values(META)), quality: QUALITY });

export const WEAPON_VFX_MODULES = Object.freeze({
  lightning: createLightning, fire: createFire, smoke: createSmoke, 'weapon-trail': createWeaponTrail,
  shockwave: createShockwave, destruction: createDestruction, energy: createEnergy, particles: createParticles,
  atmosphere: createAtmosphere, spirit: createSpirit, wind: createWind,
  'camera-fx': (THREE, parent, { camera, ...options }) => createCameraFx(THREE, camera, { ...options, parent }),
  sound: (_THREE, _parent, { audio, seed }) => createSound({ seed, ...audio }),
});

export function createWeaponSkill(THREE, options = {}) {
  return compose(THREE, { modules: WEAPON_VFX_MODULES, ...options, metadata: META });
}
