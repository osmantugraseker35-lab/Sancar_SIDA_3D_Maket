"""SANCAR silahli insansiz deniz araci (HAVELSAN / Yonca) - 1:75 basilabilir maket.
Olculer: boy 12.7 m, en 3.3 m (yayinlanan degerler). Su cekimi ve yukseklikler fotograflardan goz karari.
u: bastan kica mesafe (mm), y: iskele +, z: su hatti 0. Model X = L/2 - u (burun +X).

Kullanim: python sancar.py <klasor>
"""
import json, os, struct, sys
import numpy as np
from manifold3d import Manifold, CrossSection, OpType, JoinType
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

L = 169.3
D = 10.0            # guverte
PLAT = 12.5         # ortadaki yukseltilmis guverte
STERN = 7.0         # kic platformu
KEEL = -9.0
CL = 0.13           # gecme boslugu (her yanda)
PIN = 4.0           # pim boyu
DEEP = 4.2          # soket derinligi
CH = 0.35           # agiz pahi


# ------------------------------------------------------------ yardimcilar
def X(u):
    return L / 2 - u


def union(ms):
    return Manifold.batch_boolean(list(ms), OpType.Add)


def hull(pts):
    return Manifold.hull_points(np.asarray(pts, float))


def H(*pts):
    """(u, y, z) noktalarinin dis bukey zarfi."""
    return hull([[X(u), y, z] for u, y, z in pts])


def box(u0, u1, y0, y1, z0, z1):
    return H(*[(u, y, z) for u in (u0, u1) for y in (y0, y1) for z in (z0, z1)])


def sym(u0, u1, w0, w1, z0, z1, v0=None, v1=None):
    """y=0'a simetrik kesik prizma: altta [u0,u1] x +-w0, ustte [v0,v1] x +-w1."""
    v0 = u0 if v0 is None else v0
    v1 = u1 if v1 is None else v1
    return H(*[(u, s * w0, z0) for u in (u0, u1) for s in (1, -1)],
             *[(u, s * w1, z1) for u in (v0, v1) for s in (1, -1)])


def cyl(u, y, z0, z1, r0, r1=None, seg=64):
    return Manifold.cylinder(z1 - z0, r0, r0 if r1 is None else r1, seg).translate([X(u), y, z0])


def rod(p, q, r, seg=32):
    """p'den q'ya (u,y,z) yuvarlak cubuk."""
    pts = []
    a, b = np.array([X(p[0]), p[1], p[2]]), np.array([X(q[0]), q[1], q[2]])
    d = (b - a) / np.linalg.norm(b - a)
    n = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0]); n /= np.linalg.norm(n)
    m = np.cross(d, n)
    for c in (a, b):
        for t in np.linspace(0, 2 * np.pi, seg, endpoint=False):
            pts.append(c + r * (np.cos(t) * n + np.sin(t) * m))
    return hull(pts)


def dome(u, y, zc, r, zb):
    """Kure anten: altinda 45 derecelik koni ile desteksiz basilir."""
    s = Manifold.sphere(r, 48).translate([X(u), y, zc])
    k = cyl(u, y, zc - r * 1.414, zc - r * 0.707, 0.05, r * 0.707, 48)
    stem = cyl(u, y, zb, zc - r * 0.9, max(0.6, r * 0.4), seg=32)
    return s + k + stem


def merge(m):
    """Hacimsiz kirintilari at."""
    hepsi = m.decompose()
    p = [q for q in hepsi if abs(q.volume()) > 1e-3]
    if len(p) == len(hepsi):
        return m
    return p[0] if len(p) == 1 else union(p)


# ---------------- gecme (pim + soket) ----------------
def trap(u0, u1, w0, w1):
    """Ustten yamuk: bas tarafi w0, kic tarafi w1 yari genislik. Ters takilamaz."""
    p = [[X(u0), -w0], [X(u0), w0], [X(u1), w1], [X(u1), -w1]]
    c = CrossSection([p])
    return c if c.area() > 0 else CrossSection([p[::-1]])


def grow(c, d):
    return c.offset(d, JoinType.Miter, 4.0) if d else c


def slab(c, z):
    return c.extrude(0.01).translate([0, 0, z])


def pin(c, z, h=PIN, d=1):
    """z yuzunden d yonune cikan, ucu pahli pim. Kokunde 0.01 gomulu."""
    a = Manifold.batch_hull([slab(c, z - 0.01 if d > 0 else z), slab(c, z + d * (h - CH) - (0.01 if d < 0 else 0))])
    b = Manifold.batch_hull([slab(c, z + d * (h - CH) - 0.01), slab(grow(c, -CH), z + d * h - 0.01)])
    return a + b


def socket(c, z, depth=DEEP, d=1):
    """z yuzunden d yonune giren, agzi pahli soket (kesilecek hacim)."""
    big = grow(c, CL)
    lo, hi = sorted([z - d * 0.05, z + d * depth])
    body = big.extrude(hi - lo).translate([0, 0, lo])
    mouth = Manifold.batch_hull([slab(grow(big, CH), z - 0.005), slab(big, z + d * CH - 0.005)])
    return body + mouth


KEY = trap(70, 122, 5.0, 3.5)
# guverte pimleri boy ve en olarak capraz: hicbiri baskasinin yuvasina girmez
P_KOPRU = trap(58, 67, 2.0, 1.2)
P_SILAH = trap(77.5, 83.5, 3.15, 2.2)
P_DIREK = trap(103.5, 108.5, 3.8, 3.0)
P_VINC = trap(141, 149, 2.6, 1.8)
P_STAND = trap(50, 60, 2.4, 1.6)

# ------------------------------------------------------------ egri, yazi, ayrinti yardimcilari
FONT_FILE = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arialbd.ttf")


