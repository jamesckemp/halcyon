# Ship, canvas and wind: what is computed

Code: `src/sim/dynamics/*`, `src/sim/worker.js`, `src/sim/client.js`. Tests: `tests/dynamics-*.test.js`.
Everything is at the ship's full scale in SI units. World axes: X towards the cork, Y up, Z starboard at zero yaw, still water at y = 0.
Body axes have their origin amidships on the design waterline; the centre of gravity is *not* the origin.
Angles: pitch > 0 is bow up, roll > 0 is starboard down.

Numbers marked **[m]** were measured by the test-suite or the probes described in section 8, they are not design targets.

## 1. Rigid body

State: position of the body origin, attitude quaternion, velocity `nu = (u,v,w,p,q,r)` in body axes at the origin. Each 1/60 s step solves

    (M_rb + A(t) + dt B(t)) nudot = F_fk+hs + F_gravity + F_strip + F_slam + F_visc + F_wind + F_rig + F_mooring - C_rb(nu) nu

a dense 6x6 system. Added mass `A` and the linear damping `B` are treated implicitly, so the step is stable although the added
mass in heave is about as large as the ship. `C_rb` holds the full Coriolis and centripetal terms with the off-origin centre of gravity.

* **Mass** is the displacement of the modelled hull: `m = rho V`, V by exact integration of the panels below the design waterline.
* **KG** follows from the requested metacentric height: `KG = KB + BM - GM`, GM = 1.05 m from `hydro.json` `suggested` (default 1.0 m without it).
* **Radii of gyration** 4.03 m in roll, 14.29 m in pitch and yaw, from the same block (defaults 0.385 B, 0.25 LWL).
* **Windage** of hull, spars and rigging from the measured areas in `hydro.json` `windage`: Cd 1 on the hull, 1.1 less mutual shelter (0.8 net) on rigging and spars.

### 1.1 Hydrostatics and Froude-Krylov force (nonlinear)

The hull is resampled to at most 43 stations of 15 points a side, closed by deck, transom and stem panels. Every step each vertex gets
its depth below the local wave surface and a total pressure; triangles crossing the surface are clipped, and the linear
pressure is integrated exactly over the wet part (force and moment). Wave pressure is taken from the water solver at four depths
(0, 1.6, 3.6, 6.4 m), interpolated, and stretched to the instantaneous surface (Wheeler 1970). Pressure is zero at the surface by
construction, so there is no force from dry plating and buoyancy is exact in still water at any heel, trim and draught, including a submerged rail.

### 1.2 Added mass, wave damping, diffraction: strip theory

`section2d.js` solves the two-dimensional radiation problem for the actual sections with Frank's (1967) close-fit source method: line
sources on the section contour with the deep-water free-surface Green function (Wehausen & Laitone 1960), kernel integrals done
analytically or by the exponential integral. Result: added mass and damping in sway, heave, roll and the sway-roll coupling, per station,
tabulated over frequency at start-up. Checked against the semicircle (Ursell 1949): within 0.03 of the published coefficients, and
damping equals radiated wave energy within 2 % **[m]**.

At run time the coefficients follow the instantaneous immersion (heave with (b/b0)^2, sway and roll with (d/d0)^2). They act on the velocity
and acceleration *relative to the water* at the section's effective depth, which gives diffraction by the relative-motion principle
(Salvesen, Tuck & Faltinsen 1970, long-wave form). Coefficients are taken at one representative frequency, the peak of the sea (0.8-1.6 rad/s);
roll uses 0.8 rad/s. There is no convolution (Cummins) memory.

**Slamming**: rate of change of the vertical added mass, `f = -(da/dt) w_rel` for entering sections only (von Karman momentum theory).

### 1.3 Viscous terms

* cross-flow drag per section in sway/yaw: `0.5 rho 1.15 d |w| w` at mid draught (hull, keel, deadwood, rudder), also the main source of roll
  damping at large yaw/sway rates; heave 0.5 rho 0.7 b;
