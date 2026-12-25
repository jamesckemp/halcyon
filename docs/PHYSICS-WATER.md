# HALCYON: the water (free-surface solver)

Code: `src/sim/water/` (plain ES modules, no DOM; Web Worker and node). Tests: `tests/water-*.test.js`.
Units: SI at full scale. g = 9.81 m/s2, rho = 1025 kg/m3, surface tension 0.074 N/m. x along the bottle axis
(base at x = -68, shoulder towards +x), z across, y up, still water at y = 0.

Every number in sections 8 to 10 was measured with the code as delivered (node 20, Apple M-series, one core
per process). Section 11 lists what is approximate or not physical. Nothing in this file is a design target
quoted as a result.

## 1. Equations

Irrotational, incompressible flow under a single-valued surface y = eta(x, z, t), in Zakharov's form
(Zakharov 1968; Craig & Sulem 1993) with the surface potential psi(x, z, t) = phi(x, eta, z, t):

    eta_t = (1 + |grad eta|^2) W - grad psi . grad eta                                         + S - sigma_z eta
    psi_t = -g eta - 1/2 |grad psi|^2 + 1/2 (1 + |grad eta|^2) W^2 + (T/rho) lap eta
            - p_a / rho - a . (x - x_c) - nu_b W - beta u*^2 d eta/ds                           + D

W = phi_y at the surface. `p_a` is the applied surface pressure (ship hull patches), `a = (ax, az)` the horizontal
acceleration of the bottle (tilt), `nu_b W` the absorbing pressure of the beach and of the limiter (sections 5, 6),
the `beta` term the wind (section 7), S and sigma_z the wall zones (section 4), D the breaking model (section 5).

Domain: rectangle x in [-68, 88], z in [-33.2, 33.2] with rigid vertical walls, uniform depth h = 16 m (mean depth
of the glass under the water plane). Default grid 192 x 96 cells (0.8125 m x 0.6917 m), cell centres
x_i = -68 + (i + 1/2) 156/nx, z_j = -33.2 + (j + 1/2) 66.4/nz, arrays indexed j*nx + i.

## 2. Discretisation

* **Basis.** Cosines in x and z (DCT-II on cell centres through a mixed-radix complex FFT, sizes 2^a or 3 2^a):
  the no-flux condition on the four walls is exact, derivatives are spectral.
* **Dirichlet-Neumann operator.** High-Order Spectral expansion about y = 0 (West et al. 1987; Dommermuth & Yue
  1987) to order M = 3 (option `order: 2`), with West's consistent truncation of the products, so that the scheme
  is the Hamilton system of the Hamiltonian truncated at fourth order in the wave slope:

      W1 = G0 psi,   phi2 = -eta W1,   W2 = G0 phi2 + eta lap(psi)...     (G0 = k tanh kh in mode space)

  Five forward/inverse transform pairs per evaluation at M = 3.
* **Dealiasing.** Circular truncation at k_c = pi (nx/2 - 1/2)/Lx (half rule: products up to fourth order are
  alias-free). 192 x 96: k_c = 1.923 rad/m, shortest resolved wavelength 3.27 m. 256 x 128: 2.568 rad/m, 2.45 m.
* **Time.** Linear part (exact finite-depth gravity-capillary dispersion omega^2 = (g k + T k^3/rho) tanh kh)
  integrated exactly by an integrating factor; nonlinear and forcing terms by third-order Adams-Bashforth, one
  evaluation per 1/60 s step (`integrator: 'rk4'` available). `step(dt)` sub-steps a larger dt in 1/60 s pieces.
* **Filter.** Each step both fields are multiplied by exp(-dt [6 (k/k_f)^12 + 2 nu k^2]); k_f = k_c unless the sea
  is high (section 6); nu = 0 except in a decaying sea (section 7). The energy it removes is accumulated in
  `diag.Efilter`.
* **Mass.** The k = 0 coefficient of eta is never changed by the solver (N_eta[0] = 0): the mean level is constant
  to round-off whatever the forcing (measured drift 0.0e+0 m, section 8).

## 3. Sub-surface fields