def pchip(x, y, xs):
    """Tasma yapmayan kubik ara deger (egri govde kesitleri icin)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(x, xs, side="right") - 1, 0, len(x) - 2)
    t = (xs - x[i]) / h[i]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * y[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i]
            + (-2 * t ** 3 + 3 * t ** 2) * y[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])


def samples(knots, step=2.5):
    out = [float(knots[0])]
    for a, b in zip(knots, knots[1:]):
        n = max(1, int(np.ceil((b - a) / step)))
        out += [float(v) for v in np.linspace(a, b, n + 1)[1:]]
    return np.array(out)


def smooth(rows, key, step=2.5):
    """rows: duz sayi satirlari; key sutununa gore sik orneklenmis satirlar."""
    cols = np.array(rows, float).T
    s = samples(cols[key], step)
    return np.array([pchip(cols[key], c, s) for c in cols]).T


def text_cs(text, cap):
    """Arial Bold konturu; x ortalanmis, taban cizgisi y=0, buyuk harf yuksekligi cap."""
    prop = FontProperties(fname=FONT_FILE)
    k = cap / TextPath((0, 0), "H", size=1000, prop=prop).get_extents().height
    polys = [p[:-1] for p in TextPath((0, 0), text, size=1000, prop=prop).to_polygons(closed_only=True)]
    cs = CrossSection()
    for q in polys:                                                     # cift-tek dolgu
        area = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
        c = CrossSection([q if area > 0 else q[::-1]])
        cs = (cs - c) + (c - cs)
    cs = cs.scale([k, k])
    x0, _, x1, _ = cs.bounds()
    return cs.translate([-(x0 + x1) / 2, 0]), x1 - x0


def side_prism(cs, side):
    """(X, z) duzlemindeki kesiti y boyunca uzat; side +1 iskele, -1 sancak."""
    p = cs.extrude(30).rotate([90, 0, 0]).translate([0, -0.5, 0])
    return p.mirror([0, 1, 0]) if side > 0 else p


def rrect(u0, u1, z0, z1, r=0.8):
    """(X, z) ya da (X, y) duzleminde kosesi yuvarlak dikdortgen."""
    c = CrossSection.square([u1 - u0 - 2 * r, z1 - z0 - 2 * r]).translate([X(u1) + r, z0 + r])
    return c.offset(r, JoinType.Round, 2.0, 24)


def outline(u0, u1, z0, z1, r=0.8, w=0.45):
    c = rrect(u0, u1, z0, z1, r)
    return c - c.offset(-w, JoinType.Round, 2.0, 24)


def relief(solid, side, pr, h=0.45):
    """solid'in side yuzunden h kadar kabaran sekil (pr ile sinirli)."""
    return (solid.translate([0, side * h, 0]) - solid) ^ pr


def relief45(solid, side, cs, h, n=3):
    """Alt yuzu yaklasik 45 derece pahli kabartma: disa ciktikca alt kenar yukselir."""
    return union(relief(solid, side, side_prism(cs ^ cs.translate([0, h * (k - 1) / n]), side), h * k / n)
                 for k in range(1, n + 1))


def engrave(solid, side, pr, d=0.4):
    return pr ^ (solid - solid.translate([0, -side * d, 0]))


def railing(pts, h=1.5, t=0.5):
    """pts: (u, y, z) dikme ayaklari. Dikme + ust kupeste."""
    out = []
    for u, y, z in pts:
        out.append(box(u - t / 2, u + t / 2, y - t / 2, y + t / 2, z - 0.3, z + h))
    for p, q in zip(pts, pts[1:]):
        out.append(H(*[(u, y + dy, z + h - dz) for u, y, z in (p, q) for dy in (-t / 2, t / 2) for dz in (0, 0.45)]))
    return union(out)


def whip(u, y, z, h=8.0):
    """Kisa kirbac anten: dipte 1.3, ucta 0.95 mm."""
    return cyl(u, y, z - 0.1, z + h, 0.65, 0.48, seg=20)


# ------------------------------------------------------------ govde
# su hatti ustu: (su hattinda u, yari en), (guvertede u, yari en, guverte z)
FR = [((12, 0.05), (0.0, 1.0, 15.6)), ((17, 2.5), (8, 9.0, 14.5)), ((27, 8.0), (22, 15.8, 12.6)),
      ((42, 13.5), (40, 19.8, 10.6)), ((65, 17.5), (65, 22.0, D)), ((125, 18.5), (125, 22.0, D)),
      ((150, 18.2), (150, 21.3, D)), ((168.3, 17.6), (168.3, 20.4, D))]


FRS = smooth([a + b for a, b in FR], 2)                  # su hatti u, yari en, guverte u, yari en, z


def yuvarlak_burun(rows):
    """Guverte hattinin yarim genisligi: basta elips (kut burun), her yerde disbukey. Su hatti degismez."""
    us = np.union1d(rows[:, 2], [0.1, 0.3, 0.6, 1.2, 3.0, 5.0])               # eski noktalar kalmali
    yeni = np.array([[np.interp(u, rows[:, 2], c) for c in rows.T] for u in us])
    w = np.where(us < 65.0, 22.0 * np.sqrt(1 - (np.maximum(65.0 - us, 0) / 65.15) ** 2), yeni[:, 3])
    tepe = []                                                             # ust dis bukey zarf
    for p in zip(us, w):
        while len(tepe) > 1 and ((tepe[-1][0] - tepe[-2][0]) * (p[1] - tepe[-2][1])
                                 >= (tepe[-1][1] - tepe[-2][1]) * (p[0] - tepe[-2][0])):
            tepe.pop()
        tepe.append(p)
    yeni[:, 3] = np.interp(us, *zip(*tepe))
    return yeni


FRS = yuvarlak_burun(FRS)


def bd(u):
    return float(np.interp(u, FRS[:, 2], FRS[:, 3]))


def zd(u):
    return float(np.interp(u, FRS[:, 2], FRS[:, 4]))


def upper_sec(a, bw, b, w, z):
    w = max(w - 0.6, 0.4)                                   # usturmaca 0.6 disari tasar
    m = (a + b) / 2
    return [(a, s * bw, 0) for s in (1, -1)] + [(m, s * (bw + (w - bw) * 0.6), z * 0.48) for s in (1, -1)] + \
           [(b, s * w, z - 3.0) for s in (1, -1)] + [(b, s * w, z - 1.2) for s in (1, -1)] + \
           [(b, s * max(w - 0.6, 0.3), z) for s in (1, -1)]


def loft(secs):
    return union(H(*(a + b)) for a, b in zip(secs, secs[1:]))


def up_hull():
    return loft([upper_sec(*r) for r in FRS])


def burun_alti():
    """Usturmacanin burunda kesilen kismi: alt kenar basa dogru duz yukselir, dis kalmaz."""
    z0 = zd(0.0) - 2.9
    return H(*[(u, y, z) for y in (-20, 20)
               for u, z in ((-3.0, z0 + 0.705), (-3.0, 5.0), (12.5, 5.0), (12.5, z0 - 2.9375))])


def strake():
    """Borda usturmacasi: alti 45 derece."""
    out = []
    for s in (1, -1):
        secs = []
        for _, _, b, w, z in FRS:
            i = max(w - 1.1, 0.05)
            secs.append([(b, s * i, z - 3.9), (b, s * max(w - 0.6, 0.3), z - 3.9), (b, s * w, z - 3.3),
                         (b, s * w, z - 1.3), (b, s * max(w - 0.6, 0.3), z - 0.9), (b, s * i, z - 0.9)])
        out.append(loft(secs))
    return union(out) - box(155.0, 180, -30, 30, 0, 30) - burun_alti()


