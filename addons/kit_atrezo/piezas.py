"""Las piezas del kit. Cada funcion modela UNA pieza suelta y dice donde van sus luces.

p(P, rnd, n) -> lista de luces [(posicion, vatios, radio)]
  P = mallas por material   rnd = azar con semilla (boton Otra forma)   n = cuantas (velas, monedas...)
El origen es el punto de apoyo: la base, el gancho del techo o la placa de la pared (la lampara sale hacia -X).
"""
import math

import bmesh
from mathutils import Matrix, Quaternion, Vector, noise as mn

from .util import EX, EZ, suave

TAU = math.tau


def _v(x, y, z):
    return Vector((x, y, z))


def _farol(P, c, s=1.):
    """Cuerpo de farol de seis lados; c es el centro de la llama."""
    la = P["laton"]
    la.toro(c + EZ * .365 * s, (0, 1, 0), .03 * s, .008 * s, 20, 8)
    la.cil(c + EZ * .21 * s, c + EZ * .34 * s, .135 * s, .025 * s, 6)
    la.cil(c + EZ * .185 * s, c + EZ * .215 * s, .145 * s, n=6)
    la.cil(c - EZ * .17 * s, c - EZ * .135 * s, .125 * s, n=6)
    la.bola(c - EZ * .19 * s, .03 * s)
    for i in range(6):
        x, y = math.cos(TAU * i / 6) * s, math.sin(TAU * i / 6) * s
        la.cil(c + _v(.108 * x, .108 * y, -.15 * s), c + _v(.125 * x, .125 * y, .20 * s), .008 * s, n=8)
    P["bombilla"].bola(c, .045 * s, 16, (1, 1, 1.9))
    return c


def _cadena(P, a, largo):
    n = max(2, int(largo / .055))
    for i in range(n):
        P["hierro"].toro(a - EZ * largo * (i + .5) / n, (1, 0, 0) if i % 2 else (0, 1, 0), largo / n * .62, .0055, 14, 6)


def farol_pared(P, rnd, n):
    hi = P["hierro"]
    hi.caja(_v(-.02, 0, 0), (.04, .14, .36), .012)
    for z in (-.13, .13):
        P["laton"].perno(_v(-.04, 0, z), EX, .018)
    hi.tubo([_v(-.03, 0, .06), _v(-.03, 0, .36), _v(-.34, 0, .36), _v(-.34, 0, .24)], .018, .11, False)
    hi.barrido(suave([_v(-.04, 0, -.10), _v(-.16, 0, .02), _v(-.20, 0, .18), _v(-.28, 0, .33)], 6), lambda t: .010, 8)
    return [(_farol(P, _v(-.34, 0, -.13)), 34, .06)]


def farol_colgante(P, rnd, n):
    P["hierro"].cil(_v(0, 0, 0), _v(0, 0, -.03), .07, .05)
    _cadena(P, _v(0, 0, -.03), .62)
    return [(_farol(P, _v(0, 0, -1.03)), 34, .06)]


def farola(P, rnd, n):
    hi, la = P["hierro"], P["laton"]
    for r0, r1, z0, z1 in ((.22, .22, 0, .08), (.20, .13, .08, .22), (.11, .07, .22, .62), (.05, .042, .62, 2.35), (.045, .10, 2.35, 2.48)):
        hi.cil(_v(0, 0, z0), _v(0, 0, z1), r0, r1)
    for z, r in ((.22, .13), (.62, .075), (1.45, .055), (2.35, .055)):
        la.toro(_v(0, 0, z), EZ, r, .014, 32, 8)
    for i in range(8):
        x, y = math.cos(TAU * i / 8), math.sin(TAU * i / 8)
        hi.cil(_v(.095 * x, .095 * y, .24), _v(.062 * x, .062 * y, .60), .012, n=6)
    for y in (-1, 1):
        hi.barrido(suave([_v(0, 0, 2.05), _v(0, y * .16, 2.12), _v(0, y * .20, 2.26), _v(0, y * .10, 2.34)], 6), lambda t: .011, 8)
    return [(_farol(P, _v(0, 0, 2.72), 1.35), 70, .08)]


