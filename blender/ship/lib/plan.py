# General arrangement + sail/rig plan of the Halcyon: every number other stages share lives here.
# Frame: x forward, y up from the design waterline, z starboard.  P = port (-z), S = starboard (+z).
import numpy as np, math
import hullform as hf
from geo import unit

WIND_DEG = 26.0                       # wind blows TOWARDS +x rotated 26 deg to +z (from the port quarter)

# ------------------------------------------------------------------ masts
class Mast:
    def __init__(s, name, xd, rake, k, top, cap, hounds, tcap, tg, roy, truck, topw):
        s.name, s.xd, s.rake, s.k = name, xd, math.radians(rake), k
        s.yd = float(hf.y_dc(xd))
        s.top, s.cap, s.hounds, s.tcap, s.tg, s.roy, s.truck, s.topw = top, cap, hounds, tcap, tg, roy, truck, topw
        s.dxt = 0.50 * k               # topmast axis forward of the lower mast axis
        s.dxg = 0.81 * k               # topgallant/royal pole forward of the lower mast axis
        s.head = 0.25 * k              # half side of the square lower masthead
        s.thead = 0.15 * k             # half side of the square topmast head
    def spar_dx(s, y): return 0.0 if y <= s.top else (s.dxt if y <= s.hounds else s.dxg)
    def spar_r(s, y): return s.r_lower(y) if y <= s.top else (s.r_topmast(y) if y <= s.hounds else s.r_tg(y))
    def sax(s, y, dx=0.0, z=0.0):
        """axis point of whichever spar stands at height y (lower mast, topmast or topgallant pole)"""
        return s.ax(y, dx=s.spar_dx(y) + dx, z=z)
    def ax(s, y, dx=0.0, z=0.0):
        """point on the mast axis at height y (dx = offset forward, z athwartships)"""
        return np.array([s.xd - (y - s.yd) * math.tan(s.rake) + dx, y, z])
    def up(s): return np.array([-math.sin(s.rake), math.cos(s.rake), 0.0])
    # radii
    def r_lower(s, y):      # lower mast radius
        t = np.clip((y - s.yd) / (s.top - s.yd), 0, 1)
        return s.k * (0.40 - 0.07 * t ** 1.5)
    def r_topmast(s, y):
        t = np.clip((y - s.top) / (s.hounds - s.top), 0, 1)
        return s.k * (0.235 - 0.045 * t)
    def r_tg(s, y):
        t = np.clip((y - s.hounds) / (s.truck - s.hounds), 0, 1)
        return s.k * (0.155 - 0.095 * t ** 0.9)

#            name      xd    rake   k     top   cap   hounds tcap   tg    roy   truck  topw
FORE = Mast('fore',   16.4,  3.0, 0.97, 15.9, 19.6, 27.3, 29.3, 32.7, 36.9, 38.8, 1.70)
MAIN = Mast('main',   -1.6,  4.0, 1.00, 17.0, 20.9, 29.2, 31.3, 35.0, 39.6, 41.6, 1.78)
MIZ  = Mast('mizzen', -15.6, 5.0, 0.82, 14.3, 17.4, 23.7, 25.4, 28.3, 31.7, 33.4, 1.42)
MASTS = [FORE, MAIN, MIZ]

# ------------------------------------------------------------------ yards
BRACE = {'course': 24.0, 'lower_topsail': 22.5, 'upper_topsail': 21.0, 'topgallant': 19.5, 'royal': 18.0}
class Yard:
    def __init__(s, mast, kind, y, length, dia, fwd):
        s.mast, s.kind, s.y, s.L, s.dia, s.fwd = mast, kind, y, length, dia, fwd
        s.id = mast.name + '_' + kind
        b = math.radians(BRACE[kind])
        s.d = np.array([-math.sin(b), 0.0, math.cos(b)])          # port -> starboard along the yard
        s.f = np.array([math.cos(b), 0.0, math.sin(b)])           # forward normal of the sail
        s.c = mast.ax(y, dx=fwd)
    def pt(s, t, up=0.0, fwd=0.0):
        """point at fraction t in [-1 (port arm end), +1 (starboard arm end)] of the half length"""
        return s.c + s.d * (t * s.L / 2) + np.array([0, up, 0]) + s.f * fwd
    def r(s, t):
        """radius: parallel over the slings, tapering to ~0.45 at the yardarm"""
        t = np.abs(t)
        return 0.5 * s.dia * (1 - 0.55 * np.clip((t - 0.12) / 0.88, 0, 1) ** 1.6)