# su alti: (u_su_hatti, yari en, u_omurga, omurga z)
UW = [(12, 0.05, 14, -1.0), (17, 2.5, 20, -4.5), (27, 8.0, 30, -7.5), (42, 13.5, 42, KEEL), (65, 17.5, 65, KEEL),
      (125, 18.5, 125, KEEL), (150, 18.2, 150, KEEL), (168.3, 17.6, 168.3, -8.0)]


def down_hull():
    cols = np.array(UW, float).T
    secs = []
    for a in samples(cols[0]):
        w = float(np.interp(a, FRS[:, 0], FRS[:, 1]))
        k = a + float(pchip(cols[0], cols[2] - cols[0], a))
        zk = float(pchip(cols[0], cols[3], a))
        bk = min(4.5, w * 0.6)
        secs.append([(a, s * w, 0) for s in (1, -1)] + [(a, s * max(w * 0.88, bk), zk * 0.38) for s in (1, -1)] +
                    [(k, s * bk, zk) for s in (1, -1)])
    h = loft(secs)
    for s in (1, -1):                                             # su jeti agizlari
        h += rod((167.5, s * 7.0, -3.4), (169.3, s * 7.0, -3.4), 2.4) - \
             rod((168.3, s * 7.0, -3.4), (171, s * 7.0, -3.4), 1.3)
    return h


def top_skin(m, t=0.45):
    """Yukari bakan yuzlerdeki ince kabuk (guverte boyasi)."""
    return m - m.translate([0, 0, -t])


def wedge(pts_u_z, w0, w1=None):
    """Yandan profil (u, z), y yonunde +-w0 (w1: ust noktalar icin)."""
    zmin = min(z for _, z in pts_u_z)
    w1 = w0 if w1 is None else w1
    return H(*[(u, s * (w0 if z <= zmin + 0.01 else w1), z) for u, z in pts_u_z for s in (1, -1)])


# ---------------- ince yuzey ayrintisi ----------------
def yan_oluk(base, side, u0, u1, z0, z1, d=0.3):
    return engrave(base, side, side_prism(rrect(u0, u1, z0, z1, 0.05), side), d)


def cerceve(base, side, u0, u1, z0, z1, r=0.4):
    return engrave(base, side, side_prism(outline(u0, u1, z0, z1, r), side), 0.3)


def yan_kutu(base, side, u0, u1, z0, z1, h=0.45):
    return relief(base, side, side_prism(rrect(u0, u1, z0, z1, 0.1), side), h)


def kapak(u, y, lu, ly, z):
    """Guverte kapagi: kabarik levha, iki mentese, kulp yarigi."""
    p = box(u, u + lu, y - ly / 2, y + ly / 2, z - 0.3, z + 0.45)
    p -= box(u + lu - 1.0, u + lu - 0.55, y - ly / 4, y + ly / 4, z + 0.18, z + 1)
    for d in (-ly / 3, ly / 3):
        p += box(u - 0.45, u + 0.1, y + d - 0.3, y + d + 0.3, z - 0.3, z + 0.45)
    return p


def serpinti(p0, p1, p2, w=0.9):
    """Basta asagi kivrilan serpinti citasi: (u, z) uc noktali egri."""
    t = np.linspace(0, 1, 16)[:, None]
    c = (1 - t) ** 2 * np.array(p0) + 2 * t * (1 - t) * np.array(p1) + t ** 2 * np.array(p2)
    pts = [(X(u), z) for u, z in c] + [(X(u), z + w) for u, z in c[::-1]]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return CrossSection([pts if area > 0 else pts[::-1]])