def lampara_jaula(P, rnd, n):
    hi, la = P["hierro"], P["laton"]
    hi.cil(_v(0, 0, 0), _v(0, 0, -.03), .07, .05)
    hi.cil(_v(0, 0, -.03), _v(0, 0, -.55), .006, n=8)
    la.cil(_v(0, 0, -.55), _v(0, 0, -.65), .03, .05)
    la.cil(_v(0, 0, -.65), _v(0, 0, -.68), .062)
    for i in range(8):
        x, y = math.cos(TAU * i / 8), math.sin(TAU * i / 8)
        hi.barrido(suave([_v(.055 * x, .055 * y, -.68), _v(.12 * x, .12 * y, -.78), _v(.11 * x, .11 * y, -.92), _v(.02 * x, .02 * y, -1.)], 6), lambda t: .005, 6)
    for z, r in ((-.78, .12), (-.90, .115)):
        hi.toro(_v(0, 0, z), EZ, r, .0055, 32, 6)
    hi.bola(_v(0, 0, -1.), .022)
    c = _v(0, 0, -.82)
    P["bombilla"].bola(c, .05, 20, (1, 1, 1.35))
    return [(c, 45, .06)]


def farol_mano(P, rnd, n):
    c = _farol(P, _v(0, 0, .222))
    P["laton"].barrido(suave([_v(0, -.13, .41), _v(0, -.13, .56), _v(0, 0, .65), _v(0, .13, .56), _v(0, .13, .41)], 7), lambda t: .007, 8)
    for y in (-1, 1):
        P["laton"].cil(_v(0, y * .13, .41), _v(0, y * .10, .41), .012, n=10)
    return [(c, 20, .05)]


def _vela(P, base, h, r, rnd, charco=True):
    c, b = P["cera"], Vector(base)
    hu = min(h * .3, rnd.uniform(.012, .026))
    perfil = [(0, 1.1), (.02, 1.02), (h * .4, 1.), (h * .7, .97), (h - .015, 1.03), (h, 1.), (h + .004, .86), (h - hu * .5, .62), (h - hu, .03)]
    sd, m, filas = rnd.uniform(0, 99), 24, []
    for z, k in perfil:
        fila = []
        for j in range(m):
            t = TAU * j / m
            e = k * r * (1 + .10 * mn.noise((math.cos(t) * 2 + sd, math.sin(t) * 2, z * 6)))
            fila.append(c.bm.verts.new(b + _v(e * math.cos(t), e * math.sin(t), z)))
        filas.append(fila)
    for A, B in zip(filas, filas[1:]):
        for j in range(m):
            c.bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    c.bm.faces.new(filas[0][::-1])
    c.bm.faces.new(filas[-1])
    for _ in range(rnd.randint(3, 7)):
        t, l, g = rnd.uniform(0, TAU), rnd.uniform(.25, .9) * h, rnd.uniform(.0045, .009)
        u = _v(math.cos(t), math.sin(t), 0) * r
        c.barrido(suave([b + u * .7 + EZ * (h + .004), b + u + EZ * (h - .008), b + u * 1.05 + EZ * (h - l * .6), b + u * 1.08 + EZ * (h - l)], 4),
                  lambda s: g * (.8 + .9 * s ** 3), 8, 0, rnd)
    if charco:
        ch = [[c.bm.verts.new(b + _v(math.cos(TAU * j / 28), math.sin(TAU * j / 28), 0) * r * f *
                              (1.55 + .7 * mn.noise((math.cos(TAU * j / 28) * 1.3 + sd, math.sin(TAU * j / 28) * 1.3, 1))) + EZ * z)
               for j in range(28)] for z, f in ((.009, .86), (0., 1.))]
        c.bm.faces.new(ch[0])
        for j in range(28):
            c.bm.faces.new((ch[0][j], ch[1][j], ch[1][(j + 1) % 28], ch[0][(j + 1) % 28]))
    P["mecha"].cil(b + EZ * (h - .01), b + EZ * (h + .018), .0032, n=6)
    P["llama"].barrido([b + EZ * (h + .006 + .009 * t) for t in range(11)],
                       lambda t: .0145 * math.sin(math.pi * min(1, t * .80 + .17)) ** 1.1 + .0004, 12, 0, rnd)
    return b + EZ * (h + .06)


