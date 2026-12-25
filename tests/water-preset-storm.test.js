// Sea state 'storm' of src/shared/weather.js in the bottle (see src/sim/water/tools/accept.mjs).
// The preset asks for Hs 4.6 m at a peak wavelength of 48 m (Hs/lambda = 0.096). That is steeper than a breaking sea
// sustains: the solver saturates at Hs = 4.1 ... 4.4 m in the ship's area (docs/PHYSICS-WATER.md, section 9), so the
// tolerance on Hs is 15 % here instead of the 12 % of the other presets. Longer spin-up: the storm starts at 2/3
// height (instant start of a sea this steep) and fills up from the wavemaker.
import test from 'node:test';
import { presetTest } from '../src/sim/water/tools/accept.mjs';

presetTest(test, 'storm', { settle: 80, T: 110, HsTol: 0.15 });