# ------------------------------------------------------------ parcalar
def build():
    paint = {}
    # ---- ust govde
    hullU = up_hull()
    g = hullU + strake() - box(155.0, 175, -30, 30, STERN, 30)      # kic platformu
    # ortadaki yukseltilmis guverte (burna dogru sivrilen)
    plat = union([H(*[(u, s * y, z) for u, y, z in ((14, 0.6, D - 1), (40, 8.5, D - 1), (16, 0.3, PLAT + 2.0),
                                                    (40, 7.0, PLAT)) for s in (1, -1)]),
                  H(*[(u, s * y, z) for u, y, z in ((40, 8.5, D - 1), (70, 14.0, D - 1), (40, 7.0, PLAT),
                                                    (70, 12.0, PLAT)) for s in (1, -1)]),
                  H(*[(u, s * y, z) for u, y, z in ((70, 14.0, D - 1), (96, 11.0, D - 1), (70, 12.0, PLAT),
                                                    (92, 9.5, PLAT)) for s in (1, -1)])])
    g += plat
    radom = Manifold()
    for y in (-7.4, 7.4):                                           # gri kubbe antenler
        g += dome(51.0, y, PLAT + 2.2, 2.6, PLAT - 1.2)
        radom += Manifold.sphere(2.62, 48).translate([X(51.0), y, PLAT + 2.2])
    for u, w in ((9.0, 3.0), (26.0, 1.6)):                          # koc boynuzlari
        zz = zd(u) if u < 10 else PLAT + 0.3
        for y in (-w * 0.45, w * 0.45):
            g += cyl(u, y, zz - 1.8, zz + 1.1, 0.55, seg=24)
        g += rod((u, -w, zz + 1.1), (u, w, zz + 1.1), 0.45)
    g += cyl(2.6, 0, zd(2.6) - 1.0, zd(2.6) + 1.8, 0.45, seg=24)    # bas feneri diregi
    for s in (1, -1):
        for u in (30.0, 149.0, 152.5):                              # babalar
            g += cyl(u, s * (bd(u) - 3.6), zd(u) - 0.6, zd(u) + 1.3, 0.5, seg=24)
        g += railing([(float(u), s * 9.6, PLAT) for u in np.arange(77.0, 87.0, 2.2)], h=1.8)
    g += railing([(87.8, float(y), PLAT) for y in np.arange(-6.0, 6.1, 2.4)], h=2.0)
    for s in (1, -1):                                               # guverte kapaklari
        plate = rrect(87.5, 96.5, *sorted([s * 12.6, s * 16.0]), 0.8)
        g += plate.extrude(0.8).translate([0, 0, D - 0.4])
        inner = plate.offset(-0.7, JoinType.Round, 2.0, 24)
        g -= (inner - inner.offset(-0.45, JoinType.Round, 2.0, 24)).extrude(0.8).translate([0, 0, D + 0.05])
        for k in range(3):                                          # kablo kanallari
            u = 98.0 + 2.6 * k
            g += H(*[(uu, s * y + t, z) for uu, y in ((u, 9.4 + 0.3 * k), (u - 3.6, 11.6 + 0.3 * k))
                     for t in (-0.25, 0.25) for z in (D - 0.3, D + 0.4)])
    # kic cercevesi: geriye yatik merdiven
    fu = lambda z: 158.0 + (z - STERN) * 0.36
    ztop = STERN + 15.0
    for s in (1, -1):
        g += H(*[(fu(z) + du, s * 6.0 + t, z) for t in (-0.8, 0.8) for z in (STERN - 0.1, ztop) for du in (0.0, 1.7)])
        g += H(*[(fu(z) + 1.0 + du, s * y, z) for du in (0.0, 1.2) for y, z in
                 ((6.0, ztop - 4.2), (6.0, ztop - 1.2), (3.0, ztop - 1.2))])          # kose takviyesi
    for z in (STERN + 4.0, STERN + 7.5, STERN + 11.0, ztop - 1.4):
        g += box(fu(z), fu(z) + 1.7, -6.0, 6.0, z, z + 1.4)
    roller = rod((fu(ztop - 1.4) + 0.9, -2.2, ztop - 1.9), (fu(ztop - 1.4) + 0.9, 2.2, ztop - 1.9), 1.3)
    g += roller
    g += H(*[(u, y, z) for y in (-0.8, 0.8) for u, z in
             ((fu(ztop - 3.0) + 1.5, ztop - 3.0), (fu(ztop) + 1.5, ztop), (fu(ztop) + 3.6, ztop),
              (fu(ztop) + 3.6, ztop - 1.0))])
    # yanlardaki koyu kabarik bantlar
    us = samples([22.0, 150.0], 3.0)
    wedge_in = lambda u: float(np.interp(u, [22, 60, 100, 150], [4.6, 5.8, 5.8, 3.8]))
    bant = []
    for p, q in zip(us, us[1:]):
        for s in (1, -1):
            bant.append(H(*[(u, s * (bd(u) - off), zd(u) + dz) for u in (p, q)
                            for off in (2.7, wedge_in(u)) for dz in (-0.4, 0.5)]))
    bant = union(bant)
    g += bant
    for s in (1, -1):                                               # yakit kapagi
        g += cyl(73.0, s * (bd(73) - 4.2), D + 0.3, D + 0.95, 1.2, seg=40)
    caps = union(cyl(73.0, s * (bd(73) - 4.2), D + 0.3, D + 1.0, 1.25, seg=40) for s in (1, -1))
    # guverte panel cizgileri
    lines = Manifold()
    for s in (1, -1):
        for p, q in zip(samples([12.0, 154.0], 3.0), samples([12.0, 154.0], 3.0)[1:]):
            lines += H(*[(u, s * max(bd(u) - off, 0.2), zd(u) + dz) for u in (p, q)
                         for off in (1.75, 2.2) for dz in (-0.35, 1.0)])
        for u in (119.0, 134.0):                                    # baglama halkalari
            for y in (s * 14.3,):
                ring_ = CrossSection.circle(1.0, 24) - CrossSection.circle(0.55, 24)
                lines += ring_.extrude(0.7).translate([X(u), y, D - 0.35])
        for y in (11.5, 13.3, 15.1):                                # kic platformu oluklari
            lines += box(157.5, 165.5, s * y - 0.23, s * y + 0.23, STERN - 0.35, STERN + 0.05)
    g -= lines
    cs, _ = text_cs("TCB1201", 3.6)
    cs = cs.scale([0.9, 1.0])
    hull0, borda, boya = g, Manifold(), Manifold()
    for s in (1, -1):
        t = cs.mirror([1, 0]) if s > 0 else cs
        borda += relief45(hull0, s, t.translate([X(113.0), 1.5]), 0.3)
        genis = side_prism(t.offset(0.04, JoinType.Miter).translate([X(113.0), 1.5]), s)
        boya += (hull0.translate([0, s * 0.35, 0]) - hull0.translate([0, -s * 0.05, 0])) ^ genis
    g += borda
    ust_kabuk = g - g.translate([0, 0, -0.28])
    oyuk, ekle, kaymaz = [], [], []
    for u in (20.0, 34.0, 46.5, 66.0, 97.6, 114.5):                   # enine panel cizgileri
        w = bd(u) - 6.4 if u > 22 else bd(u) - 2.6
        oyuk.append(ust_kabuk ^ box(u, u + 0.45, -w, w, D - 0.5, 40))
    for u0, u1, y0, y1 in ((100.0, 113.0, 12.6, 15.2), (139.5, 147.5, 9.6, 14.8), (66.0, 72.5, 13.6, 15.6)):                          # kaymaz alanlar
        for s in (1, -1):
            a, b = sorted([s * y0, s * y1])
            izgara = union([box(u0, u1, y, y + 0.45, D - 1, 40) for y in np.arange(a, b - 0.4, 0.95)])
            oyuk.append(ust_kabuk ^ izgara)
            kaymaz.append(box(u0, u1, a, b, D - 0.6, PLAT + 4))
    for u, y, lu, ly in ((149.0, 11.0, 3.6, 3.2), (121.0, 15.0, 3.0, 2.4), (90.5, 4.2, 3.6, 3.0),
                         (75.0, 15.0, 2.8, 2.2)):
        for s in (1, -1):
            zz = PLAT if u == 90.5 else D
            ekle.append(kapak(u, s * y, lu, ly, zz))
    for s in (1, -1):
        for u in (12.0, 38.0, 58.0, 82.0, 108.0, 134.0, 151.0):              # mapa
            y = s * (bd(u) - 1.0)
            ekle.append(cyl(u, y, zd(u) - 0.6, zd(u) + 0.5, 0.65, seg=20) - cyl(u, y, zd(u) + 0.1, zd(u) + 2, 0.25, seg=12))
        boy = []                                                             # usturmaca ek yerleri
        for u in np.arange(16.0, 154.0, 9.5):
            boy.append(box(u, u + 0.45, -30, 30, zd(u) - 4.5, zd(u) - 0.85))
        dis = g - g.translate([0, s * 0.3, 0])
        oyuk.append(dis ^ union(boy) ^ box(0, 160, *sorted([s * 0.5, s * 30]), 0, 40))
    g += union(ekle)
    g -= union(oyuk)
    cita = []                                                                # bas serpinti citalari
    for s in (1, -1):
        for egri in (((14.0, 7.4), (24.0, 3.8), (44.0, 2.0)), ((19.0, 3.6), (30.0, 1.4), (46.0, 0.4)),
                     ((27.0, 7.0), (38.0, 4.6), (55.0, 3.9))):
            cita.append(relief(hullU, s, side_prism(serpinti(*egri), s), 0.5))
    g += union(cita)
    for c, z in ((P_KOPRU, PLAT), (P_SILAH, PLAT), (P_DIREK, D), (P_VINC, D)):
        g += pin(c, z)
    g -= socket(KEY, 0.0)
    band = loft([[(b, s * (w + 1), z - dz) for s in (1, -1) for dz in (4.0, 0.9)] for _, _, b, w, z in FRS])
    core = loft([[(b + 0.6 * max(1 - b / 8, 0), s * max(w - 1.1, 0.05), z - dz) for s in (1, -1) for dz in (4.5, 0.0)]
                 for _, _, b, w, z in FRS])
    fender = band - core - burun_alti()
    deck = top_skin(g) ^ union([box(-5, 175, -30, 30, STERN - 0.5, PLAT + 5.0)])
    side = (plat - box(0, 200, -30, 30, PLAT - 0.35, 40)) ^ box(14, 96, -20, 20, D + 0.05, 30)
    serit = loft([[(b, s * (w + 1), z - dz) for s in (1, -1) for dz in (2.6, 1.9)] for _, _, b, w, z in FRS])
    paint["ust"] = [("gri", radom), ("koyu", roller), ("beyaz", boya), ("serit", lines), ("serit", union(cita)),
                    ("serit", serit - core), ("fender", fender), ("serit", caps), ("koyu", side), ("koyu", bant), ("koyu", union(kaymaz)),
                    ("guverte", deck)]

    # ---- alt govde
    a = down_hull()
    dip = a - a.translate([0, 0, 0.3])
    a -= union(dip ^ box(u0, 128.0, *sorted([s * y, s * (y + 0.6)]), -20, -0.5)
               for s in (1, -1) for y, u0 in ((8.0, 66.0), (12.5, 78.0)))
    for s in (1, -1):                                                        # jet yonlendirici
        a += H(*[(u, s * 7.0 + t, z) for t in (-2.2, 2.2) for u, z in
                 ((168.0, 0.0), (169.3, 0.0), (169.3, -0.7), (168.0, -1.8))])
    a -= socket(KEY, 0.0, d=-1) + socket(P_STAND, KEEL)
    paint["alt"] = []

    # ---- kopru blogu (koseli ust yapi)
    k = H(*[(u, s * y, z) for u, y, z in ((51.0, 4.0, PLAT), (56.0, 7.5, PLAT), (70.0, 7.5, PLAT), (53.5, 3.0, PLAT + 4.0),
                                          (59.0, 5.0, PLAT + 8.0), (68.5, 5.0, PLAT + 8.0), (70.0, 6.0, PLAT + 5.0))
            for s in (1, -1)])
    k0 = k
    glass = Manifold()
    for s in (1, -1):
        w = H(*[(u, s * y, z) for u, z in ((55.0, PLAT + 2.8), (61.5, PLAT + 6.6), (63.0, PLAT + 2.8)) for y in (3.0, 12)])
        gl = w ^ (k - k.translate([0, -s * 0.5, 0]))
        k -= w ^ (k - k.translate([0, -s * 0.35, 0]))
        glass += gl
    base_k = k
    for s in (1, -1):
        slit = side_prism(rrect(65.5, 68.0, PLAT + 4.0, PLAT + 5.2, 0.2), s)
        k -= engrave(base_k, s, slit, 0.5)
        glass += engrave(base_k, s, slit, 0.9)
        k -= engrave(base_k, s, side_prism(outline(60.5, 64.5, PLAT + 0.6, PLAT + 2.4, 0.4), s))
        k += whip(67.6, s * 3.8, PLAT + 7.9, 6.5)
        k += box(60.0, 61.2, s * 3.6 - 0.45, s * 3.6 + 0.45, PLAT + 7.9, PLAT + 9.0)
    k -= (rrect(62.5, 66.5, -2.6, 2.6, 0.5) - rrect(63.0, 66.0, -2.1, 2.1, 0.2)).extrude(1.0).translate([0, 0, PLAT + 7.65])
    on_yuz = k - k.translate([-0.45, 0, 0])
    for y0, y1 in ((-3.3, -0.35), (0.35, 3.3)):                              # on camlar
        pr = box(52, 61, y0, y1, PLAT + 4.7, PLAT + 7.0)
        k -= on_yuz ^ pr
        glass += (k0 ^ pr) - (k0.translate([-1.0, 0, 0]))
    yan = k
    yesil, kirmizi = Manifold(), Manifold()
    for s in (1, -1):
        k -= yan_oluk(yan, s, 66.8, 67.25, PLAT + 0.5, PLAT + 3.6)
        k += yan_kutu(yan, s, 68.4, 69.4, PLAT + 1.6, PLAT + 2.4)
        f = box(67.0, 68.4, *sorted([s * 5.0, s * 6.8]), PLAT + 6.2, PLAT + 7.2)   # seyir feneri rafi
        f += H(*[(u, s * y, z) for u in (67.0, 68.4) for y, z in
                 ((5.0, PLAT + 4.45), (6.8, PLAT + 6.25), (5.0, PLAT + 6.25))])
        k += f
        if s > 0:
            kirmizi = f - box(60, 80, -5.6, 5.6, 0, 60)
        else:
            yesil = f - box(60, 80, -5.6, 5.6, 0, 60)
    k -= socket(P_KOPRU, PLAT)
    paint["kopru"] = [("cam", glass), ("bayrak", kirmizi), ("yesil", yesil)]

    # ---- silah istasyonu (arka yuzu tablada basilir)
    w = wedge([(75.0, PLAT), (86.0, PLAT), (75.0, PLAT + 6.5), (86.0, PLAT + 6.5)], 4.2)
    w += H(*[(u, y, z) for u, y, z in
             ((86, -6.5, PLAT + 6.4), (86, 5.0, PLAT + 6.4), (74.0, -6.5, PLAT + 6.4), (74.0, 5.0, PLAT + 6.4),
              (86, -6.5, PLAT + 12.5), (86, 5.0, PLAT + 12.5), (77.0, -6.5, PLAT + 12.5), (77.0, 5.0, PLAT + 12.5),
              (74.0, -6.5, PLAT + 9.5), (74.0, 5.0, PLAT + 9.5))])
    sensor = box(76.0, 86, 4.9, 8.2, PLAT + 7.0, PLAT + 14.5)        # yandaki elektro-optik kutu
    w += sensor
    lens = box(75.6, 76.45, 5.6, 7.5, PLAT + 10.5, PLAT + 13.5)
    w += lens
    w += rod((74.5, -1.5, PLAT + 9.1), (62.0, -1.5, PLAT + 9.1), 0.9)
    w += box(70.0, 74.6, -2.8, -0.2, PLAT + 7.8, PLAT + 10.4)         # namlu yatagi
    w -= box(77.0, 83.0, -7.2, -5.9, PLAT + 9.0, PLAT + 11.0)          # yan bosluk
    w += box(79.0, 86.0, -8.0, -6.4, PLAT + 6.6, PLAT + 8.6)          # muhimmat kutusu
    for u in (78.0, 81.5):                                             # ust kapak cizgileri
        w -= box(u, u + 0.45, -6.6, 4.9, PLAT + 12.15, PLAT + 13)
    w -= box(79.0, 86.1, -1.0, -0.55, PLAT + 12.15, PLAT + 13)
    for z in (PLAT + 8.6, PLAT + 11.6):
        w -= box(78.0, 86.1, 7.8, 8.5, z, z + 0.45)
    w += rod((75.2, -4.5, PLAT + 10.0), (74.0, -4.5, PLAT + 10.0), 0.8)     # ikinci mercek
    w += rod((74.5, 2.6, PLAT + 9.4), (73.2, 2.6, PLAT + 9.4), 0.6)
    govde_w = w
    for s in (1, -1):
        w -= cerceve(govde_w, s, 77.0, 81.0, PLAT + 1.0, PLAT + 5.2)
        w -= cerceve(govde_w, s, 81.8, 85.2, PLAT + 1.0, PLAT + 5.2)
        w += yan_kutu(govde_w, s, 79.4, 80.0, PLAT + 2.6, PLAT + 3.6)
        for u in (76.0, 84.0):
            w += yan_kutu(govde_w, s, u, u + 0.7, PLAT + 7.0, PLAT + 7.7)
    for u in (64.0, 68.0, 72.0):                                             # namlu bilezikleri
        w += rod((u, -1.5, PLAT + 9.1), (u - 0.6, -1.5, PLAT + 9.1), 1.05)
    w += rod((62.0, -1.5, PLAT + 9.1), (60.8, -1.5, PLAT + 9.1), 1.05) - rod((61.6, -1.5, PLAT + 9.1), (60, -1.5, PLAT + 9.1), 0.5)
    w -= socket(P_SILAH, PLAT)
    paint["silah"] = [("cam", lens), ("koyu", box(55, 74, -5, 2, PLAT, 40))]

    # ---- direk
    z0, uc = D, 106.0
    base = wedge([(98.4, z0), (114.0, z0), (100.6, z0 + 7.5), (111.4, z0 + 7.5)], 6.6, 4.6)
    rr = lambda z: 4.5 - (z - z0 - 7.4) * (1.5 / 19.6)                    # govde yaricapi
    d = base + cyl(uc, 0, z0 + 7.4, z0 + 27.0, rr(z0 + 7.4), rr(z0 + 27.0))
    d += cyl(uc, 0, z0 + 25.0, z0 + 27.0, 2.9, 4.6) + cyl(uc, 0, z0 + 26.98, z0 + 28.0, 4.6)   # tabla
    # yassi radar kubbesi, basa dogru cikik
    d += Manifold.batch_hull([cyl(uc, 0, z0 + 25.6, z0 + 25.7, 2.9), cyl(103.6, 0, z0 + 30.2, z0 + 30.3, 4.3)])
    disc = cyl(103.6, 0, z0 + 30.25, z0 + 32.8, 4.3) + cyl(103.6, 0, z0 + 32.78, z0 + 33.8, 4.3, 3.4)
    d += disc
    ball = Manifold.sphere(2.3, 48).translate([X(104.6), 0, z0 + 37.6])
    d += dome(104.6, 0, z0 + 37.6, 2.3, z0 + 33.4)                          # kamera kuresi
    d += rod((103.4, 0, z0 + 37.6), (102.0, 0, z0 + 37.6), 0.7)
    lens = rod((102.6, 0, z0 + 37.6), (101.9, 0, z0 + 37.6), 0.75)
    ant = Manifold()
    for s in (1, -1):                                                       # iki yandan yukselen antenler
        p = lambda z, s=s: (106.6 + (z - z0 - 27) * 0.05, s * (3.4 + (z - z0 - 27) * 0.11), z)
        for za, zb, ra, rb in ((27.0, 36.0, 1.2, 0.9), (36.0, 47.0, 0.9, 0.8)):
            pa, pb = p(z0 + za), p(z0 + zb)
            d += Manifold.batch_hull([cyl(pa[0], pa[1], pa[2], pa[2] + 0.1, ra), cyl(pb[0], pb[1], pb[2], pb[2] + 0.1, rb)])
        u, y, z = p(z0 + 42.0)
        head = cyl(u, y, z - 1.2, z, 0.8, 1.5) + cyl(u, y, z - 0.02, z + 3.6, 1.5)
        d += head
        ant += head
        for du in (-0.75, 0.75):                                            # ince uclar
            u, y, z = p(z0 + 45.5)
            d += cyl(u + du, y, z - 0.5, z0 + 50.0, 0.48, seg=16)
    # seyir isiklari: iki yanda kirmizi, beyaz, kirmizi
    reds, whites, blues = Manifold(), Manifold(), Manifold()
    for s in (1, -1):
        for i, zz in enumerate((z0 + 12.0, z0 + 16.5, z0 + 21.0)):
            hw = rr(zz)
            lamp = H(*[(u, s * y, z) for u in (uc - 0.9, uc + 0.9) for y, z in
                       ((hw - 0.4, zz - 1.2), (hw + 1.2, zz + 0.4), (hw + 1.2, zz + 1.7), (hw - 0.5, zz + 1.7))])
            d += lamp
            if i == 1:
                whites += lamp
            else:
                reds += lamp
    arm = H(*[(u, -y, z) for u in (uc + 0.6, uc + 1.8) for y, z in
              ((rr(z0 + 22.0) - 0.5, z0 + 21.4), (rr(z0 + 25.0) - 0.5, z0 + 25.0), (6.4, z0 + 25.0),
               (6.4, z0 + 24.2))])
    mavi = cyl(uc + 1.2, -6.0, z0 + 24.98, z0 + 26.8, 0.8)
    d += arm + mavi
    blues += mavi
    for z, h_ in ((z0 + 14.0, 2.2), (z0 + 20.5, 1.6)):                      # on yuz kutulari
        f = uc - rr(z)
        d += H(*[(u, y, zz) for y in (-1.1, 1.1) for u, zz in
                 ((f + 0.6, z - 1.3), (f - 0.7, z), (f - 0.7, z + h_), (f + 0.6, z + h_))])
    for z in (z0 + 9.5, z0 + 24.0):                                          # govde bilezikleri
        d += cyl(uc, 0, z - 0.6, z, rr(z - 0.6) - 0.05, rr(z) + 0.45) + cyl(uc, 0, z - 0.02, z + 0.45, rr(z) + 0.45)
    ray = lambda y: H(*[(uc + rr(z) + du, y + t, z) for z in (z0 + 9.8, z0 + 23.6) for du in (-0.4, 0.5)
                        for t in (-0.25, 0.25)])
    d += ray(-0.9) + ray(0.9)                                                # arka merdiven
    for z in np.arange(z0 + 10.6, z0 + 23.0, 1.35):
        d += box(uc + rr(z) - 0.2, uc + rr(z) + 0.5, -0.9, 0.9, z, z + 0.45)
    for s in (1, -1):                                                        # yan fener ve kamera braketleri
        for z in (z0 + 9.6,):
            d += H(*[(u, s * y, zz) for u in (uc - 2.6, uc - 1.6) for y, zz in
                     ((rr(z) - 1.0, z - 2.0), (rr(z) + 0.9, z), (rr(z) - 1.0, z))])
            d += cyl(uc - 2.1, s * (rr(z) + 0.2), z - 0.05, z + 1.5, 0.75, seg=20)
        d += cyl(uc + 3.0, s * 2.8, z0 + 27.9, z0 + 29.6, 0.45, seg=16)
    d -= socket(P_DIREK, D)
    paint["direk"] = [("cam", lens), ("bayrak", reds), ("mavi", blues), ("beyaz", whites), ("beyaz", disc),
                      ("gri", ball), ("koyu", ant), ("koyu", base ^ box(90, 120, -20, 20, D, D + 7.4))]

    # ---- vinc (kic guvertesindeki sari vinc)
    v = wedge([(137.0, D), (153.0, D), (137.0, D + 5.0), (153.0, D + 5.0)], 8.0)
    yellow = H(*[(u, s * y, z) for s in (1, -1) for u, y, z in
                 ((139.0, 6.0, D + 4.9), (152.0, 6.0, D + 4.9), (139.0, 6.0, D + 9.0), (141.5, 5.0, D + 12.5),
                  (146.0, 5.0, D + 12.5), (152.0, 6.0, D + 8.0))])
    v += yellow
    drum = Manifold()
    for s in (1, -1):
        hole = rod((144.0, s * 4.2, D + 8.2), (144.0, s * 9, D + 8.2), 2.4, 48)
        v -= hole
        drum += rod((144.0, s * 3.4, D + 8.2), (144.0, s * 4.25, D + 8.2), 2.6, 48) ^ yellow
    base_v = v
    for s in (1, -1):
        v -= engrave(base_v, s, side_prism(outline(141.0, 143.4, D + 0.8, D + 4.0, 0.3), s))
        v -= engrave(base_v, s, side_prism(outline(143.8, 146.2, D + 0.8, D + 4.0, 0.3), s))
        arm = H(*[(u, s * y, z) for y in (5.5, 6.5) for u, z in
                  ((141.0, D + 8.6), (141.6, D + 10.2), (150.5, D + 7.0), (150.5, D + 5.2))])
        v += arm
        v += rod((148.5, s * 5.8, D + 7.2), (148.5, s * 6.9, D + 7.2), 0.7)
    for y in (-3.0, 0.0, 3.0):                                        # tambur ustu teller
        v += box(142.0, 145.6, y - 0.3, y + 0.3, D + 12.4, D + 12.95)
    tambur = rod((139.4, 0.6, D + 7.9), (139.4, 7.0, D + 7.9), 2.9)
    tambur += box(137.5, 141.3, 0.6, 7.0, D + 4.9, D + 7.9)
    for y in (0.6, 6.55):                                                    # tambur flanslari
        tambur += rod((139.4, y, D + 7.9), (139.4, y + 0.45, D + 7.9), 3.3)
    for y in np.arange(1.7, 6.0, 1.0):                                       # halat sargisi
        tambur -= (rod((139.4, y, D + 7.9), (139.4, y + 0.45, D + 7.9), 3.4) -
                   rod((139.4, y - 1, D + 7.9), (139.4, y + 1, D + 7.9), 2.6))
    v += tambur
    kaide = v
    for s in (1, -1):
        for u in (137.8, 147.2, 151.6):                                      # civata baslari
            v += yan_kutu(kaide, s, u, u + 0.6, D + 0.7, D + 1.3)
        v += yan_kutu(kaide, s, 147.0, 150.0, D + 2.4, D + 2.85)             # kulp
        v += rod((150.4, s * 5.6, D + 6.0), (150.4, s * 7.2, D + 6.0), 1.1)  # yan makara
    v -= socket(P_VINC, D)
    paint["vinc"] = [("koyu", drum), ("beyaz", tambur ^ rod((139.4, 0.0, D + 7.9), (139.4, 8.0, D + 7.9), 3.0)), ("gri", union(H(*[(u, s * y, z) for y in (5.9, 7.0) for u, z in
                      ((141.0, D + 8.5), (141.6, D + 10.3), (150.6, D + 7.1), (150.6, D + 5.1))]) for s in (1, -1))),
                     ("sari", yellow)]

    # ---- kama
    zk = DEEP - 0.2
    kk = Manifold.batch_hull([slab(grow(KEY, -CH), -zk), slab(KEY, -zk + CH)])
    kk += KEY.extrude(2 * (zk - CH) + 0.02).translate([0, 0, -zk + CH - 0.01])
    kk += Manifold.batch_hull([slab(KEY, zk - CH - 0.01), slab(grow(KEY, -CH), zk - 0.01)])
    paint["kama"] = []

    parts = {"1_alt_govde": a, "2_ust_govde": g, "3_kopru_blogu": k, "4_silah_istasyonu": w, "5_direk": d,
             "6_vinc": v, "7_kama": kk}
    paint = dict(zip(parts, (paint[x] for x in ("alt", "ust", "kopru", "silah", "direk", "vinc", "kama"))))
    base_col = dict.fromkeys(parts, "gri")
    base_col["1_alt_govde"] = base_col["7_kama"] = "karina"
    return {n: merge(m) for n, m in parts.items()}, paint, base_col