* roll: linear 2.2 % of critical plus a quadratic eddy/keel term, in the manner of Ikeda-Himeno, tuned to 5-6 % equivalent damping at 5 deg;
* surge: ITTC-like friction plus form drag, 0.5 rho 780 m2 0.009.

### 1.4 The invisible mooring

The ship is hove to inside a bottle; a real one would drift out of it. A soft spring to the home position (-4, 0, 0) with natural
periods 42 s (surge), 38 s (sway), 46 s (yaw), 16 % damping, stiffening with (1 + r2/3.5 m2). It is ten times slower than the wave
motion, so it takes up mean wind and drift force without holding the ship against the waves. This force is not physical and is the only one that is not.
A fender of 0.4 MN/m starts 1.2 m before any spar would touch the glass. It never engaged in any run reported here **[m]**.

## 2. Ship and sea act on each other

The ship pushes the sea with a pressure patch over its waterplane (`coupling.js`): relative immersion, strip reactions (inertia, damping,
slam) and an antisymmetric part for sway (a horizontal force X at wave number k radiates like a vertical dipole X/k), reduced by
exp(-kT/2) mode by mode, because the hull works at depth and hardly touches short waves, and band-limited to > ~9 m (`OwnField.smooth`).
The pressure is extrapolated one step ahead: applied late, it would do work on the waves (it did: a calm grew to 1 m in minutes).

The force of the ship's own waves on the ship is already in the strip coefficients. If the hull also read its own waves from the water
solver, that force would count twice. `ownfield.js` therefore integrates the *linear, open-water* response to the same patch
(cosine modes, exact oscillators, absorbing rim) and the hull reads `water - own`. What remains is the incident sea, its nonlinearity,
and everything that comes back from the glass, including the ship's own wake.

Radiated wave energy divided by strip-theory work, forced motion in an open tank, omega = 0.9 / 1.2 / 1.5 rad/s: heave 1.41 / 0.98 / 0.52,
pitch 0.94 / 1.30 / 0.75, roll 0.29 / 0.76 / 0.86, sway 0.37 / 0.43 / 0.39. Heave and pitch wakes are thus right within about 50 % in energy
(25 % in height), waves made by swaying are about 0.6 of their proper height. This is the least accurate part of the model; the direct
radiation force on the hull does not depend on it (that comes from the strips); the waves seen around her and their echo from the glass do.

## 3. Wind

`wind.js`. Mean profile (y/10)^0.11 over the sea. Longitudinal gusts: 22 modes with the Kaimal (1972) spectrum, wavelengths 5-700 m,
sigma_u = 0.4 gust U so that the 3 s gust is about U (1 + gust); lateral and vertical components 0.75 and 0.45 sigma_u.
Turbulence is frozen and carried downwind at the mean speed (Taylor), so a gust reaches the mizzen first and runs forward along the ship.
The five longest modes are skewed: steep arrival, slow decay, i.e. gust fronts. Weather changes relax with a 7 s time constant.

Every sail samples the field at 3x3 points, subtracts the ship's own motion there (the royals of a rolling ship see several m/s of
apparent wind), and is sheltered by the sails upwind (velocity deficit up to 0.36 exp(-s/40 m) per sail, widening wake).

## 4. Canvas

`cloth.js`, `rig.js`. Structured grid, 15-22 x 12-20 vertices, cells of about 0.85 x 0.65 m, one grid per sail in ship-local coordinates;
the ship's acceleration, rotation and Coriolis terms enter as body forces.

* **Integrator**: XPBD (Macklin et al. 2016) with 3-14 substeps per frame, more in strong wind.
* **Stretch**: weft and warp threads are chains, each solved in one pass with a direct tridiagonal solve of the XPBD system (after Deul
  et al. 2018 for rods). Sheets are the last link of the chain that ends in the clew. EA 320/420 kN/m (fore-and-aft 640/840), boltropes 6x stiffer.
  No. 1 flax canvas: 0.95 kg/m2 square sails, 0.75 fore-and-aft.
