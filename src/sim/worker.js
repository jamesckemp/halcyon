// Simulation worker entry: see dynamics/host.js for the protocol.
import { Host } from './dynamics/host.js';
import { Water } from './water/index.js';
const makeWater = ({ seed, nx, nz, options }) => ({ water: new Water({ seed, ...(nx ? { nx } : {}), ...(nz ? { nz } : {}), ...(options.water || {}) }) });
const host = new Host({ post: (m, t) => self.postMessage(m, t || []), now: () => performance.now(), later: (f, ms) => setTimeout(f, ms), makeWater });
self.onmessage = e => host.onMessage(e.data);