def layers(m, paint, base):
    """Parcayi renk hacimlerine bol (cakismasiz, sirayla)."""
    out, rest = {}, m
    for col, reg in paint:
        take = merge(rest ^ reg)
        if take.volume() > 1e-4:
            out[col] = out[col] + take if col in out else take
        rest -= reg
    rest = merge(rest)
    out[base] = out[base] + rest if base in out else rest
    return out


# ------------------------------------------------------------ stand
STL_NAME = "SANCAR"
BASE_Z = KEEL - 7.0
SX0, SX1, SW, SH = 30.0, 155.0, 54.0, 10.0
def signature(uR, y, z):
    """Sag alt kosede OTS: 2.0 yuksek, 5.0 genis, 0.4 cizgi, 0.4 kabartma."""
    w, h, t = 1.4, 2.0, 0.4
    m = (h - t) / 2
    glyphs = [[(0, 0, w, t), (0, h - t, w, h), (0, 0, t, h), (w - t, 0, w, h)],
              [(0, h - t, w, h), ((w - t) / 2, 0, (w + t) / 2, h)],
              [(0, 0, w, t), (0, m, w, m + t), (0, h - t, w, h), (0, m, t, h), (w - t, 0, w, m + t)]]
    out = []
    for i, rs in enumerate(glyphs):
        for a, b, c, d in rs:
            # on yuz sancaga bakar: okuma yonu basa dogru (u azalir)
            out.append(box(uR + 5.0 - i * 1.8 - c, uR + 5.0 - i * 1.8 - a, y - 0.4, y + 0.05, z + b, z + d))
    return out


