"""Herramientas de modelado y materiales del kit."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector, noise as mn

EX, EZ = Vector((-1, 0, 0)), Vector((0, 0, 1))


def coleccion(nombre, oculta=False):
    c = bpy.data.collections.get(nombre)
    if c is None:
        c = bpy.data.collections.new(nombre)
        c.hide_render = c.hide_viewport = oculta
    if c.name not in {x.name for x in bpy.context.scene.collection.children_recursive}:
        bpy.context.scene.collection.children.link(c)
    return c


def mover_a(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def suave(P, k=8):
    """Curva suave que pasa por todos los puntos."""
    P = [Vector(p) for p in P]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for j in range(k):
            t = j / k
            out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(P[-2])
    return out


class Trozo:
    """Una malla en construccion que usa un solo material."""

    def __init__(s):
        s.bm = bmesh.new()
        s.uv = s.bm.loops.layers.uv.new("UVMap")

    def _M(s, p, eje):
        return Matrix.Translation(Vector(p)) @ Vector(eje).to_track_quat("Z", "Y").to_matrix().to_4x4()

    def cil(s, a, b, r, r2=None, n=24):
        a, b = Vector(a), Vector(b)
        bmesh.ops.create_cone(s.bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2,
                              depth=(b - a).length, matrix=s._M((a + b) / 2, b - a))

    def bola(s, p, r, n=12, e=(1, 1, 1)):
        bmesh.ops.create_uvsphere(s.bm, u_segments=n, v_segments=max(6, n // 2), radius=r,
                                  matrix=Matrix.LocRotScale(Vector(p), None, Vector(e)))

    def caja(s, p, d, b=.012, rot=None):
        r = bmesh.ops.create_cube(s.bm, size=1, matrix=Matrix.LocRotScale(Vector(p), rot, Vector(d)))
        b = min(b, min(d) * .3)
        if b > 1e-5:
            ar = list({e for v in r["verts"] for e in v.link_edges})
            bmesh.ops.bevel(s.bm, geom=ar, offset=b, segments=2, profile=.5, affect="EDGES")

    def toro(s, p, eje, R, r, n=48, k=12):
        M = s._M(p, eje)
        V = [[s.bm.verts.new(M @ Vector(((R + r * math.cos(math.tau * j / k)) * math.cos(math.tau * i / n),
                                         (R + r * math.cos(math.tau * j / k)) * math.sin(math.tau * i / n),
                                         r * math.sin(math.tau * j / k)))) for j in range(k)] for i in range(n)]
        for i in range(n):
            for j in range(k):
                s.bm.faces.new((V[i][j], V[(i + 1) % n][j], V[(i + 1) % n][(j + 1) % k], V[i][(j + 1) % k]))

    def perno(s, p, eje, r=.026):
        e, p = Vector(eje).normalized(), Vector(p)
        s.cil(p, p + e * r * .35, r * 1.5, n=16)
        s.cil(p + e * r * .3, p + e * r * 1.15, r, n=6)

    def pernos(s, p, eje, R, n, r=.022):
        M = s._M(p, eje)
        for i in range(n):
            a = math.tau * (i + .5) / n
            s.perno(M @ Vector((R * math.cos(a), R * math.sin(a), 0)), eje, r)

    def brida(s, p, eje, r, n=8):
        e, p = Vector(eje).normalized(), Vector(p)
        g = r * .32
        s.cil(p - e * g, p + e * g, r * 1.75, n=32)
        s.pernos(p + e * g, e, r * 1.4, n, r * .17)
        s.pernos(p - e * g, -e, r * 1.4, n, r * .17)

    def barrido(s, P, radio, n=14, estria=0., rnd=random, tapas=True):
        """Tubo a lo largo de P. radio(t) da el grosor. V crece desde el principio (lo usan las venas)."""
        k, sd = len(P), rnd.uniform(0, 99)
        t0 = (P[1] - P[0]).normalized()
        u = t0.orthogonal().normalized()
        largo, filas, uvs = 0., [], []
        for i, p in enumerate(P):
            tn = (P[min(i + 1, k - 1)] - P[max(i - 1, 0)]).normalized()
            u = (u - tn * u.dot(tn)).normalized()
            w = tn.cross(u)
            if i:
                largo += (p - P[i - 1]).length
            r, fila, fuv = max(radio(i / (k - 1)), 1e-4), [], []
            for j in range(n + 1):
                a = math.tau * j / n
                e = 1.
                if estria:
                    e += estria * (2 * mn.noise((math.cos(a) * 2.4 + sd, math.sin(a) * 2.4, largo * .55))
                                   + .6 * mn.noise((math.cos(a) * 6 + sd, math.sin(a) * 6, largo * 1.3)))
                fila.append(s.bm.verts.new(p + (u * math.cos(a) + w * math.sin(a)) * r * e))
                fuv.append((j / n * max(1, round(r * 14)), largo * .6))
            filas.append(fila)
            uvs.append(fuv)
        for i in range(k - 1):
            for j in range(n):
                f = s.bm.faces.new((filas[i][j], filas[i][j + 1], filas[i + 1][j + 1], filas[i + 1][j]))
                for l, q in zip(f.loops, (uvs[i][j], uvs[i][j + 1], uvs[i + 1][j + 1], uvs[i + 1][j])):
                    l[s.uv].uv = q
        if tapas:
            s.bm.faces.new(filas[0][:n][::-1])
            s.bm.faces.new(filas[-1][:n])

    def tubo(s, P, r, codo=.16, bridas=True, n=18, cada=0.):
        """Tuberia con codos redondeados y bridas."""
        P = [Vector(p) for p in P]
        Q = [P[0]]
        for a, b, c in zip(P, P[1:], P[2:]):
            u, w = (a - b).normalized(), (c - b).normalized()
            k = min(codo, (a - b).length * .45, (c - b).length * .45)
            p0, p2 = b + u * k, b + w * k
            for j in range(9):
                t = j / 8
                Q.append(p0 * (1 - t) ** 2 + b * 2 * t * (1 - t) + p2 * t * t)
            if bridas and u.angle(-w, 0) > .25:
                s.brida(p0 + u * .03, u, r)
                s.brida(p2 + w * .03, w, r)
        Q.append(P[-1])
        s.barrido(Q, lambda t: r, n)
        if bridas:
            s.brida(P[0], P[1] - P[0], r)
            s.brida(P[-1], P[-2] - P[-1], r)
            if cada > 0:
                for a, b in zip(P, P[1:]):
                    m = int((b - a).length / cada)
                    for i in range(1, m):
                        s.brida(a.lerp(b, i / m), b - a, r)

    def cara_malla(s, vs, fs, uv=None):
        V = [s.bm.verts.new(v) for v in vs]
        for f in fs:
            c = s.bm.faces.new([V[i] for i in f])
            if uv:
                for l, i in zip(c.loops, f):
                    l[s.uv].uv = uv[i]


class Pieza:
    """Varios trozos, uno por material: P['laton'].cil(...)"""

    def __init__(s):
        s.t = {}

    def __getitem__(s, mat):
        return s.t.setdefault(mat, Trozo())

    def a_malla(s, me, angulo=35, normales=True):
        total = bmesh.new()
        me.materials.clear()
        for i, (nombre, t) in enumerate(s.t.items()):
            if normales:
                bmesh.ops.recalc_face_normals(t.bm, faces=t.bm.faces)
            for f in t.bm.faces:
                f.material_index = i
                f.smooth = True
            tmp = bpy.data.meshes.new("tmp")
            t.bm.to_mesh(tmp)
            t.bm.free()
            total.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
            me.materials.append(material(nombre))
        total.to_mesh(me)
        total.free()
        me.set_sharp_from_angle(angle=math.radians(angulo))
        me.update()


# ---------------------------------------------------------------- materiales

def nodo(nt, tipo, **k):
    n = nt.nodes.new(tipo)
    for a, v in k.items():
        if a in n.inputs:
            n.inputs[a].default_value = v
        else:
            setattr(n, a, v)
    return n


def rampa(nt, ent, *ps):
    r = nt.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    while len(e) < len(ps):
        e.new(.5)
    for q, (p, c) in zip(e, ps):
        q.position, q.color = p, (*c, 1)
    nt.links.new(ent, r.inputs[0])
    return r.outputs[0]


def _relieve(nt, b, h, f, d):
    n = nodo(nt, "ShaderNodeBump", Strength=f, Distance=d)
    nt.links.new(h, n.inputs["Height"])
    nt.links.new(n.outputs[0], b.inputs["Normal"])


def _base(nombre, col=(.5, .5, .5), rough=.5, metal=0., emi=None, fuerza=0.):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emi:
        b.inputs["Emission Color"].default_value = (*emi, 1)
        b.inputs["Emission Strength"].default_value = fuerza
    m.diffuse_color = (*[min(1, c * 2 + .05) for c in (emi or col)], 1)
    return m, m.node_tree, b


def _ruido(nt, coord, escala, det=8., ru=.6, **k):
    tc = nodo(nt, "ShaderNodeTexCoord")
    n = nodo(nt, "ShaderNodeTexNoise", Scale=escala, Detail=det, Roughness=ru)
    for a, v in k.items():
        if a in n.inputs:
            n.inputs[a].default_value = v
        else:
            setattr(n, a, v)
    nt.links.new(tc.outputs[coord], n.inputs["Vector"])
    return n


def _m_con_ruido(nombre, escala, colores, rough, metal=0., bump=(0, 0), esc_bump=22.):
    m, nt, b = _base(nombre, colores[1][1], rough, metal)
    nt.links.new(rampa(nt, _ruido(nt, "Object", escala, 10., .65).outputs[0], *colores), b.inputs["Base Color"])
    if bump[0]:
        _relieve(nt, b, _ruido(nt, "Object", esc_bump).outputs[0], *bump)
    return m


def _m_cera(nombre):
    m, nt, b = _base(nombre, (.78, .66, .47), .42, emi=(1, .36, .085), fuerza=.4)
    b.inputs["Subsurface Weight"].default_value = .35
    b.inputs["Subsurface Radius"].default_value = (.06, .025, .01)
    m.diffuse_color = (.9, .8, .6, 1)
    return m


def _m_flor(nombre):
    m, nt, b = _base(nombre, (.90, .54, .64), .55)
    oi = nodo(nt, "ShaderNodeObjectInfo")
    nt.links.new(rampa(nt, oi.outputs["Random"], (0, (.72, .27, .40)), (.45, (.90, .54, .64)), (1, (.97, .83, .86))),
                 b.inputs["Base Color"])
    return m


def _m_brillo(nombre, fuerza):
    """El brillo toma el color del objeto, para que coincida con su luz."""
    m, nt, b = _base(nombre, (1, .5, .14), .5, emi=(1, .5, .14), fuerza=fuerza)
    oi = nodo(nt, "ShaderNodeObjectInfo")
    nt.links.new(oi.outputs["Color"], b.inputs["Emission Color"])
    return m


RECETAS = {
    "cera": ("KA Cera", _m_cera), "flor": ("KA Petalo", _m_flor),
    "hierro": ("KA Hierro", lambda n: _m_con_ruido(n, 6., ((.45, (.03, .028, .027)), (.7, (.15, .055, .022))), .5, .85)),
    "roca": ("KA Roca", lambda n: _m_con_ruido(n, 1.3, ((.3, (.05, .042, .038)), (.7, (.20, .165, .14))), .92, 0., (.55, .08), 4.)),
    "losa": ("KA Losa", lambda n: _m_con_ruido(n, 1.4, ((.3, (.03, .033, .038)), (.7, (.11, .105, .10))), .45, 0., (.25, .03), 9.)),
    "ladrillo": ("KA Ladrillo", lambda n: _m_con_ruido(n, 5., ((.3, (.10, .045, .03)), (.7, (.22, .11, .08))), .9)),
    "cuero": ("KA Cuero", lambda n: _m_con_ruido(n, 12., ((.3, (.06, .018, .012)), (.7, (.14, .045, .028))), .7)),
    "papel": ("KA Papel", lambda n: _base(n, (.50, .42, .29), .9)[0]),
    "hierba": ("KA Hierba", lambda n: _base(n, (.085, .16, .035), .6)[0]),
    "mecha": ("KA Mecha", lambda n: _base(n, (.012, .008, .006), .95)[0]),
    "llama": ("KA Llama", lambda n: _m_brillo(n, 30)),
    "bombilla": ("KA Bombilla", lambda n: _m_brillo(n, 11)),
    "laton": ("TS Latón con verdín", lambda n: _m_con_ruido(n, 8., ((.4, (.62, .42, .16)), (.75, (.2, .4, .3))), .35, 1.)),
}


def material(clave):
    nombre, crear = RECETAS[clave]
    return bpy.data.materials.get(nombre) or crear(nombre)
