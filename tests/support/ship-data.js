// The modelled ship when it exists, the stand-in otherwise (SHIP_DATA=fixture forces the stand-in).
import fs from 'node:fs';
const root = new URL('../../', import.meta.url).pathname, real = root + 'public/assets/ship/', fx = root + 'tests/fixtures/';
export const dir = process.env.SHIP_DATA !== 'fixture' && fs.existsSync(real + 'hydro.json') && fs.existsSync(real + 'sails.json') ? real : fx;
export const hydro = JSON.parse(fs.readFileSync(dir + 'hydro.json')), sails = JSON.parse(fs.readFileSync(dir + 'sails.json')), isReal = dir === real;