Velocity and dynamic pressure below the surface come from the potential on y = 0 continued downwards,
phi(y) = sum phi_q cosh k(y + h)/cosh kh, on four levels y = -1.6, -3.6, -6.4, -11 m (half horizontal resolution),
one level refreshed per step (each level is at most 4 steps = 67 ms old). `velocity(x, y, z)`, `pressure(x, y, z)`
and `sample` interpolate bilinearly in the plane and between the surface values and the levels in y.
p_dyn = -rho (phi_t + 1/2 |u|^2), without the hydrostatic part -rho g y; at the surface it equals rho g eta.

## 4. The sea: a numerical wave tank with wall zones (`sea.js`)

The commanded sea is a linear irregular directional wave field: JONSWAP (Hasselmann et al. 1973) times the TMA
depth factor (Bouws et al. 1985) in frequency, cos-2s (Mitsuyasu et al. 1975) around `windDir`, as about 1500 plane
waves on a wavenumber lattice of period 4 Lx by 4 Lz with random phases. Every component has its own frequency:
the field repeats neither in space inside the bottle nor in time.

A plane wave cannot exist next to a rigid wall. For a component Z exp i(k.x - om t) with normal wavenumber kn at a
wall (xi = distance from it) the zone holds

    eta* = Re Z E f(xi),   psi* = Re -i (g/om) Z E f(xi),   f = cos(kn xi) + i chi(xi) sin(kn xi)

chi rising from 0 at the glass to 1 over 9 m: a standing wave with an antinode at the glass (what a rigid wall
demands), the commanded travelling wave 9 m away, for waves leaving the wall (generation) and for waves running
into it (absorption) alike. This is an exact solution of the linear equations with the volume source
S = -(g/om) D(xi) Re Z E, D = G[chi sin] - (om^2/g) chi sin (the commutator of the Dirichlet-Neumann operator with
the window), which is computed per component by a 1-D transform, cut off at 16 m and rescaled so that its radiated
amplitude is exactly the commanded one (line-source integral). No velocity or pressure is prescribed anywhere.
In addition the zone relaxes eta towards eta* at sigma(xi) = 0.45 (1 - xi/16 m)^2 per second: zero for the
commanded sea, it removes about half of the amplitude of anything else that reaches the wall (taps, ship waves,
start-up transients). The side walls are commanded with 25 % reflection (mirrored partner components).

Zones: base wall and both straight side walls, fading out over x = 46 ... 60 m where the shoulder begins. In the
two heel corners of the box, which lie outside the glass, the forcing is switched off 0.5 to 2.5 m beyond the
glass and an absorbing pressure takes what arrives (no energy collects there).

**Shoulder.** For x > 46 m the absorbing pressure p = rho nu_b W (Cointe 1990; Clement 1996) rises with the
shoaling of the glass, nu_b = 6 m/s ((d0 - d)/(d0 + 1.5))^2 for local glass depth d below d0 = 9 m, and covers the
dry part of the box beyond the glass: waves fade out on the shoulder, there is no square edge.

**Spectral level.** If the Hs asked for needs a Phillips constant above alphaMax = 0.035 the level is held there
and the peak enhancement gamma raised instead (bisection, up to 40). Only the storm does: alpha needed 0.091,
gamma becomes 18.

**Weather changes.** `setSea` blends every parameter with a critically damped filter: 1.6 s for a rising sea,
which then has to travel in from the windward wall; for a falling sea (new Hs < 0.8 old) 5 s for the height and
10 s for wavelength, peakedness and spread, so that the commanded sea shrinks while it is still long.
`setSea(p, true)` starts from the developed commanded field instead, at the height of steepness kp Hs/2 = 0.3 at most
(the storm just reaches that). The tank is only about 3 by 1.4 storm waves wide, so a draw of random phases can fall well
short of its Hs at t = 0 (seed 5: 2.7 m of 4.6 m); such a start is scaled up to the target, by a factor 1.4 at most.

## 5. Breaking

* **Criterion.** On the front face (eta_t > 0.25 m/s) the ratio of fluid speed to front speed
  B = u_n / c_n = -(u_s . grad eta)/eta_t is evaluated in every cell (Barthelemy et al. 2018; Saket et al. 2017).
  Onset B > 0.5 where the slope exceeds 0.32, or slope > 0.70; a cell keeps breaking while B > 0.30 and slope >
  0.14 next to a breaking cell (the front is followed). Barthelemy's 0.85 holds for the fully resolved crest; the
  third-order, filtered face reaches lower values, and 0.5 is the value that puts the onset for a focusing wave
  group between S = 0.25 (no breaking) and S = 0.30 (breaks at the focus), the thresholds of Rapp & Melville
  (1990). The same onset was found at storm scale (lambda 17 - 78 m) on the bottle's resolution.
