# Stage 08: procedural PBR tile sets (baseColor sRGB, normal GL, ORM with R=1 because AO lives in the lightmap).
# Pure numpy; run with Blender's python (blender -b --factory-startup -P 08_textures.py -- [mat ...]) -> tex/*.webp
import sys, os, subprocess, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
from geo import write_png, TILE
ROOT = os.path.abspath(os.path.join(HERE, '../..')); OUT = os.path.join(ROOT, 'public/assets/ship/tex'); os.makedirs(OUT, exist_ok=True)
TMP = os.path.join(HERE, 'build', 'tex_png'); os.makedirs(TMP, exist_ok=True)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

def spec(shape, beta, seed, ax=1.0, ay=1.0, hi=None, lo=None):
    """periodic gaussian noise with a 1/f^beta spectrum; ax, ay > 1 stretch the features along x / y."""
    h, w = shape; rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None] * h; fx = np.fft.rfftfreq(w)[None, :] * w
    f = np.sqrt((fx * ax) ** 2 + (fy * ay) ** 2); f[0, 0] = 1
    amp = f ** (-beta); amp[0, 0] = 0
    if hi: amp = amp * np.exp(-(f / hi) ** 2)
    if lo: amp = amp * (1 - np.exp(-(f / lo) ** 2))
    n = np.fft.irfft2(amp * np.exp(2j * np.pi * rng.random(amp.shape)), s=shape)
    return (n - n.mean()) / (n.std() + 1e-12)
def n01(a, lo=-2.0, hi=2.0): return np.clip((a - lo) / (hi - lo), 0, 1)
def sstep(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)
def blur(a, sx, sy=None):
    sy = sx if sy is None else sy
    h, w = a.shape[:2]
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    k = np.exp(-2 * (np.pi ** 2) * ((fx * sx) ** 2 + (fy * sy) ** 2))
    if a.ndim == 2: return np.fft.irfft2(np.fft.rfft2(a) * k, s=(h, w))
    return np.stack([blur(a[..., i], sx, sy) for i in range(a.shape[2])], -1)