def stand(lower):
    f = 0.4
    s = sym(SX0 + f, SX1 - f, SW / 2 - f, SW / 2, BASE_Z - SH, BASE_Z - SH + f, SX0, SX1)
    s += sym(SX0, SX1, SW / 2, SW / 2, BASE_Z - SH + f - 0.01, BASE_Z)
    posts = union([box(48, 62, -12, 12, BASE_Z - 0.01, KEEL + 3.5), box(128, 140, -16, 16, BASE_Z - 0.01, KEEL + 4.0)])
    room = union(lower.translate([0, dy, dz]) for dy, dz in ((0, 0), (0.18, -0.18), (-0.18, -0.18), (0, -0.18)))
    posts -= room + socket(P_STAND, KEEL)        # pim yuvasinda besik artigi kalmasin
    s += posts + pin(P_STAND, KEEL - 0.18, PIN)
    cs, _ = text_cs(STL_NAME, 5.6)
    uc = (SX0 + SX1) / 2
    y = -SW / 2
    zt = BASE_Z - SH + 1.9
    txt = [cs.extrude(0.45).rotate([90, 0, 0]).translate([X(uc), y + 0.05, zt])]
    txt += signature(SX0 + 2.5, y, BASE_Z - SH + 1.2)
    txt = union(txt)
    s += txt
    return merge(s), txt


