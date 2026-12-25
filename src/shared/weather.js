// Weather presets. Everything downstream (sim, light, clouds, audio, sails) reads this.
// Physical quantities are at the ship's full scale; SI units.
// windDir: direction the wind blows TOWARDS, degrees from +X (bow) towards +Z.
// light: linear multipliers for the baked room light components (see docs/CONTRACT.md).
// sails: fraction set (1) .. furled (0) by sail group.
const S = (courses, topsails, topgallants, royals, headsails, staysails, spanker) =>
  ({ courses, topsails, topgallants, royals, headsails, staysails, spanker });
export const WEATHER = {
  calm:   { label: 'Halcyon calm', beaufort: 0, windSpeed: 0.9, windDir: 24, gust: 0.15, Hs: 0.10, lambdaP: 34, spread: 6,
            rain: 0, snow: 0, fog: 0.025, cloud: 0.0, cloudDark: 0, lightning: 0, spray: 0, turbidity: 0.15,
            light: { sun: [2.2, 1.35, 0.78], window: [0.87, 0.80, 0.88], lamp: [0.05, 0.05, 0.05] }, exposure: 1.0,
            sails: S(1, 1, 1, 1, 1, 1, 1), lanterns: 0 },
  breeze: { label: 'Trade wind', beaufort: 5, windSpeed: 9.5, windDir: 26, gust: 0.25, Hs: 1.35, lambdaP: 30, spread: 5,
            rain: 0, snow: 0, fog: 0, cloud: 0.35, cloudDark: 0.05, lightning: 0, spray: 0.15, turbidity: 0.10,
            light: { sun: [3.2, 2.9, 2.45], window: [0.85, 1.0, 1.2], lamp: [0, 0, 0] }, exposure: 1.0,
            sails: S(1, 1, 1, 1, 1, 0, 1), lanterns: 0 },
  fog:    { label: 'Sea fog', beaufort: 2, windSpeed: 2.6, windDir: 20, gust: 0.1, Hs: 0.28, lambdaP: 26, spread: 4,
            rain: 0, snow: 0, fog: 1.0, cloud: 0.2, cloudDark: 0.1, lightning: 0, spray: 0, turbidity: 0.35,
            light: { sun: [0.12, 0.12, 0.12], window: [0.38, 0.42, 0.47], lamp: [0.22, 0.2, 0.18] }, exposure: 1.1,
            sails: S(0.0, 1, 1, 0, 1, 0, 1), lanterns: 0.7 },
  rain:   { label: 'Steady rain', beaufort: 6, windSpeed: 12, windDir: 28, gust: 0.35, Hs: 1.9, lambdaP: 34, spread: 3.5,
            rain: 0.75, snow: 0, fog: 0.22, cloud: 0.85, cloudDark: 0.55, lightning: 0, spray: 0.35, turbidity: 0.45,
            light: { sun: [0, 0, 0], window: [0.40, 0.50, 0.60], lamp: [0.45, 0.42, 0.38] }, exposure: 1.25,
            sails: S(1, 1, 0.0, 0.0, 1, 0, 0), lanterns: 0.8 },
  storm:  { label: 'Tempest', beaufort: 10, windSpeed: 26, windDir: 30, gust: 0.5, Hs: 4.6, lambdaP: 48, spread: 3,
            rain: 1, snow: 0, fog: 0.05, cloud: 1, cloudDark: 1, lightning: 1, spray: 1, turbidity: 0.7,
            light: { sun: [0, 0, 0], window: [0.11, 0.155, 0.24], lamp: [0.26, 0.21, 0.15] }, exposure: 1.4,
            sails: S(0, 0.6, 0, 0, 0.25, 0, 0), lanterns: 1 },
  snow:   { label: 'First snow', beaufort: 3, windSpeed: 3.8, windDir: 22, gust: 0.2, Hs: 0.45, lambdaP: 24, spread: 4,
            rain: 0, snow: 1, fog: 0.18, cloud: 0.9, cloudDark: 0.35, lightning: 0, spray: 0, turbidity: 0.3,
            light: { sun: [0, 0, 0], window: [0.30, 0.42, 0.62], lamp: [0.95, 0.85, 0.7] }, exposure: 1.3,
            sails: S(1, 1, 1, 0, 1, 0, 1), lanterns: 1 },
};
export const WEATHER_ORDER = ['calm', 'breeze', 'fog', 'rain', 'storm', 'snow'];