def _yards(m, ys, Ls, dias, fwds):
    kinds = ['course', 'lower_topsail', 'upper_topsail', 'topgallant', 'royal']
    k = m.k
    fwds = [1.02 * k, m.dxt + 0.235 * k + dias[1] / 2 + 0.30, m.dxt + 0.20 * k + dias[2] / 2 + 0.06,
            m.dxg + 0.13 * k + dias[3] / 2 + 0.05, m.dxg + 0.085 * k + dias[4] / 2 + 0.04]
    return {k: Yard(m, k, y, L, d, f) for k, y, L, d, f in zip(kinds, ys, Ls, dias, fwds)}
YARDS = {
    'fore': _yards(FORE, [14.5, 20.25, 26.4, 31.95, 36.3], [22.6, 19.8, 18.0, 14.0, 10.8], [0.54, 0.44, 0.38, 0.29, 0.21], [1.02, 0.80, 0.52, 0.40, 0.30]),
    'main': _yards(MAIN, [15.5, 21.55, 28.3, 34.25, 39.0], [23.4, 20.4, 18.6, 14.6, 11.2], [0.56, 0.46, 0.40, 0.30, 0.22], [1.05, 0.82, 0.54, 0.41, 0.31]),
    'mizzen': _yards(MIZ, [13.1, 17.95, 22.95, 27.65, 31.2], [18.2, 15.8, 14.2, 11.2, 8.6], [0.42, 0.36, 0.31, 0.24, 0.18], [0.86, 0.68, 0.45, 0.34, 0.26]),
}
ALL_YARDS = [y for m in ('fore', 'main', 'mizzen') for y in YARDS[m].values()]
JACK_ANG = math.radians(18.0)            # jackstay (head of the sail) above the forward side of the yard: the canvas hangs clear in front of it

# ------------------------------------------------------------------ bowsprit, jibboom, spanker
STEEVE = math.radians(16.0)
BS_DIR = np.array([math.cos(STEEVE), math.sin(STEEVE), 0.0])
BS_STEM = np.array([30.55, 4.25, 0.0])          # bowsprit axis where it leaves the stem
BS_HEEL = BS_STEM - BS_DIR * 4.3
BS_CAP = BS_STEM + BS_DIR * 6.7                  # bowsprit cap
BS_R = 0.37
JB_UP = np.array([-math.sin(STEEVE), math.cos(STEEVE), 0.0])
JB_HEEL = BS_STEM + BS_DIR * 2.9 + JB_UP * 0.60
def _jb_tip():
    L = (47.0 - JB_HEEL[0]) / BS_DIR[0]; return JB_HEEL + BS_DIR * L
JB_TIP = _jb_tip()
def jb_at(x):                                    # point on the jibboom axis at ship x
    return JB_HEEL + BS_DIR * ((x - JB_HEEL[0]) / BS_DIR[0])
DOLPHIN_TOP = BS_CAP - JB_UP * 0.40
DOLPHIN_END = DOLPHIN_TOP + np.array([0.25, -3.3, 0.0])
WHISKER = 2.9                                     # half spread of the whisker booms at the bowsprit cap