def normal_from_height(H, strength):
    """H in metres-ish units, strength = metres per height unit / metres per texel"""
    dx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 * strength
    dy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5 * strength          # d/d(row), rows go down
    n = np.stack([-dx, dy, np.ones_like(H)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5
def lin2srgb(c):
    c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
def mixc(a, b, t): return a + (np.asarray(b) - a) * t[..., None]
def col(shape, c): return np.broadcast_to(np.asarray(c, float), shape + (3,)).copy()

def save(name, base_lin, H, rough, metal, nstr, q=90):
    h, w = H.shape
    px_m = w / TILE[name][0]                                 # texels per metre
    nrm = normal_from_height(H, nstr * px_m)
    orm = np.stack([np.ones_like(rough), np.clip(rough, 0.04, 1), np.clip(metal, 0, 1)], -1)
    for suf, img, qq in (('_base', lin2srgb(base_lin), q), ('_normal', nrm, 93), ('_orm', orm, q)):
        png = os.path.join(TMP, name + suf + '.png'); write_png(png, img)
        subprocess.run(['cwebp', '-quiet', '-q', str(qq), '-m', '6', '-sharp_yuv', png, '-o', os.path.join(OUT, name + suf + '.webp')], check=True)
    print('tex', name, (w, h), 'mean base', np.round(base_lin.reshape(-1, 3).mean(0), 3), 'rough %.2f metal %.2f' % (rough.mean(), metal.mean()))

def grain(shape, seed, stretch=40, wav=6.0):
    """wood grain running along x: stretched noise, warped, with annual ring banding"""
    h, w = shape
    g1 = spec(shape, 1.6, seed, ax=stretch, ay=1.0)
    warp = spec(shape, 2.2, seed + 1, ax=stretch * 0.6, ay=1.0) * wav
    yy = np.arange(h)[:, None] + warp
    rings = np.sin(yy * (2 * np.pi / h) * round(h / 9.0) + g1 * 1.6)
    fine = spec(shape, 0.9, seed + 2, ax=stretch * 2, ay=1.0, lo=h / 12)
    return 0.55 * g1 + 0.3 * rings + 0.35 * fine

# ------------------------------------------------------------------ deck: 12 plank rows, caulked seams, butts, plugs
def tex_deck():
    h, w = 512, 2048; rows = 12; ph = h / rows
    rng = np.random.default_rng(3)
    y = np.arange(h)[:, None]; x = np.arange(w)[None, :]
    r = np.floor(y / ph).astype(int) * np.ones((1, w), int)
    fy = (y / ph) % 1.0 * np.ones((1, w))
    # one butt per row, staggered
    butts = (np.arange(rows) * 5 % rows) / rows * w + rng.uniform(-40, 40, rows)
    bx = butts[r]
    seg = ((x - bx) % w) / w
    tone_a = rng.uniform(-1, 1, rows);
    plank_tone = tone_a[r] + 0.15 * np.sin(seg * 2 * np.pi)
    g = grain((h, w), 11, stretch=55, wav=5.0)
    # each plank has its own grain offset: roll rows of the grain field
    g2 = np.empty_like(g)
    for i in range(rows):
        sl = slice(int(round(i * ph)), int(round((i + 1) * ph)))
        g2[sl] = np.roll(np.roll(g, rng.integers(0, w), 1), rng.integers(0, h), 0)[sl]
    g = g2
    base = col((h, w), (0.40, 0.335, 0.25))
    base = base * (1 + 0.10 * plank_tone[..., None]) * (1 + 0.13 * g[..., None])
    silver = n01(spec((h, w), 2.0, 5, ax=3), -1.5, 1.5)
    base = mixc(base, np.array([0.47, 0.44, 0.39]) * (1 + 0.1 * g[..., None]), 0.55 * silver)
    wear = n01(spec((h, w), 2.4, 6), -1.0, 2.0)
    base = base * (0.90 + 0.18 * wear[..., None])
    # seams and butts (pitch)
    d_seam = np.minimum(fy, 1 - fy) * ph                       # px from a seam
    d_butt = np.minimum(np.abs(x - bx), w - np.abs(x - bx)) * np.ones((h, 1))
    seam = 1 - sstep(d_seam, 0.9, 2.1); butt = 1 - sstep(d_butt, 0.8, 1.9)
    pitch = np.maximum(seam, butt)
    edge = (1 - sstep(d_seam, 2.0, 5.5)) * 0.22 + (1 - sstep(d_butt, 2.0, 5.5)) * 0.2      # dirt hugging the seams
    base = base * (1 - edge[..., None] * (1 - pitch[..., None]))
    base = mixc(base, np.array([0.018, 0.016, 0.015]), pitch)
    # plugs over the fastenings: two per plank at every beam (0.8 m), and both sides of each butt
    plug = np.zeros((h, w)); ring = np.zeros((h, w))
    cy = (np.floor(y / ph) + 0.5) * ph
    for bxm in np.arange(8) * (w / 8) + 20:
        for off in (-0.2, 0.22):
            dd = np.hypot(np.minimum(np.abs(x - bxm - off * 30), w - np.abs(x - bxm - off * 30)), y - (cy + off * ph))
            plug = np.maximum(plug, 1 - sstep(dd, 2.2, 3.4)); ring = np.maximum(ring, (1 - sstep(np.abs(dd - 3.2), 0.3, 1.1)))
    for sgn in (-9, 9):
        dd = np.hypot(np.minimum(np.abs(x - bx - sgn), w - np.abs(x - bx - sgn)), y - cy)
        plug = np.maximum(plug, 1 - sstep(dd, 2.2, 3.4)); ring = np.maximum(ring, (1 - sstep(np.abs(dd - 3.2), 0.3, 1.1)))
    ptone = n01(spec((h, w), 0.0, 77, hi=40), -1, 1)
    base = base * (1 + plug[..., None] * (ptone[..., None] * 0.16 - 0.10)) * (1 - 0.25 * ring[..., None] * (1 - pitch[..., None]))
    H = 0.0006 * g + 0.0005 * (sstep(d_seam, 0, 9) - 1) - 0.0022 * pitch + 0.0003 * plug - 0.0004 * ring
    rough = 0.80 + 0.06 * g - 0.25 * pitch - 0.05 * wear
    save('deck', base, H, rough, np.zeros((h, w)), 1.0)

# ------------------------------------------------------------------ topsides: black paint over planking
def tex_topsides():
    h, w = 512, 2048; rows = 12; ph = h / rows
    rng = np.random.default_rng(8)
    y = np.arange(h)[:, None]; x = np.arange(w)[None, :]
    r = np.floor(y / ph).astype(int) * np.ones((1, w), int)
    fy = (y / ph) % 1.0 * np.ones((1, w))
    butts = (np.arange(rows) * 7 % rows) / rows * w + rng.uniform(-60, 60, rows)
    bx = butts[r]
    d_seam = np.minimum(fy, 1 - fy) * ph
    d_butt = np.minimum(np.abs(x - bx), w - np.abs(x - bx)) * np.ones((h, 1))
    seam = np.maximum(1 - sstep(d_seam, 0.4, 1.6), (1 - sstep(d_butt, 0.4, 1.5)))
    tone = rng.uniform(-1, 1, rows)[r]
    lowf = spec((h, w), 2.2, 2, ax=2.0)
    g = grain((h, w), 21, stretch=60, wav=3.0)
    base = col((h, w), (0.020, 0.021, 0.024)) * (1 + 0.20 * tone[..., None] + 0.22 * lowf[..., None])
    # salt / rain streaks running down (y): faint grey veils, a few rusty weeps under the seams
    st = spec((h, w), 1.4, 31, ax=1.0, ay=0.035)
    veil = sstep(st, 0.9, 2.6) * n01(spec((h, w), 2.5, 32), -0.5, 1.5)
    base = mixc(base, np.array([0.16, 0.165, 0.17]), 0.22 * veil)
    weep = sstep(spec((h, w), 1.2, 33, ax=1.0, ay=0.02), 2.2, 3.2) * n01(spec((h, w), 2.5, 34), 0.0, 1.5)
    base = mixc(base, np.array([0.11, 0.05, 0.025]), 0.35 * weep)
    scuff = sstep(spec((h, w), 1.0, 35, ax=8.0, hi=200), 2.3, 3.2)
    base = mixc(base, np.array([0.07, 0.07, 0.07]), 0.5 * scuff)
    base = base * (1 - 0.35 * seam[..., None])
    brush = spec((h, w), 0.6, 36, ax=30, lo=30)
    H = -0.0011 * seam + 0.00007 * g + 0.00003 * brush + 0.0005 * (sstep(d_seam, 0, 12) - 1) + 0.0004 * lowf
    rough = 0.40 + 0.03 * lowf + 0.22 * veil + 0.22 * scuff + 0.2 * weep + 0.15 * seam
    save('hull_topsides', base, H, rough, np.zeros((h, w)), 1.0)

# ------------------------------------------------------------------ Muntz metal sheathing: 48 x 14 in plates, brick bond
def tex_copper():
    h, w = 1024, 2048; cols = 8; rows = 14
    pw = w / cols; ph = h / rows
    rng = np.random.default_rng(19)
    y = np.arange(h)[:, None] * np.ones((1, w)); x = np.arange(w)[None, :] * np.ones((h, 1))
    r = np.floor(y / ph).astype(int)
    xo = (x + (r % 2) * pw * 0.5) % w
    c = np.floor(xo / pw).astype(int)
    u = (xo / pw) % 1.0; v = (y / ph) % 1.0                    # plate-local coords; v=0 upper edge
    pid = r * cols + c
    T = rng.random((rows * cols, 4))
    bronze = np.array([0.62, 0.30, 0.13]); brown = np.array([0.36, 0.175, 0.085]); pale = np.array([0.72, 0.46, 0.22])
    green = np.array([0.20, 0.36, 0.29]); dark = np.array([0.10, 0.075, 0.05])
    t0 = T[pid, 0]; t1 = T[pid, 1]; t2 = T[pid, 2]
    base = mixc(col((h, w), brown), bronze, 0.22 + 0.45 * t0)
    base = base * (0.75 + 0.50 * t1)[..., None]                   # every sheet weathers in its own way
    base = mixc(base, pale, 0.12 * sstep(t1, 0.72, 1.0))
    base = mixc(base, dark, 0.10 * sstep(t2, 0.80, 1.0))
    # patina: blotches and streaks, heavier along the laps
    blot = n01(spec((h, w), 1.6, 41, lo=18), 0.2, 2.6); fine = n01(spec((h, w), 1.0, 42, lo=20), -1.5, 2.5)
    streak = n01(spec((h, w), 1.5, 43, ax=1.0, ay=0.06), 0.4, 2.6)
    du = np.minimum(u, 1 - u) * pw; dv = np.minimum(v, 1 - v) * ph
    dedge = np.minimum(du, dv)
    lap = 1 - sstep(dedge, 1.0, 12.0)
    pat = np.clip(0.30 * blot * (0.4 + 0.6 * fine) + 0.22 * streak + 0.34 * lap * (0.35 + 0.65 * fine) + 0.30 * sstep(T[pid, 3], 0.55, 1.0) * (0.45 + 0.55 * fine), 0, 1)
    girth = y / h * TILE['hull_copper'][1]                        # metres below the upper edge of the sheathing (the waterline lies at 0.4 .. 0.75)
    splash = 1 - sstep(girth, 0.45, 0.95)
    base = mixc(base, green * (0.8 + 0.4 * fine[..., None]), np.clip((0.34 + 0.31 * splash) * pat + 0.46 * splash * sstep(blot + 0.5 * streak, 0.15, 0.75), 0, 0.8))
    # ragged line of dried salt left by the highest wash
    ys_ = 0.17 + 0.05 * spec((1, w), 1.3, 47)[0] ; sl_ = np.exp(-((girth - ys_[None, :]) / (0.022 + 0.018 * fine)) ** 2) * n01(spec((h, w), 1.1, 48, lo=10), -1.0, 1.2)
    base = mixc(base, np.array([0.50, 0.52, 0.48]), 0.55 * sl_)
    tarn = n01(spec((h, w), 1.4, 44, lo=16), -1.5, 1.5)
    base = base * (0.94 + 0.10 * tarn[..., None])
    # the lap: each plate overlaps the one below and the one abaft (u=0 edge under the next plate)
    H = 0.0010 * (1 - v) + 0.0006 * (1 - u)                       # shingle tilt
    line = np.maximum(1 - sstep(dv * (v > 0.5) + 99 * (v <= 0.5), 0.6, 5.0), 1 - sstep(du * (u < 0.5) + 99 * (u >= 0.5), 0.6, 5.0))
    base = base * (1 - 0.38 * line[..., None])
    hl = np.maximum(1 - sstep(np.abs(dv - 2.5) + 99 * (v > 0.5), 0.2, 1.6), 0) * 0.20
    base = base * (1 + hl[..., None])
    # nails: along every edge at ~40 mm, and a quincunx across the plate at ~100 mm
    nail = np.zeros((h, w))
    def dots(px, py, sx, sy, mask=1.0):
        qx = (px / sx) % 1.0 - 0.5; qy = (py / sy) % 1.0 - 0.5
        d = np.hypot(qx * sx, qy * sy)
        return (1 - sstep(d, 0.9, 1.9)) * mask
    up = u * pw; vp = v * ph
    sx_e = pw / round(pw / 8.4); sy_e = ph / round(ph / 8.4)
    nail = np.maximum(nail, dots(up, vp - 4.2, sx_e, 1e9, (np.abs(vp - 4.2) < 2.2)))
    nail = np.maximum(nail, dots(up, vp - (ph - 4.2), sx_e, 1e9, (np.abs(vp - (ph - 4.2)) < 2.2)))
    nail = np.maximum(nail, dots(up - 4.2, vp, 1e9, sy_e, (np.abs(up - 4.2) < 2.2)))
    nail = np.maximum(nail, dots(up - (pw - 4.2), vp, 1e9, sy_e, (np.abs(up - (pw - 4.2)) < 2.2)))
    sxq = pw / 12; syq = ph / 3
    inner = (du > 9) & (dv > 9)
    nail = np.maximum(nail, dots(up + (np.floor(vp / syq) % 2) * sxq * 0.5, vp, sxq, syq, inner))
    base = base * (1 - 0.32 * nail[..., None])
    dent = spec((h, w), 2.6, 45, hi=60)
    pill = sstep(dedge, 0.0, 14.0)                                 # plates belly a little between the nailed edges
    H = H + 0.0009 * pill + 0.0010 * dent - 0.0005 * nail - 0.0005 * line + 0.00012 * spec((h, w), 0.5, 46, lo=40)
    rough = 0.36 + 0.26 * pat + 0.06 * (1 - tarn) + 0.08 * fine - 0.05 * sstep(t1, 0.7, 1.0)
    metal = 0.92 - 0.30 * pat - 0.12 * line
    save('hull_copper', base, H, rough, metal, 1.0)

def wood(name, shape, seed, c0, c1, stretch, rough0, hs, knots=0, dark_pores=0.3):
    h, w = shape
    g = grain(shape, seed, stretch=stretch, wav=h / 60)
    lowf = spec(shape, 2.2, seed + 5, ax=4)
    t = n01(g, -2.2, 2.2)
    base = mixc(col(shape, c0), np.asarray(c1), t) * (1 + 0.10 * lowf[..., None])
    pores = sstep(spec(shape, 0.3, seed + 6, ax=stretch * 1.5, lo=h / 6), 1.6, 2.6)
    base = base * (1 - dark_pores * pores[..., None])
    H = hs * (0.5 * g - 0.8 * pores)
    rough = rough0 + 0.07 * lowf + 0.12 * pores + 0.04 * g
    save(name, base, H, rough, np.zeros(shape), 1.0)

def paint(name, shape, seed, c, rough0, dirt=(0.25, 0.22, 0.17), dirt_amt=0.22, chip_c=None, streaks=0.2):
    h, w = shape
    lowf = spec(shape, 2.3, seed); mid = spec(shape, 1.4, seed + 1)
    brush = spec(shape, 0.7, seed + 2, ax=25, lo=h / 20)
    base = col(shape, c) * (1 + 0.035 * lowf[..., None] + 0.02 * mid[..., None])
    grime = n01(lowf * 0.6 + mid * 0.5, 0.2, 2.6)
    base = mixc(base, np.asarray(dirt), dirt_amt * grime)
    st = sstep(spec(shape, 1.3, seed + 3, ax=1.0, ay=0.04), 1.7, 3.0) * n01(spec(shape, 2.4, seed + 4), -0.5, 1.5)
    base = mixc(base, np.asarray(dirt) * 1.2, streaks * st)
    chip = np.zeros(shape)
    if chip_c is not None:
        chip = sstep(spec(shape, 1.1, seed + 5, hi=h / 3) + 0.35 * spec(shape, 0.2, seed + 6, lo=h / 8), 2.95, 3.15)
        base = mixc(base, np.asarray(chip_c), chip)
    orange = spec(shape, 1.0, seed + 7, hi=h / 5, lo=h / 40)
    H = 0.00010 * brush + 0.00018 * orange - 0.00035 * chip
    rough = rough0 + 0.10 * grime + 0.15 * st + 0.25 * chip + 0.03 * mid
    save(name, base, H, rough, np.zeros(shape), 1.0)

def tex_iron():
    shape = (512, 512)
    lowf = spec(shape, 2.0, 61); pit = spec(shape, 0.6, 62, lo=30)
    base = col(shape, (0.030, 0.030, 0.032)) * (1 + 0.25 * lowf[..., None])
    rust = sstep(spec(shape, 1.6, 63) + 0.5 * spec(shape, 0.8, 64, lo=20), 1.25, 2.4)
    rc = mixc(col(shape, (0.20, 0.075, 0.03)), np.array([0.34, 0.16, 0.06]), n01(pit))
    base = mixc(base, rc, 0.6 * rust)
    H = 0.00030 * pit + 0.0006 * rust * n01(pit) + 0.0003 * lowf
    rough = np.maximum(0.80 + 0.04 * lowf + 0.12 * rust + 0.03 * pit, 0.72)      # tarred wrought iron: dull, so that rods and jackstays under a pixel wide do not glitter
    save('iron', base, H, rough, np.zeros(shape), 1.0)

def tex_brass():
    shape = (256, 256)
    lowf = spec(shape, 2.0, 71); scr = spec(shape, 0.5, 72, ax=40, lo=20)
    base = col(shape, (0.78, 0.57, 0.24)) * (1 + 0.05 * lowf[..., None])
    tarn = n01(spec(shape, 1.8, 73), 0.3, 2.4)
    base = mixc(base, np.array([0.30, 0.20, 0.09]), 0.55 * tarn)
    vg = sstep(spec(shape, 1.5, 74), 1.8, 2.8)
    base = mixc(base, np.array([0.22, 0.36, 0.28]), 0.5 * vg)
    H = 0.00006 * scr + 0.0001 * lowf
    save('brass', base, H, 0.36 + 0.20 * tarn + 0.3 * vg + 0.04 * scr, 1.0 - 0.5 * vg - 0.15 * tarn, 1.0)

def tex_gold():
    shape = (256, 256)
    lowf = spec(shape, 2.0, 81); fine = spec(shape, 0.6, 82, lo=20)
    base = col(shape, (0.90, 0.63, 0.20)) * (1 + 0.06 * lowf[..., None] + 0.03 * fine[..., None])
    worn = sstep(spec(shape, 1.5, 83), 1.7, 2.8)
    base = mixc(base, np.array([0.42, 0.20, 0.07]), 0.6 * worn)                 # red bole showing through worn leaf
    y = np.arange(256)[:, None] * np.ones((1, 256)); x = np.arange(256)[None, :] * np.ones((256, 1))
    seam = np.maximum(1 - sstep(np.minimum(x % 64, 64 - x % 64), 0.2, 1.2), 1 - sstep(np.minimum(y % 64, 64 - y % 64), 0.2, 1.2))
    base = base * (1 - 0.08 * seam[..., None])
    H = 0.00008 * fine + 0.0001 * lowf
    save('gold_leaf', base, H, 0.40 + 0.05 * lowf + 0.25 * worn, 1.0 - 0.8 * worn, 1.0)

def weave(shape, period):
    h, w = shape
    y = np.arange(h)[:, None] * np.ones((1, w)); x = np.arange(w)[None, :] * np.ones((h, 1))
    kx = 2 * np.pi / period
    a = np.sin(x * kx) * np.sin(y * kx)                         # plain weave: over/under checker
    wx = np.cos(x * kx * 0.5) ** 2; wy = np.cos(y * kx * 0.5) ** 2
    return 0.6 * a + 0.4 * (wx * (a > 0) + wy * (a <= 0))

def tex_canvas(name, shape, seed, c, wrinkle, seam_px, hs_wr):
    h, w = shape
    wv = weave(shape, 4.0)
    lowf = spec(shape, 2.2, seed); mid = spec(shape, 1.3, seed + 1)
    base = col(shape, c) * (1 + 0.05 * lowf[..., None] + 0.03 * mid[..., None] + 0.035 * wv[..., None])
    stain = n01(spec(shape, 2.0, seed + 2), 0.4, 2.6)
    base = mixc(base, np.asarray(c) * np.array([0.72, 0.68, 0.58]), 0.5 * stain)
    wr = spec(shape, 1.7, seed + 3, ax=wrinkle, ay=1.0, hi=h / 5)   # folds running along u
    wr2 = spec(shape, 1.2, seed + 4, ax=wrinkle * 0.3, ay=1.0, hi=h / 3, lo=h / 30)
    fold = 0.7 * wr + 0.4 * wr2
    base = base * (1 + 0.07 * np.tanh(fold)[..., None])           # dirt sits in the folds
    y = np.arange(h)[:, None] * np.ones((1, w))
    seam = np.zeros(shape)
    if seam_px:
        d = np.minimum(y % seam_px, seam_px - y % seam_px)
        seam = 1 - sstep(np.abs(d - 5), 0.5, 2.0)                  # twin row of stitching on a flat seam
        lapz = 1 - sstep(d, 4.0, 6.0)
        base = base * (1 - 0.10 * seam[..., None]) * (1 + 0.03 * lapz[..., None])
    else: lapz = np.zeros(shape)
    H = hs_wr * fold + 0.00010 * wv + 0.0004 * lapz - 0.0002 * seam
    save(name, base, H, 0.90 + 0.04 * lowf - 0.05 * stain, np.zeros(shape), 1.0)

def tex_rope():
    h, w = 64, 256
    y = np.arange(h)[:, None] * np.ones((1, w)); x = np.arange(w)[None, :] * np.ones((h, 1))
    # the coil reads as several turns laid side by side along v, each with a 3-strand lay
    turns = 4; tv = (y / h * turns) % 1.0
    prof = np.sin(np.pi * tv)                                    # rounded cross-section of one turn
    lay = np.sin(2 * np.pi * (x / 32.0 + tv * 1.0))
    strand = 0.5 + 0.5 * lay
    fib = spec((h, w), 0.6, 91, ax=6, lo=8)
    base = col((h, w), (0.50, 0.38, 0.22)) * (0.62 + 0.38 * prof[..., None]) * (0.86 + 0.20 * strand[..., None]) * (1 + 0.06 * fib[..., None])
    H = 0.004 * prof + 0.0012 * strand * prof + 0.0002 * fib
    save('rope_coil', base, H, 0.88 + 0.03 * fib, np.zeros((h, w)), 1.0)

GEN = {
    'deck': tex_deck, 'hull_topsides': tex_topsides, 'hull_copper': tex_copper,
    'wood_teak': lambda: wood('wood_teak', (512, 1024), 101, (0.20, 0.095, 0.040), (0.36, 0.19, 0.085), 45, 0.36, 0.00035),
    'spar_varnish': lambda: wood('spar_varnish', (512, 1024), 111, (0.42, 0.24, 0.085), (0.60, 0.39, 0.16), 70, 0.30, 0.00025, dark_pores=0.18),
    'wood_dark': lambda: wood('wood_dark', (256, 512), 121, (0.055, 0.035, 0.022), (0.13, 0.08, 0.045), 40, 0.48, 0.0004),
    'paint_white': lambda: paint('paint_white', (1024, 1024), 131, (0.80, 0.79, 0.74), 0.46, chip_c=(0.36, 0.30, 0.22)),
    'paint_black': lambda: paint('paint_black', (512, 512), 141, (0.022, 0.022, 0.024), 0.40, dirt=(0.10, 0.10, 0.10), dirt_amt=0.3, streaks=0.25),
    'paint_color': lambda: paint('paint_color', (512, 512), 151, (0.86, 0.86, 0.86), 0.45, dirt=(0.45, 0.42, 0.38), dirt_amt=0.2),
    'iron': tex_iron, 'brass': tex_brass, 'gold_leaf': tex_gold,
    'canvas': lambda: tex_canvas('canvas', (1024, 1024), 161, (0.55, 0.52, 0.43), 3.0, 512, 0.0006),
    'canvas_furled': lambda: tex_canvas('canvas_furled', (512, 1024), 171, (0.74, 0.71, 0.62), 22.0, 256, 0.0030),
    'rope_coil': tex_rope,
}
for name in (argv or list(GEN)):
    GEN[name]()
tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
print('textures total %.2f MB' % (tot / 1e6))
