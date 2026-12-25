// Robustness, segment 3 of 4 (4 x 150 s = 10 simulated minutes; see src/sim/water/tools/accept.mjs).
import test from 'node:test';
import { chaosTest } from '../src/sim/water/tools/accept.mjs';

chaosTest(test, 25, 150);