# ------------------------------------------------------------ disa aktarma
def place(flip, z):
    """flip: X ekseninde 180 derece (ters baski)."""
    return [[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, z]] if flip else [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, z]]


NAMES = ["1_alt_govde", "2_ust_govde", "3_kopru_blogu", "4_silah_istasyonu", "5_direk", "6_vinc", "7_kama"]
STAND = "8_stand"
PRINT = {
    "1_alt_govde": place(True, 0.0), "2_ust_govde": place(False, 0.0), "3_kopru_blogu": place(False, -PLAT),
    # silah istasyonu arka yuzunde, namlu yukari
    "4_silah_istasyonu": [[0, 0, -1, PLAT], [0, 1, 0, 0], [1, 0, 0, -X(86.0)]],
    "5_direk": place(False, -D), "6_vinc": place(False, -D),
    "7_kama": place(False, DEEP - 0.2), STAND: place(False, -(BASE_Z - SH)),
}
# takma sirasi ve sokulme yonu
EXPLODE = {"1_alt_govde": [0, 0, -30], "7_kama": [0, 0, -12], "2_ust_govde": [0, 0, 6],
           "3_kopru_blogu": [16, 0, 38], "4_silah_istasyonu": [2, 0, 54], "5_direk": [0, 0, 46],
           "6_vinc": [0, 0, 36], STAND: [0, 0, -52]}