* **Buckling**: slack threads carry nearly nothing; the change from taut to slack is spread over 0.6 % strain, which removes chatter.
* **Shear** through cell diagonals with weave locking beyond 2 %; **bending** 2 N m for bare canvas (fore-and-aft 1.6, x15 when frozen, x2.2 wet). Square sails use 20 N m (+30 % wet,
  +150 % frozen): doubled seams every 0.6 m, linings and bands are stiffer than bare cloth, and on threads 0.9 m apart a slack sail would otherwise pleat from thread to thread.
* **Belly** is cut in: weft 6.5 % and warp 4 % longer than the flat outline for courses and upper topsails, 4.7 / 2 % for topgallants and royals, 4.4 / 8 % for the shallow lower
  topsails (more weft than the short sheets can pull out stands in the sail as pleats), 0.8 / 0.6 % for fore-and-aft sails, as a sailmaker allows slack cloth and roach (Kipping 1847). The camber is a result, not an input.
  The extra weft tapers off towards the foot (70 % of it left there, 30 % on lower topsails) and the foot rope is 30x stiffer than a thread, so the foot sets as a
  shallow arch between the clews and is not blown up into a crescent.
* **Air pressure** on each cell: `q (3 sin a / (1 + 1.35 |sin a|))` on the velocity normal to the moving cell, plus tangential friction 0.02. This is the
  thin-aerofoil/bluff-plate blend: ~3 sin a at small incidence, ~1.28 broadside. Lift and drag follow from the shape; there is no wake solver.
  Air carried along by the cloth: 2 kg/m2.
* **Turbulence** on the canvas: large eddies over the belly and a faster shiver at the leeches, convected at the local wind speed, amplitude proportional to q.
* **Attachment**: square sails bent to the jackstay (fixed), clews on chain sheets of limited length to the yard below, courses to tack and sheet; staysail and jib
  luffs on their hanks; spanker on gaff and mast hoops, loose foot, clew outhaul.
* **Masts and yards**: the canvas is kept on the forward side of its mast and of its yard. The jackstay stands 18 deg forward of the top of the yard, so the head hangs clear.
* **Tops, stays, shrouds**: `sails.json` lists per sail the few parts it can touch (`contacts`: capsule `a, b, r`, `side` = the free side). They act as one-sided capsules
  while the sail is set and are let go when it is taken in.
* **Ensign and spanker**: the ensign looks at the spanker canvas once per tick and stays to leeward of it.
* **Headsail cut**: the jibs in `sails.json` are 2.4-3 m wide on a 22-24 m luff. A headsail narrower than 0.2 of its luff is recut on loading
  (`recutJib`): width 0.27 of the luff, nearly level foot, clew eased 17 deg to leeward; areas become about 71-86 m2. Luff, head and tack stay.
  The sheet ropes follow through their `dynamicEnd`. Properly cut sails in the file are left alone.
* **Rain** adds 45 % mass and stiffens the cloth in 12 s, drying takes 45 s. **Frost** adds 35 % mass and stiffens it.

### 4.1 Setting and taking in

Sheets are let go, clewlines, leechlines, and buntlines hoist clews, leeches, and foot to the yard, the canvas is gathered to the
furled bundle. 8 s per sail; masts and yards start one after the other. At fraction 0 the entry is flagged `furled`, its cloth sleeps and
the renderer shows the furled mesh. Jibs run down the stay with their hanks to the length of the furled bundle, whose ends are `furlTo` in `sails.json`, the spanker is brailed up to its standing gaff and mast.

Groups with a fraction between 0 and 1: a ship with split topsails does not reef, she takes the upper topsails in. `topsails 0.6` therefore
keeps the lower topsails whole and stows the upper ones, `headsails 0.5` keeps the two inner ones of four. This is what the split
topsail (Howes, c. 1854) was invented for. A group with a single sail uses the fraction directly.

### 4.2 Flags

Same cloth at 0.17 kg/m2. The travelling wave is driven by a convected pressure pattern of frequency 0.42 V / fly
(Taneda 1968, Shelley & Zhang 2011) and moves through real cloth dynamics; limp below ~2 m/s. Without the pattern a sheet at this
resolution would fly almost straight: vortex shedding is imposed here, not resolved.