SPANK_ANG = math.radians(27.0)                    # boom eased to leeward (starboard)
_sd = np.array([-math.cos(SPANK_ANG), 0.0, math.sin(SPANK_ANG)])
BOOM_GOOSE = MIZ.ax(5.75, dx=-0.42)
BOOM_END = BOOM_GOOSE + _sd * 19.2 * math.cos(math.radians(3.5)) + np.array([0, 19.2 * math.sin(math.radians(3.5)), 0])
_gd = np.array([-math.cos(math.radians(31.0)), 0.0, math.sin(math.radians(31.0))])
GAFF_THROAT = MIZ.ax(12.75, dx=-0.36)
GAFF_PEAK = GAFF_THROAT + _gd * 12.2 * math.cos(math.radians(34.0)) + np.array([0, 12.2 * math.sin(math.radians(34.0)), 0])

# ------------------------------------------------------------------ deck arrangement
FO_BREAK = hf.X_FO; POOP_BREAK = hf.X_PB
HOUSE_F = dict(x0=6.6, x1=13.9, w=4.3, h=2.02)          # forward deckhouse (galley, crew)
HOUSE_A = dict(x0=-12.9, x1=-8.3, w=4.0, h=1.98)        # after deckhouse (petty officers, apprentices)
HATCH_F = dict(x0=18.0, x1=19.3, w=1.3, h=0.55)
HATCH_M = dict(x0=1.0, x1=4.7, w=3.4, h=0.62)
HATCH_A = dict(x0=-7.2, x1=-4.6, w=3.0, h=0.62)
TRUNK = dict(x0=-22.2, x1=-17.9, w=3.5, h=0.62)          # cabin trunk on the poop (saloon)
WHEEL_X = -27.2; WHEELBOX = dict(x0=-28.75, x1=-27.55, w=1.5, h=0.95)

def deck_y(x, z=0.0):
    """walking surface under (x,z): main deck, forecastle or poop."""
    if x >= FO_BREAK: return float(hf.y_fo(x, z))
    if x <= POOP_BREAK: return float(hf.y_poop(x, z))
    return float(hf.y_deck(x, z))

# ------------------------------------------------------------------ shroud / backstay plan (per side)
# x of the lower deadeyes along the channel (relative to mast x at deck), head attachment heights
def channel_plan(m):
    if m is MIZ:
        sh = [-0.28, -0.86, -1.44, -2.02]; bs = [('topmast', -2.85), ('topmast', -3.38), ('topgallant', -3.94), ('royal', -4.47)]
    else:
        sh = [-0.30, -0.90, -1.50, -2.10, -2.70]; bs = [('topmast', -3.55), ('topmast', -4.10), ('topgallant', -4.70), ('royal', -5.25)]
    return [m.xd + v for v in sh], [(k, m.xd + v) for k, v in bs]

_hg = None
def rail_point(x, side=1, dy=0.0, out=0.0):
    """point on the top of the shell (starboard: side=+1) at ship x (x >= XQ), offset outward"""
    y = float(hf.y_top(x)) + dy
    z = float(hf.hb(x, float(hf.y_top(x)))) + out
    return np.array([x, y, side * z])

CHAN_W = 0.36          # channel width outboard of the shell
DEADEYE_R = 0.125
def deadeye_lower(x, side):
    """centre of the lower deadeye standing on the channel"""
    p = rail_point(x, side, dy=0.10 + DEADEYE_R + 0.03, out=CHAN_W - 0.13)
    return p

# ------------------------------------------------------------------ pin registry
class Pins:
    def __init__(s): s.rails = {}; s.used = {}
    def add(s, name, pts):
        s.rails[name] = [np.asarray(p, float) for p in pts]; s.used[name] = []
    def take(s, name, i=None):
        r = s.rails[name]
        if i is None:
            i = next((k for k in range(len(r)) if k not in s.used[name]), None)
            if i is None: i = len(s.used[name]) % len(r)
        s.used[name].append(i)
        return r[i].copy()

def bulwark_inner(x, side=1, inset=0.0, dy=0.0):
    """point at main-rail height on the inside of the bulwark"""
    yq = float(hf.y_dc(x)) + hf.H_MAIN + dy
    z = float(hf.hb(x, yq)) - hf.BULW_T - inset
    return np.array([x, yq, side * z])

