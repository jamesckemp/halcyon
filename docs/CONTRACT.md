# HALCYON — ship in a bottle. Scene contract

Goal: a real-time WebGL2 (three.js) page that a viewer takes for a photograph of a real bottle on a real desk,
holding a real miniature sea with a clipper on it. The viewer picks the weather; sea, ship, sails, light and sound answer.
Bar: hyper-realistic. No cartoon, no "game asset" look, no visible shortcuts.

## Units and axes
- Runtime world unit **u = 1 metre at the ship's full scale**. Bottle is 1:900, so 1 u = 1.1111 mm real.
- glTF axes: X right, **Y up**, Z towards the default camera. **Ship's bow and bottle neck point to +X.**
- Still water plane y = 0. Bottle axis y = +14, z = 0. Desk top y = -32. Constants: `src/shared/bottle.js`.
- Default camera: in front (+Z), slightly above, ~300 u away, long lens (fov ~28°). Orbit is a full 360°, elevation 2°..60°. Viewer can zoom until the hull fills the screen (~1 cm of ship per pixel).
- Sun (window beam) comes from back-left: direction TO the sun = normalize(-0.62, 0.50, -0.60).
- Lamp (warm) sits on the desk, right-rear: about (+330, +130, -190) u from the origin.
- Wind blows from the port quarter/astern towards the bow, waves travel to +X and die on the bottle's shoulder.

## Ship "Halcyon"
Three-masted composite clipper, c. 1869 (Cutty Sark / Thermopylae family, not a copy). Ship-local origin: midship, centreline,
at the design waterline. World placement: ship origin rests at world (-4, 0, 0). 
LOA hull ~62, LWL ~56, beam 10.6, draught 5.4, sheer pronounced, jibboom tip at local x ≈ +47, spanker boom end ≈ -37,
main truck ≤ 42 above WL. Displacement from hydrostatics.

## Module ownership
| dir | what |
|---|---|
| `src/sim/` | water solver, ship rigid body, sail cloth, worker (+ `tests/`) |
| `blender/ship/` → `public/assets/ship/` | ship geometry, ropes, sail definitions, hydrostatics, hull SDF |
| `blender/room/` → `public/assets/room/` | desk, props, room, light bakes, panoramas |
| `src/render/`, `src/shaders/`, `src/ui/`, `src/main.js` | renderer, glass, water optics, weather, UI |
Do not edit files outside your own area. If a shared constant must change, say so in your final report instead.

## Light components (light-mix)
Room light transport is linear, so everything is baked separately per light at unit strength and mixed at run time with the
per-weather RGB weights in `src/shared/weather.js`:
`window` (soft skylight through the window, neutral white 6500K-ish), `sun` (direct beam through the window, white),
`lamp` (oil lamp / desk lamp, bake with white emission; the tint comes from weather.js... keep only a mild warm bias).

## Asset budget
Total download ≤ 50 MB: ship ≤ 20 MB, room ≤ 25 MB. Geometry with EXT_meshopt_compression, images WebP (no AVIF/HEIC/KTX).
