// Stand-in ship data in the hydro.json / sails.json format, used until (and as a regression case besides) the modelled ship.
import fs from 'node:fs';
import path from 'node:path';
const here = path.dirname(new URL(import.meta.url).pathname);
const s01 = t => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
const LWL = 56, B = 10.6, T = 5.4, x0 = -28, x1 = 28;
const stations = [];
for (let k = 0; k <= 40; k++) {
  const x = -30.5 + 63 * k / 40, u = (x - x0) / LWL; // 0 stern .. 1 bow
  // waterline half breadth, deck half breadth
  const wl = u <= 0 || u >= 1 ? 0 : (B / 2) * Math.min(1, Math.pow(Math.sin(Math.PI * Math.min(1, Math.max(0, u < 0.45 ? 0.5 * Math.pow(u / 0.45, 0.8) : 0.5 + 0.5 * Math.pow((u - 0.45) / 0.55, 1.35)))), 0.8));
  const dk = (B / 2) * (u < 0.45 ? 0.62 + 0.38 * s01((u + 0.05) / 0.4) : 1 - 0.95 * Math.pow(Math.max(0, (u - 0.5) / 0.58), 3));
  const deckY = 3.3 + 1.9 * Math.pow(Math.max(0, (u - 0.42) / 0.62), 2) + 0.9 * Math.pow(Math.max(0, (0.42 - u) / 0.5), 2);
  const full = Math.max(0.15, 1 - Math.pow(Math.abs(u - 0.46) / 0.56, 2.2)); // section fullness
  let keel = -T; if (u < 0) keel = 0.9 + (-u) * 22; else if (u < 0.06) keel = -T; if (u > 0.95) keel = -T + (u - 0.95) / 0.13 * (T + 3.4);
  const half = [];
  for (let j = 0; j <= 16; j++) {
    const v = j / 16, y = keel + (deckY - keel) * v; let z;
    if (keel < 0 && y < 0) { const q = (y - keel) / -keel; z = Math.max(0.16, wl * Math.pow(1 - Math.pow(1 - q, 1 + 2.2 * full), 1 / (0.75 + 1.1 * full))); }
    else z = Math.max(0.16, wl + (dk - wl) * s01((y - Math.max(0, keel)) / (deckY - Math.max(0, keel)) * 0.9 + 0.1));
    if (keel >= 0) z = Math.max(0.16, dk * Math.pow(v, 0.6));
    half.push([+y.toFixed(3), +z.toFixed(3)]);
  }
  stations.push({ x: +x.toFixed(3), half });
}
fs.writeFileSync(path.join(here, 'hydro.json'), JSON.stringify({ LWL, B, T, stations }));

// ---------------- sails: three square-rigged masts, double topsails, single topgallants, royals
const sails = [], flags = [];
const masts = { fore: { x: 16.5, rake: 0.05 }, main: { x: -1.5, rake: 0.06 }, mizzen: { x: -17.5, rake: 0.07 } };
const scale = { fore: 0.96, main: 1, mizzen: 0.82 };
const brace = 0.30; // yards braced so that the starboard yardarm is aft
const yards = [['course', 14.0, 21.5, 'courses'], ['lowertopsail', 18.6, 18.6, 'topsails'], ['uppertopsail', 23.4, 16.4, 'topsails'], ['topgallant', 28.4, 12.6, 'topgallants'], ['royal', 32.4, 9.4, 'royals']];
const r3 = a => a.map(v => +v.toFixed(3));
for (const m in masts) {
  const s = scale[m];
  const yard = (y, w) => { const xm = masts[m].x - masts[m].rake * y + 0.55; return e => [xm - e * w / 2 * Math.sin(brace), y, e * w / 2 * Math.cos(brace)]; };
  yards.forEach(([n, y0, w0, group], i) => {
    const y = 3 + (y0 - 3) * s + (m === 'main' ? 0.6 : 0), w = w0 * s, Y = yard(y, w), head = -0.35;
    const h = Y(-0.94), h2 = Y(0.94); h[1] += head; h2[1] += head;
    let cp, cs;
    if (i === 0) { cp = [h[0] + 0.8, 4.6, h[2] * 0.96]; cs = [h2[0] + 0.8, 4.6, h2[2] * 0.96]; }
    else { const [, yb, wb] = yards[i - 1], yy = 3 + (yb - 3) * s + (m === 'main' ? 0.6 : 0), Yb = yard(yy, wb * s); cp = Yb(-0.95); cs = Yb(0.95); cp[1] += 0.35; cs[1] += 0.35; }
    sails.push({ id: `${m}_${n}`, type: 'square', group, mast: m, nu: 21, nv: 17, corners: [h, h2, cs, cp].map(r3), headLine: [h, h2].map(r3), clewAnchors: [cp, cs].map(r3), roach: i ? 0.09 : 0.05, cloths: Math.round(w / 0.61), reefBands: i < 3 ? [0.2, 0.4] : [], furlTo: [h, h2].map(p => r3([p[0], p[1] + 0.5, p[2]])) });
  });
}
const tri = (id, type, group, mast, tack, head, clew) => sails.push({ id, type, group, mast, nu: 15, nv: 19, corners: [tack, head, clew].map(r3), headLine: [tack, head].map(r3), clewAnchors: [clew].map(r3), roach: 0.04, cloths: 14, reefBands: [], furlTo: [tack, clew].map(r3) });
tri('flying_jib', 'jib', 'headsails', 'fore', [44.5, 8.6, 0], [19.5, 28.5, 0], [27.5, 7.6, 2.2]);
tri('outer_jib', 'jib', 'headsails', 'fore', [39.5, 7.6, 0], [18.5, 24.5, 0], [24.5, 7.0, 2.4]);
tri('inner_jib', 'jib', 'headsails', 'fore', [35.5, 6.8, 0], [17.8, 20.5, 0], [22.5, 6.6, 2.6]);
tri('main_topmast_staysail', 'staysail', 'staysails', 'main', [14.5, 9.5, 0], [-0.5, 21.5, 0], [2.0, 7.0, 2.6]);
tri('mizzen_topmast_staysail', 'staysail', 'staysails', 'mizzen', [-4.5, 9.0, 0], [-16.0, 19.0, 0], [-13.5, 6.8, 2.4]);
const c = Math.cos(0.32), sn = Math.sin(0.32);
sails.push({ id: 'spanker', type: 'gaff', group: 'spanker', mast: 'mizzen', nu: 17, nv: 17, corners: [[-19.0, 15.5, 0], [-19.0 - 11 * c, 20.0, 11 * sn], [-18.6 - 17 * c, 6.4, 17 * sn], [-18.6, 5.2, 0]].map(r3), headLine: [[-19.0, 15.5, 0], [-19.0 - 11 * c, 20.0, 11 * sn]].map(r3), clewAnchors: [r3([-18.6 - 17 * c, 6.4, 17 * sn])], roach: 0.04, cloths: 18, reefBands: [], furlTo: [[-19.0, 15.5, 0], [-18.6, 5.2, 0]] });
flags.push({ id: 'ensign', hoist: [r3([-19 - 11.2 * c, 20.4, 11.2 * sn]), r3([-19 - 11.2 * c, 18.3, 11.2 * sn])], fly: 4.2, type: 'ensign' });
flags.push({ id: 'house_flag', hoist: [[-4.2, 42, 0], [-4.2, 40.6, 0]], fly: 2.6, type: 'house' });
fs.writeFileSync(path.join(here, 'sails.json'), JSON.stringify({ sails, flags }));