_PR = hf.rail_inset(0.062); _PR = _PR[np.argsort(_PR[:, 0])]
def make_pins():
    P = Pins()
    def rail(name, x0, x1, n, side):
        xs = np.linspace(x0, x1, n)
        P.add(name, [bulwark_inner(x, side, inset=0.105, dy=0.035) for x in xs])
    for side, tag in ((-1, 'P'), (1, 'S')):
        rail('fore_' + tag, FORE.xd - 0.75, FORE.xd - 5.75, 19, side)
        rail('main_' + tag, MAIN.xd - 0.75, MAIN.xd - 6.3, 24, side)
        rail('miz_' + tag, MIZ.xd + 0.6, MIZ.xd - 1.3, 10, side)
        rail('waist_' + tag, 5.0, 9.0, 6, side)
        # poop rail pins (on the teak rail of the poop)
        xs = np.linspace(-18.2, -21.6, 8)
        P.add('poop_' + tag, [np.array([x, float(hf.y_poop(x)) + 0.965, side * (float(hf.hb(x, float(hf.y_top(x)))) - 0.062)]) for x in xs])
        xs = np.linspace(-25.4, -27.0, 5)
        P.add('quarter_' + tag, [np.array([x, float(hf.y_poop(x)) + 0.965, side * float(np.interp(x, _PR[:, 0], _PR[:, 2]))]) for x in xs])
        # forecastle rail pins
        xs = np.linspace(22.0, 25.2, 7)
        P.add('focsle_' + tag, [np.array([x, float(hf.y_fo(x)) + 0.875, side * (float(hf.hb(x, float(hf.y_top(x)))) - 0.12)]) for x in xs])
    # fife rails (U shaped, open forward) at each mast: pins along the after cross rail and the two sides
    for m, w, n in ((FORE, 1.05, 5), (MAIN, 1.15, 6), (MIZ, 0.90, 4)):
        yy = m.yd + 0.98
        pts = [np.array([m.xd - 1.05, yy, z]) for z in np.linspace(-w + 0.18, w - 0.18, n)]
        pts += [np.array([x, yy, sgn * w]) for sgn in (-1, 1) for x in np.linspace(m.xd - 0.85, m.xd + 0.35, 4)]
        P.add('fife_' + m.name, pts)
    return P
PINS = make_pins()
FIFE = {FORE.name: 1.05, MAIN.name: 1.15, MIZ.name: 0.90}

# ------------------------------------------------------------------ shroud / backstay geometry
DE_GAP = 0.95          # lower to upper deadeye centre distance
def shroud_set(m, side):
    """list of dict(kind, D lower deadeye, U upper deadeye, H head point, r rope radius) for one side of mast m"""
    xs_sh, bs = channel_plan(m)
    out = []
    for i, x in enumerate(xs_sh):
        D = deadeye_lower(x, side)
        H = m.ax(m.top + 0.62 + 0.03 * i, z=side * (m.r_lower(m.top) * 0.8 + 0.03))
        out.append(dict(kind='shroud', D=D, H=H, r=0.040 * (m.k ** 0.5)))
    for kind, x in bs:
        D = deadeye_lower(x, side)
        yh = {'topmast': m.hounds + 0.30, 'topgallant': m.tg + 0.16, 'royal': m.roy + 0.12}[kind]
        H = m.ax(yh, dx=m.dxt, z=side * (m.thead + 0.02)) if kind == 'topmast' else m.ax(yh, dx=m.dxg, z=side * (float(m.r_tg(yh)) + 0.012))
        out.append(dict(kind='backstay_' + kind, D=D, H=H, r={'topmast': 0.036, 'topgallant': 0.026, 'royal': 0.02}[kind]))
    for o in out:
        o['U'] = o['D'] + unit(o['H'] - o['D']) * DE_GAP
        o['side'] = side
    return out
def channel_extent(m):
    xs_sh, bs = channel_plan(m)
    xs = xs_sh + [x for _, x in bs]
    return min(xs) - 0.32, max(xs) + 0.32