def write_stl(m, path):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float32)
    t = np.asarray(mesh.tri_verts)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    d = np.zeros(len(t), dtype=[("n", "<f4", 3), ("a", "<f4", 3), ("b", "<f4", 3), ("c", "<f4", 3), ("x", "<u2")])
    d["n"], d["a"], d["b"], d["c"] = n, a, b, c
    with open(path, "wb") as f:
        f.write(b"SANCAR 1:75".ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(d.tobytes())


def clean(m):
    """float32'ye yuvarlaninca cakisan noktalari onceden birlestir."""
    mesh = m.to_mesh()
    v = np.round(np.asarray(mesh.vert_properties)[:, :3].astype(float) * 1000) / 1000
    t = np.asarray(mesh.tri_verts)
    uv, inv = np.unique(v, axis=0, return_inverse=True)
    t = inv.reshape(-1)[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    from manifold3d import Mesh
    r = Manifold(Mesh(vert_properties=uv.astype(np.float32), tri_verts=t.astype(np.uint32)))
    return r if not r.is_empty() else m


def main(out):
    stl, lay = os.path.join(out, "renksiz_STL"), os.path.join(out, "_katman")
    for d in (stl, lay):
        os.makedirs(d, exist_ok=True)
    parts, paint, base = build()
    st, txt = stand(parts["1_alt_govde"])
    parts[STAND] = st
    paint[STAND] = [("yazi", txt - box(SX0 - 1, SX1 + 1, -SW / 2 - 0.02, SW, -99, 99))]
    base[STAND] = "stand"
    half = box(-20, 220, -60, 0, -60, 90)
    for n in NAMES + [STAND]:
        m = parts[n]
        pm = m.transform(PRINT[n])
        bb = pm.bounding_box()
        pm = clean(pm.simplify(0.005).translate([0, 0, -bb[2]]))
        bb = pm.bounding_box()
        print(f"{n}: hacim={pm.volume():.0f} parca={len(pm.decompose())} "
              f"boyut={[round(bb[i + 3] - bb[i], 1) for i in range(3)]} zmin={bb[2]:.3f}")
        write_stl(pm, os.path.join(stl, f"{n}.stl"))
        for col, lm in layers(m, paint[n], base[n]).items():
            write_stl(lm, os.path.join(lay, f"{n}__{col}.stl"))
        write_stl(m - half, os.path.join(lay, f"kesit__{n}.stl"))
    json.dump({"names": NAMES, "stand": STAND, "explode": EXPLODE, "L": L},
              open(os.path.join(lay, "yerlesim.json"), "w"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)))