def vela(P, rnd, n):
    return [(_vela(P, (0, 0, 0), rnd.uniform(.12, .36), rnd.uniform(.034, .052), rnd), 3, .03)]


def grupo_velas(P, rnd, n):
    """Grupo pequeno con una sola luz, para que el render no vaya lento."""
    pts, R = [], .06 + .055 * math.sqrt(n)
    for _ in range(n * 80):
        if len(pts) == n:
            break
        a, d = rnd.uniform(0, TAU), R * math.sqrt(rnd.random())
        p = _v(d * math.cos(a), d * math.sin(a), 0)
        if all((p - q).length > .105 for q in pts):
            pts.append(p)
    tops = [_vela(P, p, rnd.uniform(.08, .38), rnd.uniform(.032, .05), rnd) for p in pts]
    c = sum(tops, Vector()) / len(tops)
    c.z = max(t.z for t in tops) + .08
    return [(c, 3. * len(tops) ** .8, .10)]


def candelabro(P, rnd, n):
    la = P["laton"]
    for r0, r1, z0, z1 in ((.14, .14, 0, .015), (.13, .04, .015, .07), (.022, .018, .07, .40)):
        la.cil(_v(0, 0, z0), _v(0, 0, z1), r0, r1, 32)
    for z, r in ((.07, .04), (.20, .03), (.36, .03)):
        la.toro(_v(0, 0, z), EZ, r, .010, 28, 8)
    tops = []
    for y, z in ((0, .46), (-.19, .40), (.19, .40)):
        if y:
            la.barrido(suave([_v(0, 0, .28), _v(0, y * .5, .22), _v(0, y, .28), _v(0, y, z)], 7), lambda t: .010, 10)
        else:
            la.cil(_v(0, 0, .40), _v(0, 0, z), .016)
        la.cil(_v(0, y, z), _v(0, y, z + .012), .03, .058, 24)
        la.cil(_v(0, y, z + .01), _v(0, y, z + .045), .028, n=20)
        tops.append(_vela(P, _v(0, y, z + .03), rnd.uniform(.13, .22), .022, rnd, False))
    c = sum(tops, Vector()) / 3
    return [(c + EZ * .06, 8, .10)]


def libros(P, rnd, n):
    z = 0.
    for _ in range(n):
        g, q = rnd.uniform(.028, .05), Quaternion(EZ, rnd.uniform(-.5, .5))
        a, b = rnd.uniform(.17, .21), rnd.uniform(.24, .28)
        d = _v(rnd.uniform(-.015, .015), rnd.uniform(-.015, .015), 0)
        P["papel"].caja(d + EZ * (z + g / 2 + .005), (a - .012, b - .016, g), 0, q)
        for zz in (.003, g + .007):
            P["cuero"].caja(d + EZ * (z + zz), (a, b, .006), .002, q)
        P["cuero"].caja(d + q @ _v(-a / 2, 0, 0) + EZ * (z + g / 2 + .005), (.007, b, g + .01), .002, q)
        z += g + .0105
    return []