## 5. Spray events

`spray.js`: bow and counter slams (relative entry speed > 1.15 m/s at the bow, > 1.4 m/s at the stern, on flared sections), seas running up the side, water over the rail, seas
running into the glass at speed. Launch velocities scale with the relative water speed. `stats.green` is the length of rail under water / LWL.
Spindrift: breaking crests in a gale. It may fill the first 128 (`CREST_MAX`) of the 224 places a frame has, the rest stays free for the slams.

## 6. Clock and protocol

`host.js` (platform-free), `worker.js` (Worker), `client.js` (main thread). Fixed step 1/60 s. If the machine falls behind, at most 3 steps are made per
wake-up and the rest is dropped (slow motion instead of a spiral). `advance(seconds)` steps deterministically; the same seed gives the same state bit for bit.

## 7. Approximations worth knowing

1. Strip theory: no three-dimensional end effects, no forward speed (she is hove to), one frequency for the coefficients, no memory integral.
2. Diffraction by relative motion at one point per station; beam seas shorter than the beam are overestimated by the section average.
3. The hull patch in the water solver is a pressure on the free surface, not a body boundary condition. The water surface continues under the hull; the renderer must cut it out.
4. No green-water dynamics on deck, no water weight on deck.
5. No resolved airflow. Sheltering, leech shiver, and flag waves are prescribed patterns driven by the local wind.
6. Yards are fixed to the ship (braced for the port quarter). They do not brace round when the wind direction changes, all presets blow within 10 deg of each other.
7. Bottle tilt is limited to 0.4 m/s2 (0.04 g). The solver's wall absorbers turn a *permanent* sideways tilt into a slow current (0.13 m/s at 0.3 m/s2) that carries the ship about 2 m; brief tilts do not show it. The tank's sub-surface pressure lacks the tilt term, `coupling.js` adds it.
8. Square sails collide with their own mast and yard and with the parts listed for them in `sails.json`, not with one another. Running rigging does not collide: its leads are laid clear of the canvas
   in `blender/ship/06_rig.py`. In a calm three clewlines touch the leech rope just above the clew.
9. The mooring.

## 8. Measurements

All on the modelled ship (`public/assets/ship`) unless noted, Apple M-series, other jobs running. Volume by panel integration 1518.4 m3 against
1520.6 m3 measured independently on the mesh by the modeller (0.15 %); mass 1556 t; KB 3.35, BM 1.86, KG 4.16 m above keel.

| natural period | open water | coupled in the tank |
|---|---|---|
| heave | 4.91 s | 4.92 s |
| pitch | 5.04 s | 5.00 s |
| roll | 8.68 s | 8.67 s |

Roll decay from 5 deg: peaks 4.9, 3.5, 2.5, 1.8, 1.3 deg (5.4 % of critical). Beam-sea roll / wave slope at 0.5, 0.65, 0.75, 0.85, 1.1 rad/s: 1.9, 4.3, 6.7, 2.3, 0.6.

Whole system with the real water solver, 4 min per weather (storm: 10 min, seeds 1 and 7):

| | Hs m | heel deg | roll sd / max deg | pitch rms / max deg | offset m | clearance m | ms per 1/60 s: water + ship + canvas |
|---|---|---|---|---|---|---|---|
| calm | 0.11 | 0.0 | 0.03 / 0.1 | 0.06 / 0.2 | 0.0 | 8.4 | 3.3 + 0.1 + 2.2 |
| fog | 0.31 | 0.2 | 0.06 / 0.4 | 0.09 / 0.2 | 0.2 | 8.3 | 3.0 + 0.1 + 1.3 |
| snow | 0.48 | 0.4 | 0.09 / 0.8 | 0.13 / 0.3 | 0.4 | 8.3 | 3.0 + 0.1 + 1.5 |
| breeze | 1.49 | 2.7 | 0.53 / 4.5 | 0.60 / 1.5 | 2.3 | 8.1 | 3.1 + 0.1 + 2.5 |
| rain | 2.03 | 3.1 | 0.92 / 5.9 | 1.03 / 2.4 | 2.6 | 7.9 | 3.7 + 0.1 + 2.6 |
| storm | 4.5 | 6.6 | 3.8-4.3 / 17.7-21.4 | - / 8.7 | 5.5 | 5.4 | 4.8 in total |