* **Dissipation.** Eddy viscosity nu = 0.0126 b c_n^3 / g in the breaking cells (form of Tian, Perlin & Choi 2010;
  b in 0..1 rises in 0.12 s, falls in 0.6 s), applied to eta and psi as a flux-form diffusion on the cell grid:
  the same amount leaves one cell and enters its neighbour, so mass and horizontal momentum are conserved exactly.
* **Output.** `breaking` = max(b c_n / 8 m/s, 0.6 * limiter), clipped to 0..1 (fourth channel of the field).

## 6. Regularisation (where the model stops being valid)

These act only on steep or extreme states; in the calm, fog, snow and breeze presets none of them is active
(`diag.guard` = 0, limiter 0).

1. **Adaptive filter cut-off.** k_f = min(k_c, 2 * 3.2 / Hs): the expansion about y = 0 needs k |eta| of order 1.
   Storm: k_f = 1.39 rad/m (shortest wave 4.5 m). The renderer's detail cascade starts at k = 2, so in the storm
   there is a gap 1.39 < k < 2 that neither fills. `water.kFilter` is exported for that purpose.
2. **Elevation cap in the operator.** In the products of the expansion eta is limited to +-4/k_f (smooth knee):
   crests higher than that are treated as that high. Found necessary after a blow-up at a wall antinode (4.5 m
   crest, storm, after 180 s).
3. **W3 guard.** The third-order vertical velocity is limited to |W1| + |W2| + 0.5 m/s; count in `diag.guard`
   (storm: 5 - 7 of the 60 steps per second on average over 500 s; rain: about 5 per minute).
4. **Limiter.** Where slope > 0.6 (ramp to 1.0), |dW/dt| > 1.1 g (to 1.8 g), W^2 > 16 g sigma_eta, or
   |eta| > 0.4 h, a state lm in 0..1 (instant attack, 0.25 s release, spread to the neighbours) adds grid-scale
   diffusion and the absorbing pressure p = rho lm (5 m/s + 1.5 |W|) W (Guignard & Grilli 2001 type).
5. **Ceiling.** The rate of rise of |eta| is ramped to zero between 0.4 h and 0.55 h (6.4 - 8.8 m): the surface
   cannot leave the range in which a uniform-depth model means anything. The volume not let up is returned
   through the mean level, i.e. spread over the whole surface.
6. **Fallback.** If a field becomes non-finite the state of at most 1/3 s earlier is restored at 70 %
   (`diag.resets`). It did not trigger in any run reported here; the tests fail if it does.

## 7. Wind, holding the sea state, tilt

* **Wind.** Sheltering pressure p/rho = beta u*^2 d eta/ds along the wind, beta = 0.04 (Plant 1982),
  u*^2 = Cd U10^2, Cd = (0.8 + 0.065 U10) 1e-3 (Wu 1982). At these fetches it is weak (storm: e-folding of the
  energy of the peak waves about 1000 s); the sea is made by the wavemaker.