def monedas(P, rnd, n):
    for i in range(n):
        d, a = abs(rnd.gauss(0, .07)), rnd.uniform(0, TAU)
        p = _v(d * math.cos(a), d * math.sin(a), .004 + max(0, .05 - d * .6) * rnd.random())
        e = _v(rnd.uniform(-.18, .18), rnd.uniform(-.18, .18), 1).normalized()
        P["laton"].cil(p - e * .0022, p + e * .0022, .021, n=20)
    return []


def cuenco(P, rnd, n):
    la = P["laton"]
    la.cil(_v(0, 0, 0), _v(0, 0, .022), .065, .045, 32)
    perfil = [(.04, .02), (.10, .05), (.145, .10), (.155, .14), (.145, .14), (.13, .10), (.09, .06), (.004, .035)]
    filas = [[la.bm.verts.new(_v(r * math.cos(TAU * j / 40), r * math.sin(TAU * j / 40), z)) for j in range(40)] for r, z in perfil]
    for A, B in zip(filas, filas[1:]):
        for j in range(40):
            la.bm.faces.new((A[j], A[(j + 1) % 40], B[(j + 1) % 40], B[j]))
    la.toro(_v(0, 0, .14), EZ, .15, .010, 40, 8)
    return []


def ladrillos(P, rnd, n):
    t = P["ladrillo"]
    for _ in range(n):
        corto = rnd.random() < .45
        d = (.24 * (rnd.uniform(.35, .7) if corto else 1), .115, .07)
        a, l = rnd.uniform(0, TAU), rnd.uniform(0, .10 * math.sqrt(n))
        q = Quaternion(EZ, rnd.uniform(0, TAU)) @ Quaternion((1, 0, 0), rnd.uniform(-.12, .12))
        antes = set(t.bm.verts)
        t.caja(_v(l * math.cos(a), l * math.sin(a), .042), d, .009, q)
        for v in set(t.bm.verts) - antes:
            v.co += Vector([mn.noise(v.co * 19 + Vector((k * 7, 0, 0))) for k in range(3)]) * .010
    return []


def losa(P, rnd, n):
    bm = P["losa"].bm
    x, y, pts = rnd.uniform(.35, .48), rnd.uniform(.45, .65), []
    for (ax, ay), (bx, by) in zip(((-x, -y), (x, -y), (x, y), (-x, y)), ((x, -y), (x, y), (-x, y), (-x, -y))):
        l = math.hypot(bx - ax, by - ay)
        k0, k1, m = rnd.uniform(.02, .12), rnd.uniform(.02, .12), max(4, int(l / .15))
        for j in range(m):
            t = (k0 + (l - k0 - k1) * j / (m - 1)) / l
            q = rnd.uniform(0, .014) if 0 < j < m - 1 else 0
            pts.append((ax + (bx - ax) * t - (by - ay) / l * q, ay + (by - ay) * t + (bx - ax) / l * q))
    f = bm.faces.new([bm.verts.new((a, b, 0)) for a, b in pts])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = {g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)}
    for v in nv:
        v.co.z += .12
    bmesh.ops.bevel(bm, geom=[e for e in {e for v in nv for e in v.link_edges} if all(v in nv for v in e.verts)],
                    offset=.018, segments=2, profile=.6, affect="EDGES")
    return []


def roca(P, rnd, n):
    bm = P["roca"].bm
    planos = [(_v(rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)).normalized(), rnd.uniform(.66, 1.)) for _ in range(30)]
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1)
    sd = rnd.uniform(0, 99)
    for v in bm.verts:
        p = v.co.normalized()
        r = min([1.4] + [d / p.dot(q) for q, d in planos if p.dot(q) > 1e-3])
        v.co = p * r * (1 + .08 * mn.fractal(p * 3.2 + Vector((sd, 0, 0)), .8, 2.1, 5)) * .25
    z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= z * .85
    return []