Hs is the running value at the end of the run (in the storm: the mean over the whole basin, 4.48-4.53 m across seeds); the offset in the four-minute runs is the surge maximum, in the storm the horizontal distance from home. "Water" includes about 0.5 ms for the coupling.
Storm: rail under water 2-5 % of the time, about 600 spray events/s of which about 290 are spindrift, no numerical fault. The lowest clearance in the coupled storms is 4.8 m;
on open Airy seas without the sheltering walls (Hs 4.8 m, 10 min) 3.2 m, roll 21 deg.
Ten minutes of storm, calm, rain, snow and fog in turn with taps of strength 1-3 every 4 s and tilting: no fault, roll max 21.6 deg, clearance 5.2 m. The sails take 3-5 ms while canvas is being handled in quick succession.

Canvas after 5-7 s: 99th percentile stretch 0.3-1.5 %, largest single edge 5.2 % (snow; 0.9-4.2 % elsewhere); draught of the square sails (median) calm 4.6, fog 7.0, snow 8.7, breeze 11.2,
rain 11.4, storm 11.1 % of the chord; clews within 6 cm of the end of their sheets; frame-to-frame second difference 0.27 mm rms (no jitter). Flag waves run at 5.7 m/s in 9.5 m/s of wind.

Contact, coupled run, seed 11, samples at 2, 5 and 8 s: no canvas in a yard in any weather (at most one grid point in a top, calm). The middle of the foot
stands above the clews by 32-34 % of the hoist on lower topsails, 26-35 % on topgallants and royals in the breeze.
Folds, coupled run, samples at 6, 14, 20 and 30 s, depth of the deepest groove against the threads on its two sides, worst sail: storm 0.00, breeze 0.18, rain 0.19, snow 0.19,
fog 0.24, calm 0.31 m; the lower topsails have none in breeze, rain and storm. No canvas comes nearer than 0.10 m to a stay it could cross (calm; 0.15 m in the breeze). The rig takes 1.4-3.0 ms per tick.

Browser (Chrome, module worker): ready 2.5 s after start, 360 frames in 6.0 s for 362 displayed, time never ran backwards, 5.0 ms per step.

`node --test tests/dynamics-*.test.js`: 31 tests, 73 s on a busy machine.

## References

Archimedes and Bouguer aside: W. Frank, *Oscillation of cylinders in or below the free surface of deep fluids*, NSRDC 2375 (1967). F. Ursell, *On the heaving motion of a circular
cylinder on the surface of a fluid*, QJMAM 2 (1949). J. V. Wehausen & E. V. Laitone, *Surface Waves* (1960). N. Salvesen, E. O. Tuck & O. Faltinsen, *Ship motions
and sea loads*, SNAME 78 (1970). O. M. Faltinsen, *Sea Loads on Ships and Offshore Structures* (1990). J. D. Wheeler, *Method for calculating forces produced by irregular
waves*, JPT 22 (1970). Y. Himeno, *Prediction of ship roll damping - state of the art*, Univ. Michigan 239 (1981). T. von Karman, *The impact on seaplane floats during
landing*, NACA TN 321 (1929). J. C. Kaimal et al., *Spectral characteristics of surface-layer turbulence*, QJRMS 98 (1972). M. Macklin, M. Mueller & N. Chentanez, *XPBD*,
MIG (2016). C. Deul, T. Kugelstadt, M. Weiler & J. Bender, *Direct position-based solver for stiff rods*, CGF 37 (2018). S. Taneda, *Waving motions of flags*, J. Phys. Soc. Japan 24 (1968).
M. J. Shelley & J. Zhang, *Flapping and bending bodies interacting with fluid flows*, ARFM 43 (2011). R. Kipping, *The Elements of Sailmaking* (1847).