* **Trim.** A slow integral controller (40 s mean of Hs in the ship's area, 60 s time constant) scales the
  wavemaker within 0.8 ... 1.25 (1.12 for a spectrum at alphaMax). What that cannot give is fed as a growth rate
  A w(k) of the modes around the peak (log-normal band, sigma_ln k = 0.35), A <= 0.02 1/s, PI-controlled. This is
  a relaxation to the target, 10 to 20 times stronger than physical wind input, and it is isotropic.
* **Saturated and rising seas.** The loops above are too slow for two cases. (1) The storm, whose spectrum is at
  alphaMax: breaking takes out more than the walls may send in, and the hull takes its share; with the ship in the tank
  the height settled at 3.2 - 3.9 m of 4.6. (2) A rising sea, which would have to travel in from the walls at the group
  velocity (4 - 5 m/s). In both the growth rate also answers the height of the whole tank (2 s mean, seiches excluded)
  directly: A = I + 0.5 ln(f Hs_target / Hs), 0 <= A <= 0.12 1/s, f = 1 for a settled saturated sea and 0.75 for a sea
  that is still rising or not saturated (so that breeze, rain, snow, fog and calm never feel it once developed). An
  e-folding time of 8 s for the height is some 100 times faster than wind does it: weather in the bottle is speeded up,
  the waves themselves are not. When the wind drops the growth is cut off within 1.5 s.
* **Decaying sea.** While the tank holds more than 1.3 times the commanded height a viscosity nu up to 0.1 m2/s
  acts (decay rate 2 nu k^2: 20 s for a 10 m wave, 6 min for a 48 m wave). Off in a steady or rising sea.
* **Tilt.** `setAcceleration(ax, az)` adds -a.(x - x_c) to psi_t; magnitude limited to 0.5 m/s2 (2.9 deg):
  the static set-up a x/g is then already +-4 m at the ends. The seiche modes (wavelengths over ~100 m, below
  every sea state) carry a friction on psi, decay time 40 s (Q = 5) growing with the seiche variance.
* **Tap.** `tap(x, z, s, r)`: pressure impulse of peak s * 3 kPa s with a Gaussian footprint of standard radius r
  (default 2.5 m). In a calm: s = 3, r = 2.5 gives a highest crest of 0.39 m after 2 s; s = 3, r = 5: 0.30 m; s = 6, r = 4:
  0.59 m, still 0.34 m after 5 s; s = 8, r = 5: 0.68 m. `Simulation.tap` limits s to 8 and r to 1 - 10 m.

## 8. Verification of the solver (`tests/water-core.test.js`, `tests/water-waves.test.js`)

| check | result |
|---|---|
| dispersion, 7 modes incl. shallow and capillary | worst phase-speed error 3.5e-8 (requirement 0.5 %) |
| slosh periods (bare tank) | (1,0) 25.33 s, (0,1) 11.53 s; modal response to a step of acceleration within 0.53 % |
| mass, 25 s with breaking, impulses, pressure patches, tilts | mean-level drift 0.0e+0 m |
| energy, 100 periods, no forcing | linear 1.4e-5; nonlinear ak = 0.15: M=3 AB3 2.1e-3, M=2 AB3 2.9e-3, M=3 RK4 2.4e-3 |
| sub-surface sampling of a linear wave | velocity within 1.7 %, dynamic pressure within 1.9 % of the surface amplitude |
| Stokes group ka = 0.151, 12 periods, depth 16 m | phase speed-up 0.985 %; theory 0.952 % (Stokes 1.141 % less 0.189 % return current of the group, Longuet-Higgins & Stewart 1962): 3.5 % apart. Second harmonic 1.040 of k a^2/2, phase-locked within 0.03 rad; (crest + trough)/(k a^2) = 1.073; set-down -1.62 mm (theory -2.41 mm) |
| point impulse (30 Pa s), t = 30 s, r = 50 - 98 m | rms deviation from the exact Hankel-integral solution (with wall images) 2.77 %; zero crossings within 0.036 pi of the stationary-phase value: ring radii within 0.26 % of c_g t, wavelengths 7 - 22 m |
| focusing group, S = 0.20 | no breaking flagged, energy change -0.27 % (filter) |
| focusing group, S = 0.35 (focus x = 230 m, t = 50 s) | breaking flagged only at x = 212 - 233 m, t = 39 - 48 s; energy lost 12.7 % (eddy viscosity 6.2 %, filter 3.0 %, rest unbooked); 0.2 % lost before t = 25 s |

Measured separately (not asserted): the filter alone, with the breaking model off, removes 1.8 % at S = 0.25, 4.7 %
at S = 0.30, 7.2 % at S = 0.35 and 12 % at S = 0.45 from that group: at this resolution a large part of the loss of
a steep group goes through the cut-off, not through the eddy viscosity. Total loss with the model on: 6.3 %
(S = 0.30), 12 % (0.35), 19 % (0.45); Rapp & Melville measured about 10 % (spilling) to 25 % (plunging).

The point-impulse comparison is done with a weak impulse because a tap of strength 1 (3 kPa s over 2.5 m) is
nonlinear near its centre for the first second.

## 9. Sea states in the bottle (`tests/water-preset-*.test.js`, `water-zones`, `water-weather`)

Seed 1, grid 192 x 96, statistics over the ship's area x in [-40, 43], z in [-20, 20], 130 s after 30 s of settling
(storm: after 20 s). Tp from the S^4 centroid of the Welch spectrum of 153 probe records; direction from the
mean energy flux -<eta_t grad eta>; "progressive" = |flux| / sqrt(<eta_t^2><|grad eta|^2>) (1 = one plane wave,
0 = standing).

| preset | Hs [m] (target) | Tp [s] (target) | direction (wind) | progressive | skewness (3 k sigma D+) | breaking area |
|---|---|---|---|---|---|---|
| calm   | 0.102 (0.10) +2.0 % | 4.55 (4.68) -2.7 % | 21.6 (24) | 0.80 | 0.012 (0.014) | 0 |
| fog    | 0.275 (0.28) -1.8 % | 4.15 (4.08) +1.5 % | 15.0 (20) | 0.80 | 0.036 (0.050) | 0 |
| snow   | 0.434 (0.45) -3.6 % | 3.97 (3.92) +1.1 % | 15.7 (22) | 0.80 | 0.065 (0.085) | 0 |
| breeze | 1.320 (1.35) -2.2 % | 4.30 (4.39) -2.0 % | 21.4 (26) | 0.79 | 0.170 (0.209) | 0.03 % |
| rain   | 1.839 (1.90) -3.2 % | 4.54 (4.68) -3.0 % | 21.4 (28) | 0.74 | 0.217 (0.260) | 2.1 % |
| storm  | 4.514 (4.60) -1.9 % | 5.64 (5.63) +0.2 % | 28.8 (30) | 0.57 | 0.353 (0.500) | 15.8 % |

* **Storm height.** The preset (Hs 4.6 m at lambda_p 48 m, Hs/lambda = 0.096, kp Hs/2 = 0.30) is steeper than the
  wavemaker alone sustains; the growth term of section 7 holds it. With the ship and her canvas in the tank, whole water
  plane, 20 - 300 s after loading, seeds 11, 5, 1, 2, 3, 12: 4.53, 4.48, 4.48, 4.52, 4.50, 4.53 m
  (ship's area 4.28 - 4.47 m; first 20 s 4.19 - 4.61 m). Largest roll 17.7 - 21.4 degrees, least clearance under the glass
  4.8 - 5.5 m, highest crest 5.6 m, no solver reset, no ship fault.
  Before the growth term answered the height directly the same runs gave 4.06, 3.25 and 3.77 m (seeds 11, 5, 1, 150 s).
* **Direction** is 2 to 7 degrees below the wind direction: the 25 % reflection of the side walls.
* **Skewness** is 0.71 - 0.86 of the narrow-band second-order value 3 k sigma D+ (Tayfun 1980), as expected for a
  directional sea of finite bandwidth (Fedele & Tayfun 2009: factor 1 - nu + nu^2, about 0.75).
* **Crest heights / Hs** (zero up-crossing crests of the probe records; Rayleigh / Tayfun in brackets):
  rain, exceeded by 10 %: 0.576 (0.536 / 0.586), by 1 %: 0.829 (0.759 / 0.859);
  storm, 10 %: 0.602 (0.536 / 0.632), 1 %: 0.845 (0.759 / 0.950). Kurtosis 2.7 - 3.0 in all presets.
* **Whitecap coverage** for comparison, Monahan & O'Muircheartaigh (1980), W = 3.84e-6 U10^3.41: rain (12 m/s)
  1.8 %, storm (26 m/s) 26 %, breeze (9.5 m/s) 0.8 %. Model: 2.1 %, 15 %, 0.03 %.
* **Wall zones**, rectangular tank, one component, amplitude / commanded: started from the target state, after
  100 s: lambda 20 m forward 1.000, backward 0.034; 48 m: 1.007, 0.013. From rest, 30 m, after 150 s: 0.989, 0.093
  (the start-up transient decays over minutes: backward 0.4 - 0.5 during the first minute). A free 20 m packet is
  reflected by a zone wall with amplitude ratio 0.41 (12 m: 0.32, 48 m: 0.50, measured earlier).
* **Weather changes** (seed 1, no ship). calm -> storm, Hs of the ship's area every 5 s: 0.26 1.45 3.97 6.03 5.27 5.15
  4.83 4.27 4.45 4.36 4.42 4.58 m (the first group arrives in step and stands 30 % above the mean); largest change in one
  step 1.9 cm. storm -> calm: 4.54 3.47 2.37 1.82 m, then 1.14 m (mean of 20 - 50 s) with zero-crossing period 4.89 s
  against 4.05 s of the calm sea itself, then 0.28 0.17 0.11 0.09 0.11 0.11 m. With the ship, whole water plane, calm ->
  storm after 5, 10, 15, 20 s: 1.2 2.8 3.9 4.8 m (seed 11), 1.2 2.9 3.8 4.8 (5), 1.0 2.2 3.5 4.7 (1), then 4.0 - 5.1 m.
* **Reported height.** `stats.Hs` of the simulation (log line, light, sound) is 4 x rms of eta over the whole water plane,
  every 0.1 s, smoothed over 4 s. `water.Hs`, a 12 s mean of the ship's area, is only the solver's own. After storm ->
  calm (seed 1), real / reported every 10 s: 2.9/3.7 1.7/2.1 1.0/1.2 0.6/0.8 0.27/0.40 0.19/0.26 m.

### 9.1 Spray events (`src/sim/dynamics/spray.js`)

The surface is single-valued and throws no water; spray is a list of launch events for the renderer, without feedback on the
sea. **Layout:** 7 floats per event, [x, y, z, vx, vy, vz, amount]: world position in m, launch velocity in m/s, amount
0..1 (1 = about 2 m3 of water). One layout for all sources; `frame.spray` holds `frame.sprayCount` events, those since
the last frame, at most SPRAY_MAX = 224. After a long `advance` only the last three steps deliver.

* **Spindrift** (`crests`). Every step each 37th cell is looked at (random phase, 498 cells). Where the breaking model has
  b c_n / 8 m/s > 0.25 the event climbs to the crest of that face and leaves with 0.5 - 0.8 of the local gusty wind at 10 m,
  1 - 2.5 m/s upwards, amount 0.06 - 0.3. Probability rises from 0 at 13 m/s of wind to 1 at 24 m/s, so rain and breeze
  throw none. None from under the ship, within 2 m of the glass, or where the drops would be in the glass within 0.4 s. A patch of
  12 m throws at most 30 a second, all of them at most 128 a frame, so that one breaker cannot use up the budget.
* **Hull.** Slams of the flared ends and seas running up the side, from the relative velocity of the strips. The amount is
  the strip estimate times 5 at the bow, 1.5 under the counter and 3 along the side: chosen by eye, not derived. A large
  splash is split into up to 6 jets.
* Storm, seed 11, 60 s: 292 spindrift events a second, horizontal speed 11.3 / 16.9 / 24.0 m/s, upwards 1.1 / 1.8 / 2.4 m/s, amount
  0.08 / 0.13 / 0.21 (5, 50, 95 %); 307 hull events a second. Per step: median 7, 95 % 31, most 76 of 224.

## 10. Robustness and cost

* `tests/water-chaos-1..4`: 4 x 150 s of storm with random taps (0.3 - 2.5 strength, anywhere in the box), tilt
  requests up to 1.1 m/s2 (steps and ramps), a moving 18 kPa pressure patch and weather flips including bursts
  0.3 s apart: no non-finite value, no fallback, mean-level drift 0.0e+0 m, largest |eta| 7.5 - 7.8 m (ceiling),
  largest slope 1.07 - 1.26, largest surface speed 7.7 - 8.5 m/s.
* Outside the test suite, final code: 8 such runs of 200 s (seeds 41 - 48; largest |eta| 8.06 m, slope 1.21,
  surface speed 8.8 m/s), 4 storms of 500 s, rain 500 s (Hs 0.990 of target), breeze 300 s (0.973): 0 fallbacks.
  Earlier revisions of the same regularisation: 16 more chaos runs (47 simulated minutes), 9 storms of
  500 - 600 s: 0 fallbacks. Before the elevation cap, the ceiling and the quadratic limiter were added the storm
  failed about once per 1000 s and the chaos run in 3 of 8 seeds; the test history is the reason for section 6.
* Frame cost (step + exportField + 40 surface/velocity/pressure samples), one core: 192 x 96: calm 2.44 ms,
  breeze 2.64, rain 2.70, storm 2.73 (p99 3.04, largest 4.3); during a storm -> calm change 2.85 ms mean with
  one frame of 8.0 ms. 256 x 128: 4.3 - 4.8 ms. Construction 84 ms.
* The whole suite (14 files, 21 tests) takes 41 s wall clock with `node --test tests/water-*.test.js` because the
  files run in parallel processes; it is 460 CPU-seconds, about 8 minutes on a single core.

## 11. What is approximate or not physical

1. **Geometry.** Uniform depth 16 m; the glass is a rectangle with vertical walls. No refraction or shoaling by
   the curved glass except through the absorbing pressure on the shoulder. The punt is ignored. The heel corners
   of the box outside the glass are part of the numerical tank.
2. **Single-valued surface.** No overturning, spray or air entrainment; breaking is an eddy viscosity. Crest
   velocities of the resolved surface stay below the true ones (hence the calibrated onset 0.5 instead of 0.85).
3. **Order and resolution.** M = 3; shortest wave 3.27 m, 4.5 m in the storm. Steep groups lose energy through
   the filter as well as through the breaking model (section 8). The energy book-keeping of the breaking model
   (`diag.Ebreak`) is of leading order and leaves 3 - 5 % of the initial energy of a breaking group unaccounted.
4. **Storm.** Held at its nominal Hs by the growth controller, not by the wind; spectrum peakedness is raised to 18 to stay
   under the saturation level; Hs wanders by +-15 %.
5. **Holding Hs.** Wavemaker trim and the amplified, isotropic growth term are controllers, not physics. In the
   storm the growth term lowers the progressive index (0.57 against 0.74 - 0.80): the sea looks confused, more than an
   open one. The quick growth of a rising sea compresses hours into seconds.
6. **Walls.** Partial reflection is designed: 25 % commanded at the side walls, about 0.3 - 0.5 for waves that
   are not commanded, so 20 - 34 % of the motion in the ship's area is standing. The corner cells use a product
   form of the two wall solutions that is exact only to leading order (deviation from the target 1.4 - 4.4 % rms).
7. **Decay into swell** is produced by the slower blending of wavelength and by the decay viscosity (section 7),
   not by a spectral dissipation model; it lasts about a minute.
8. **Seiche friction, tilt limit, limiter, elevation cap, ceiling, W3 guard** (sections 6, 7) are engineering
   devices. With large tilts in a storm the surface reaches the 0.4 - 0.55 h ceiling at the walls; results there
   are bounded, not accurate. The real bottle's curved glass would carry a transverse slosh as a pendulum without
   wall jets.
9. **Instant start** is a linear superposition, scaled up if the draw of phases is low; the first waves of a storm break it in.
10. **Sub-surface levels** are up to 67 ms old and continued from y = 0, not from the moving surface.
11. **Statistics** are those of one realisation in a basin 3 by 1.4 peak wavelengths wide (storm): 130 s means of
    Hs scatter by several per cent between seeds.

12. **Spray** (section 9.1) is a rule of thumb on top of the breaking model: no volume is taken from the sea.

## 12. References

Barthelemy, Banner, Peirson, Fedele, Allis, Dias (2018) J. Fluid Mech. 841. Bouws, Guenther, Rosenthal, Vincent
(1985) J. Geophys. Res. 90 (TMA). Clement (1996) J. Comput. Phys. 126. Cointe (1990) in Engineering Analysis with
Boundary Elements 7. Craig & Sulem (1993) J. Comput. Phys. 108. Dommermuth & Yue (1987) J. Fluid Mech. 184.
Fedele & Tayfun (2009) J. Fluid Mech. 620. Guignard & Grilli (2001) Proc. ISOPE. Hasselmann et al. (1973)
JONSWAP. Longuet-Higgins & Stewart (1962) J. Fluid Mech. 13. Mitsuyasu et al. (1975) J. Phys. Oceanogr. 5.
Monahan & O'Muircheartaigh (1980) J. Phys. Oceanogr. 10. Plant (1982) J. Geophys. Res. 87. Rapp & Melville (1990)
Phil. Trans. R. Soc. A 331. Saket, Peirson, Banner, Barthelemy, Allis (2017) J. Fluid Mech. 811. Seiffert &
Ducrozet (2018) Ocean Dynamics 68. Tayfun (1980) J. Geophys. Res. 85. Tian, Perlin, Choi (2010) J. Fluid Mech. 655.
West, Brueckner, Janda, Milder, Milton (1987) J. Geophys. Res. 92. Wu (1982) J. Geophys. Res. 87.
Zakharov (1968) J. Appl. Mech. Tech. Phys. 9.

Volume, page and venue details were written from memory and not checked against the sources.
