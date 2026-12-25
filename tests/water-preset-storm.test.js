// Sea state 'storm' of src/shared/weather.js in the bottle (see src/sim/water/tools/accept.mjs).
// The preset asks for Hs 4.6 m at a peak wavelength of 48 m (Hs/lambda = 0.096): steeper than a breaking sea sustains on
// the wavemaker alone. The growth controller for saturated seas (docs/PHYSICS-WATER.md, section 7) holds it there.
import test from 'node:test';
import { presetTest } from '../src/sim/water/tools/accept.mjs';

presetTest(test, 'storm', { settle: 20, T: 130, HsTol: 0.08 });