def hierba(P, rnd, n):
    vs, fs = [], []
    for _ in range(n):
        a, h, inc = rnd.uniform(0, TAU), rnd.uniform(.08, .24), rnd.uniform(.1, .6)
        d, o = _v(math.cos(a), math.sin(a), 0), _v(rnd.gauss(0, .025), rnd.gauss(0, .025), 0)
        s, b = _v(-d.y, d.x, 0), len(vs)
        for j in range(5):
            t = j / 4
            p, w = o + d * h * inc * t * t + EZ * h * t, .0045 * (1 - t) + .0004
            vs += [p - s * w, p + s * w]
        fs += [(b + 2 * j, b + 2 * j + 1, b + 2 * j + 3, b + 2 * j + 2) for j in range(4)]
    P["hierba"].cara_malla(vs, fs)
    return []


def petalo(P, rnd, n):
    vs, fs, c = [], [], rnd.uniform(.6, 1.6)
    for j in range(9):
        t = j / 8
        w = .031 * math.sin(math.pi * min(1, t * .70 + .06)) ** .75
        for k in range(-2, 3):
            m = .011 * (1 - abs(k) / 2) * max(0, (t - .7) / .3)
            vs.append(_v(.078 * t - .039 - m, w * k / 2, c * (.013 * (k / 2) ** 2 + .035 * (t - .5) ** 2) + .001))
    for j in range(8):
        for k in range(4):
            q = j * 5 + k
            fs.append((q, q + 1, q + 6, q + 5))
    P["flor"].cara_malla(vs, fs)
    return []


# clave: (nombre, funcion, grupo, icono, cuantas por defecto o 0 si no tiene ese ajuste, maximo)
PIEZAS = {
    "FAROL_PARED": ("Farol de pared", farol_pared, "Lámparas", "OUTLINER_OB_LIGHT", 0, 0),
    "FAROL_COLGANTE": ("Farol colgante", farol_colgante, "Lámparas", "OUTLINER_OB_LIGHT", 0, 0),
    "FAROLA": ("Farola de pie", farola, "Lámparas", "OUTLINER_OB_LIGHT", 0, 0),
    "JAULA": ("Lámpara de jaula", lampara_jaula, "Lámparas", "OUTLINER_OB_LIGHT", 0, 0),
    "FAROL_MANO": ("Farol de mano", farol_mano, "Lámparas", "OUTLINER_OB_LIGHT", 0, 0),
    "VELA": ("Vela", vela, "Velas", "LIGHT_POINT", 0, 0),
    "GRUPO": ("Grupo de velas", grupo_velas, "Velas", "LIGHT_POINT", 5, 12),
    "CANDELABRO": ("Candelabro", candelabro, "Velas", "LIGHT_POINT", 0, 0),
    "LIBROS": ("Libros", libros, "Detalles", "ASSET_MANAGER", 3, 8),
    "MONEDAS": ("Monedas", monedas, "Detalles", "MESH_CIRCLE", 25, 80),
    "CUENCO": ("Cuenco", cuenco, "Detalles", "MESH_UVSPHERE", 0, 0),
    "LADRILLOS": ("Ladrillos rotos", ladrillos, "Detalles", "MESH_CUBE", 4, 15),
    "LOSA": ("Losa suelta", losa, "Naturaleza y suelo", "MESH_PLANE", 0, 0),
    "ROCA": ("Roca", roca, "Naturaleza y suelo", "MESH_ICOSPHERE", 0, 0),
    "HIERBA": ("Mata de hierba", hierba, "Naturaleza y suelo", "OUTLINER_OB_CURVES", 18, 60),
    "PETALO": ("Pétalo", petalo, "Naturaleza y suelo", "OUTLINER_OB_POINTCLOUD", 0, 0),
}
GRUPOS = ("Lámparas", "Velas", "Detalles", "Naturaleza y suelo")
SIN_FORMA = {"FAROL_PARED", "FAROL_COLGANTE", "FAROLA", "JAULA", "FAROL_MANO", "CUENCO"}   # siempre son iguales
