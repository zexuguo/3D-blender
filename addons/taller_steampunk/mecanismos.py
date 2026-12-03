"""Mecanismos: cosas que se mueven gracias a otras.

  - Mismo eje: una polea o un engranaje encima de otro, en su eje. Giran juntos.
  - Correa: une dos poleas. La correa se dibuja sola, tangente a las dos, y se
    rehace cuando mueves una polea con G. La segunda gira según los radios:
        radio_a * giro_a = radio_b * giro_b     (y en el MISMO sentido)
    porque la correa avanza igual de rápido en las dos.
  - Pistones: cualquier objeto sube y baja con el giro de una rueda:
        posición = base + dirección * carrera/2 * sin(giro + desfase)
    Con varios pistones, los desfases se reparten (2 pistones: 0° y 180°),
    como en una máquina de vapor de verdad.

Todo el movimiento son drivers con 'simple expressions': se anima y se
renderiza aunque el .blend se abra en un Blender sin este addon. Lo único que
necesita el addon es REDIBUJAR la correa cuando mueves una polea.
"""
import math

import bmesh
import bpy
from bpy.app.handlers import persistent
from mathutils import Matrix, Vector

from . import engranajes as E
from . import materiales, tuberias

TAU = math.tau


# ----------------------------------------------------------- mismo eje ----
class TS_OT_mismo_eje(bpy.types.Operator):
    """Pone otra pieza en el mismo eje que la seleccionada, encima. Giran juntas,
    como un piñón y una polea montados en el mismo árbol"""
    bl_idname = "taller.mismo_eje"
    bl_label = "Otro en el mismo eje"
    bl_options = {"REGISTER", "UNDO"}

    tipo: bpy.props.EnumProperty(name="Qué pongo", default="POLEA",
                                 items=[("POLEA", "Polea", "Para una correa"),
                                        ("EXTERIOR", "Engranaje", "Para engranar con otro")])
    radio: bpy.props.FloatProperty(name="Radio", default=0.3, min=0.01, unit="LENGTH")
    lado: bpy.props.EnumProperty(name="Lado", default="ARRIBA",
                                 items=[("ARRIBA", "Encima", ""), ("ABAJO", "Debajo", "")])

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.ts_engranaje.es_engranaje

    def invoke(self, context, event):
        pa = context.active_object.ts_engranaje
        self.radio = round(E.radio_exterior(pa) * 0.7, 3)
        return self.execute(context)

    def execute(self, context):
        a = context.active_object
        E.hornear_escala(a)
        pa = a.ts_engranaje
        R = self.radio
        if self.tipo == "POLEA":
            b = E.nuevo_engranaje(
                context, nombre="Polea", tipo="POLEA", radio_polea=R, grosor=R * 0.35,
                ancho_aro=R * 0.08, radio_buje=R * 0.2, agujero=R * 0.07, ancho_radio=R * 0.1,
                radios=5, modulo=R * 0.05)
        else:
            m = 2 * R / 26
            b = E.nuevo_engranaje(
                context, dientes=24, modulo=m, grosor=max(m * 2.4, 0.01), ancho_aro=m * 1.6,
                radio_buje=R * 0.2, agujero=R * 0.07, ancho_radio=R * 0.1, radios=6)
        if a.material_slots and a.material_slots[0].material and self.tipo != "POLEA":
            b.material_slots[0].material = a.material_slots[0].material
        pb = b.ts_engranaje
        # separación: la mitad del buje de cada uno, y un poco de aire
        h = (pa.grosor * max(pa.grosor_buje, 1) + pb.grosor * max(pb.grosor_buje, 1)) / 2 * 1.1
        pb.pareja = a
        pb.relacion = "EJE"
        pb.altura = h if self.lado == "ARRIBA" else -h
        E.enganchar(b, a)
        E.bloquear(b, True)
        _seleccionar(context, b)
        self.report({"INFO"}, f"«{b.name}» va en el eje de «{a.name}» y gira con él")
        return {"FINISHED"}


def _seleccionar(context, obj):
    for o in context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj


# -------------------------------------------------------------- correa ----
def _sin_giro(obj):
    """Centro y eje de una pieza en el mundo (lo que no cambia al girar)."""
    mw = obj.matrix_world
    return mw.translation.copy(), (mw.to_3x3() @ Vector((0, 0, 1))).normalized()


def _clave(c):
    pa, pb = c.a.ts_engranaje, c.b.ts_engranaje
    ca, za = _sin_giro(c.a)
    cb, _ = _sin_giro(c.b)
    return tuple(round(v, 5) for v in (*ca, *za, *cb, E.radio_correa(pa), E.radio_correa(pb),
                                       c.ancho, c.grosor))


def construir_correa(obj):
    """Dibuja la correa: un arco abrazando cada polea por su lado de fuera y
    dos tramos rectos tangentes a las dos (las 'tangentes exteriores')."""
    c = obj.ts_correa
    if not (c.a and c.b):
        return False
    ca, z = _sin_giro(c.a)
    cb, _ = _sin_giro(c.b)
    rel = cb - ca
    hz = rel.dot(z)                         # cuánto está B más arriba, por el eje
    plano = rel - z * hz
    d = plano.length
    ra = E.radio_correa(c.a.ts_engranaje) + c.grosor / 2
    rb = E.radio_correa(c.b.ts_engranaje) + c.grosor / 2
    if d <= abs(ra - rb) + 1e-4:
        return False                        # una polea dentro de la otra: no hay correa posible
    x = plano / d
    y = z.cross(x)
    # ángulo de los puntos donde la correa deja de tocar la polea
    al = math.acos(max(-1.0, min(1.0, (ra - rb) / d)))
    n = 96
    tramo = []                              # (centro, radio, ángulo) de cada punto
    a0, a1 = al, TAU - al                   # en A, por el lado de fuera (lejos de B)
    na = max(8, int(n * (a1 - a0) / TAU))
    tramo += [(Vector((0, 0, 0)), ra, a0 + (a1 - a0) * i / na) for i in range(na + 1)]
    b0, b1 = -al, al                        # en B, por su lado de fuera (lejos de A)
    nb = max(8, int(n * (b1 - b0) / TAU))
    tramo += [(Vector((d, 0, hz)), rb, b0 + (b1 - b0) * i / nb) for i in range(nb + 1)]

    bm = bmesh.new()
    anillos = []
    for centro, r, ang in tramo:
        u = Vector((math.cos(ang), math.sin(ang), 0))
        p = centro + u * r
        anillo = []
        for su, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            q = p + u * (su * c.grosor / 2) + Vector((0, 0, sz * c.ancho / 2))
            anillo.append(bm.verts.new(ca + x * q.x + y * q.y + z * q.z))
        anillos.append(anillo)
    for i in range(len(anillos)):
        r0, r1 = anillos[i], anillos[(i + 1) % len(anillos)]
        for k in range(4):
            bm.faces.new((r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = obj.data
    me.clear_geometry()
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(50))
    except AttributeError:
        pass
    me.update()
    obj.matrix_world = Matrix.Identity(4)  # los puntos ya están en el mundo
    return True


_claves = {}


@persistent
def actualizar_correas(scene, depsgraph=None):
    """Tras cada cambio en la escena: si alguna polea se ha movido, rehace su correa
    (la clave no incluye el giro, así que con el Play no se rehace nada), y si una
    biela se ha estirado con S, actualiza su largo."""
    for o in scene.objects:
        if "ts_b_kdir" in o and o.ts_biela.rueda and o.type == "MESH" and o.mode == "OBJECT":
            # si se editó la malla (Tab) o se escaló (S): volver a medir dónde
            # engancha y el largo, y recolocar el pivote
            clave = (len(o.data.vertices), tuple(round(c, 5) for v in o.bound_box for c in v),
                     tuple(round(x, 5) for x in o.scale))
            if _claves.get("biela:" + o.name) != clave:
                lado = 1 if o["ts_b_h"] >= 0 else -1
                if _ajustar_varilla(o, lado, compensar=False):
                    o.update_tag()
                    m = bpy.data.objects.get(o.get("ts_b_pivote", ""))
                    if m:
                        _colocar_pivote(m, o, o.ts_biela.rueda)
                _claves["biela:" + o.name] = (len(o.data.vertices), tuple(round(c, 5) for v in o.bound_box for c in v),
                                              tuple(round(x, 5) for x in o.scale))
    for o in scene.objects:
        c = o.ts_correa
        if o.type != "MESH" or not (c.a and c.b):
            continue
        k = _clave(c)
        if _claves.get(o.name) != k:
            _claves[o.name] = k
            construir_correa(o)


def _al_cambiar_correa(self, context):
    construir_correa(self.id_data)


class TS_Correa(bpy.types.PropertyGroup):
    a: bpy.props.PointerProperty(name="Polea que mueve", type=bpy.types.Object)
    b: bpy.props.PointerProperty(name="Polea movida", type=bpy.types.Object)
    ancho: bpy.props.FloatProperty(name="Ancho", default=0.06, min=0.001, unit="LENGTH",
                                   update=_al_cambiar_correa)
    grosor: bpy.props.FloatProperty(name="Grosor", default=0.012, min=0.001, unit="LENGTH",
                                    update=_al_cambiar_correa)


def _cuero():
    return materiales.material_simple("TS Cuero", "#4A2A16", rugosidad=0.65)


def _polea_para_correa(o):
    return o.ts_engranaje.es_engranaje and o.ts_engranaje.tipo in ("POLEA", "INTERIOR")


class TS_OT_correa(bpy.types.Operator):
    """Une la polea (o el aro de una corona) seleccionada con otra por una correa.
    - Si también hay otra polea seleccionada, une esas dos.
    - Si hay seleccionado un objeto hecho a mano (un disco), pone una polea en su
      sitio, de su tamaño, y lo oculta.
    - Si no, crea la segunda polea al lado.
    Después mueve cualquiera de las dos con G: la correa las sigue"""
    bl_idname = "taller.correa"
    bl_label = "Correa a otra polea"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        if not (o and _polea_para_correa(o)):
            cls.poll_message_set("Selecciona una polea o una corona (la última, la activa)")
            return False
        return True

    def execute(self, context):
        a = context.active_object
        E.hornear_escala(a)
        pa = a.ts_engranaje
        ra = E.radio_correa(pa)
        otras = [o for o in context.selected_objects if o != a]
        poleas = [o for o in otras if o.ts_engranaje.es_engranaje and o.ts_engranaje.tipo == "POLEA"]
        a_mano = [o for o in otras if o.type == "MESH" and not o.ts_engranaje.es_engranaje]
        if poleas:
            b = poleas[0]
            E.hornear_escala(b)
            if b.ts_engranaje.pareja and b.ts_engranaje.relacion != "CORREA":
                self.report({"ERROR"}, f"«{b.name}» ya va unida a «{b.ts_engranaje.pareja.name}»")
                return {"CANCELLED"}
        else:
            if a_mano:
                # una polea de verdad donde estaba el disco hecho a mano
                viejo = a_mano[0]
                caja = [viejo.matrix_world @ Vector(v) for v in viejo.bound_box]
                sitio = sum(caja, Vector()) / 8
                dx, dy, dz = sorted(viejo.dimensions, reverse=True)
                R = max(dx, dy) / 2
                grosor = max(dz, R * 0.1)
            else:
                R = pa.radio_polea if pa.tipo == "POLEA" else ra * 0.5
                grosor = R * 0.35
                ca, _ = _sin_giro(a)
                lado = a.matrix_world.to_3x3() @ Vector((1, 0, 0))
                sitio = ca + lado.normalized() * (ra + R) * 1.6
            b = E.nuevo_engranaje(
                context, nombre="Polea", tipo="POLEA", radio_polea=R, grosor=grosor,
                ancho_aro=R * 0.08, radio_buje=R * 0.2, agujero=R * 0.07, ancho_radio=R * 0.1,
                radios=5, modulo=R * 0.05)
            b.location = sitio
            if a_mano:
                viejo.hide_set(True)
                viejo.hide_render = True
                self.report({"INFO"}, f"«{viejo.name}» oculto (no borrado): la polea va en su sitio")
        pb = b.ts_engranaje
        pb.pareja = a
        pb.relacion = "CORREA"
        E.enganchar(b, a)
        E.bloquear(b, True)

        me = bpy.data.meshes.new("Correa")
        cor = bpy.data.objects.new("Correa", me)
        tuberias.coleccion_destino(context).objects.link(cor)
        c = cor.ts_correa
        c.a, c.b = a, b
        c.ancho = min(pa.grosor, pb.grosor) * 0.6
        c.grosor = max(min(ra, E.radio_correa(pb)) * 0.07, 0.006)
        materiales.asignar(cor, _cuero())
        context.view_layer.update()
        if not construir_correa(cor):
            self.report({"WARNING"}, "Las poleas se solapan: sepáralas con G y la correa aparecerá")
        _seleccionar(context, b)
        self.report({"INFO"}, f"Correa puesta. Mueve «{b.name}» con G y la correa la sigue")
        return {"FINISHED"}


# ------------------------------------------------------------- pistones ----
def espejo_piston(obj):
    p = obj.ts_piston
    obj["ts_p_carrera"] = p.carrera
    obj["ts_p_fase"] = p.fase


def _al_cambiar_piston(self, context):
    espejo_piston(self.id_data)
    self.id_data.update_tag()


class TS_Piston(bpy.types.PropertyGroup):
    rueda: bpy.props.PointerProperty(name="Lo mueve", type=bpy.types.Object)
    carrera: bpy.props.FloatProperty(name="Recorrido", default=0.3, min=0.0, unit="LENGTH",
                                     update=_al_cambiar_piston,
                                     description="Cuánto sube y baja, de punta a punta")
    fase: bpy.props.FloatProperty(name="Desfase", default=0.0, subtype="ANGLE",
                                  update=_al_cambiar_piston,
                                  description="En qué momento de la vuelta está arriba del todo")


def _quitar_drivers_loc(obj):
    for i in range(3):
        try:
            obj.driver_remove("location", i)
        except TypeError:
            pass


class TS_OT_piston(bpy.types.Operator):
    """Hace que los objetos seleccionados suban y bajen con el giro de la rueda
    ACTIVA (la última que seleccionaste). Si hay varios, se turnan"""
    bl_idname = "taller.piston"
    bl_label = "Mover pistones con esta rueda"
    bl_options = {"REGISTER", "UNDO"}

    direccion: bpy.props.EnumProperty(
        name="Dirección", default="AUTO",
        items=[("AUTO", "Como la varilla", "En la dirección de la pieza más alargada que hayas seleccionado "
                "(la varilla); si no hay ninguna, arriba y abajo"),
               ("Z", "Arriba y abajo", "Por el eje Z del mundo")])
    juntar: bpy.props.BoolProperty(
        name="Juntar las piezas en línea", default=True,
        description="Las piezas en la misma línea (varilla, bola de la punta...) se mueven a la vez; "
                    "cada línea es un pistón y los pistones se turnan")
    carrera: bpy.props.FloatProperty(name="Recorrido", default=0.3, min=0.0, unit="LENGTH")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        if not (o and o.ts_engranaje.es_engranaje):
            cls.poll_message_set("Selecciona los pistones y, por último, la rueda que los mueve")
            return False
        if len(context.selected_objects) < 2:
            cls.poll_message_set("Selecciona también los pistones (Shift+clic), la rueda la última")
            return False
        return True

    def invoke(self, context, event):
        self.carrera = round(E.radio_exterior(context.active_object.ts_engranaje) * 0.5, 3)
        return self.execute(context)

    def execute(self, context):
        rueda = context.active_object
        # los hijos (Ctrl+P) ya se mueven con su padre: no hace falta moverlos
        sel = [o for o in context.selected_objects if o != rueda]
        pistones = [o for o in sel if o.parent not in sel]
        d = _direccion(pistones) if self.direccion == "AUTO" else Vector((0, 0, 1))
        grupos = _en_linea(pistones, d) if self.juntar else [[o] for o in pistones]
        for g, grupo in enumerate(grupos):
            for o in grupo:
                self._unir(o, rueda, d, TAU * g / len(grupos))
        self.report({"INFO"}, f"{len(grupos)} pistón(es) ({len(pistones)} piezas) unidos a «{rueda.name}». "
                    "Dale al Play")
        return {"FINISHED"}

    def _unir(self, o, rueda, d, fase):
        if True:
            _quitar_drivers_loc(o)
            p = o.ts_piston
            p.rueda = rueda
            p.carrera = self.carrera
            p.fase = fase
            espejo_piston(o)
            o["ts_p_base"] = list(o.location)
            o["ts_p_dir"] = list(d)
            for k in range(3):
                drv = o.driver_add("location", k).driver
                drv.type = "SCRIPTED"
                for nombre, id_, ruta in (("b", o, f'["ts_p_base"][{k}]'), ("d", o, f'["ts_p_dir"][{k}]'),
                                          ("c", o, '["ts_p_carrera"]'), ("f", o, '["ts_p_fase"]'),
                                          ("phi", rueda, "rotation_euler[2]")):
                    E._var(drv, nombre, id_, ruta)
                # se queda donde lo pusiste y oscila arriba y abajo alrededor de ese punto
                drv.expression = "b + d*c/2*sin(phi + f)"
            o.lock_location = (True, True, True)


def _direccion(objs):
    """El eje largo de la pieza más alargada (la varilla), en el mundo."""
    mejor, largo = None, 1.5
    for o in objs:
        dims = list(o.dimensions)
        k = max(range(3), key=lambda i: dims[i])
        otros = sorted(dims[i] for i in range(3) if i != k)[-1]
        if otros > 0 and dims[k] / otros > largo:
            mejor, largo = o, dims[k] / otros
            eje = Vector([1 if i == k else 0 for i in range(3)])
    if mejor is None:
        return Vector((0, 0, 1))
    return (mejor.matrix_world.to_3x3() @ eje).normalized()


def _alargado(o):
    d = sorted(o.dimensions)
    return d[1] > 0 and d[2] / d[1] > 2.0


def _centro(o):
    caja = [o.matrix_world @ Vector(v) for v in o.bound_box]
    return sum(caja, Vector()) / 8


def _en_linea(objs, d):
    """Agrupa las piezas que están en la misma línea (en la dirección d):
    la varilla, su bola, su manguito... Cada grupo es un pistón."""
    grupos = []
    for o in objs:
        c = _centro(o)
        lat = c - d * c.dot(d)
        for g in grupos:
            if (g[0] - lat).length < g[2]:
                g[1].append(o)
                break
        else:
            tol = max(max(o.dimensions) * 0.15, 0.05)
            grupos.append([lat, [o], tol])
    return [g[1] for g in grupos]


class TS_OT_soltar_piston(bpy.types.Operator):
    """Deja el pistón quieto donde lo pusiste, sin moverse con la rueda"""
    bl_idname = "taller.soltar_piston"
    bl_label = "Soltar pistón"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.ts_piston.rueda is not None

    def execute(self, context):
        o = context.active_object
        _quitar_drivers_loc(o)
        if "ts_p_base" in o:
            o.location = Vector(o["ts_p_base"])
        o.ts_piston.rueda = None
        o.lock_location = (False, False, False)
        return {"FINISHED"}


# --------------------------------------------------------------- bielas ----
# Biela y manivela, como en una máquina de vapor de verdad:
#   - En la rueda hay un PIVOTE (la "muñequilla") a una distancia r del centro.
#     Gira con la rueda, así que da vueltas en círculo.
#   - La BIELA (tu varilla, de largo L) tiene un extremo en ese pivote y el
#     otro metido en el cilindro, que solo puede ir adelante y atrás.
#   - Por eso la biela se DESPLAZA y además se INCLINA a cada momento.
# En el plano de la rueda, con u = hacia el cilindro y v = de lado:
#   pivote  = (r·cos θ, r·sin θ)
#   pistón  = (r·cos θ + √(L² − (r·sin θ − e)²),  e)      e = lo que el cilindro está de lado
#   biela   = a mitad de camino entre los dos, inclinada asin((e − r·sin θ)/L)
# θ = giro de la rueda + desfase. Todo son drivers sencillos: se anima sin el addon.

_MODO_EJE = {0: "ZYX", 1: "XZY", 2: "XYZ"}   # modo de rotación cuyo canal 'de fuera' es el eje X, Y o Z del mundo


def espejo_biela(obj):
    b = obj.ts_biela
    obj["ts_b_r"] = b.radio
    obj["ts_b_f"] = b.fase


def _al_cambiar_biela(self, context):
    obj = self.id_data
    espejo_biela(obj)
    # que los drivers se recalculen YA (si no, la varilla no se mueve hasta
    # cambiar de fotograma y se descuadra del pivote)
    obj.update_tag()
    m = bpy.data.objects.get(obj.get("ts_b_pivote", ""))
    if m and self.rueda:
        _colocar_pivote(m, obj, self.rueda)


def _puntos(o, lado):
    """Mide la varilla en sus coordenadas locales:
      A  = la punta que engancha en el pivote (en una tubería en L, la punta del
           codo que baja hacia la rueda; en una recta, un poco antes del extremo)
      eb = el extremo del lado del cilindro (a lo largo del eje largo k)
      Bc = el centro de la sección de ese extremo (por ahí pasa el eje del tubo)"""
    k, s = o["ts_b_k"], o["ts_b_kdir"]
    vs = [v.co.copy() for v in o.data.vertices]
    if len(vs) < 3:
        return None
    M = o.matrix_world.to_3x3()
    w = M.transposed() @ Vector(o["ts_b_n"])        # altura en el mundo = c·w
    ks = [c[k] for c in vs]
    rango = max(ks) - min(ks)
    ew = max(ks) if s > 0 else min(ks)                 # extremo de la rueda
    eb = min(ks) if s > 0 else max(ks)                 # extremo del cilindro
    tol = max(rango * 0.02, 1e-5)
    lejos = [c for c in vs if abs(c[k] - eb) <= tol]
    otros = [i for i in range(3) if i != k]
    gl = max(max(c[i] for c in lejos) - min(c[i] for c in lejos) for i in otros) or rango * 0.05
    Bc = sum(lejos, Vector()) / len(lejos)
    # medidas en el MUNDO (la varilla puede estar muy estirada con la escala)
    gw = gl * max(abs(o.scale[i]) for i in otros)      # grosor del tubo
    sk = abs(o.scale[k]) or 1.0
    cerca = [c for c in vs if abs(c[k] - ew) * sk < 2.5 * gw]
    alt = [c.dot(w) for c in cerca]
    extremo = min(alt) if lado >= 0 else max(alt)      # hacia la rueda
    punta = [c for c, a in zip(cerca, alt) if abs(a - extremo) < 0.15 * gw + 1e-6]
    A = sum(punta, Vector()) / len(punta)
    return A, eb, Bc, gl


def _ajustar_varilla(o, lado, compensar):
    """Pone el origen en mitad de camino entre la punta del pivote y el extremo del
    cilindro (sobre el eje del tubo) y guarda el largo de verdad entre esos dos
    puntos y cuánto baja la punta (para que el pivote llegue justo ahí)."""
    m = _puntos(o, lado)
    if not m:
        return None
    A, eb, Bc, gl = m
    k = o["ts_b_k"]
    T = Bc.copy()
    T[k] = (A[k] + eb) / 2
    M = o.matrix_world.to_3x3()
    if T.length > 1e-6 and o.data.users == 1:
        o.data.transform(Matrix.Translation(-T))
        o.data.update()
        if compensar:
            mw = o.matrix_world.copy()
            mw.translation += M @ T
            o.matrix_world = mw
        A = A - T
        eb -= T[k]
    L = abs(A[k] - eb) * abs(o.scale[k])
    o["ts_b_L"] = L
    o["ts_b_caida"] = (M @ A).dot(Vector(o["ts_b_n"]))
    o["ts_b_grueso"] = gl * max(abs(o.scale[i]) for i in range(3) if i != k)
    return L


class TS_Biela(bpy.types.PropertyGroup):
    rueda: bpy.props.PointerProperty(name="La mueve", type=bpy.types.Object)
    radio: bpy.props.FloatProperty(name="Radio de la manivela", default=0.3, min=0.001, unit="LENGTH",
                                   update=_al_cambiar_biela,
                                   description="A qué distancia del centro de la rueda está el pivote. "
                                               "El pistón recorre el doble")
    fase: bpy.props.FloatProperty(name="Desfase", default=0.0, subtype="ANGLE", update=_al_cambiar_biela)


def _marco(rueda):
    """Ejes de la rueda en el mundo, sin su giro: X0, Y0 y el eje n."""
    mw = rueda.matrix_world.to_3x3().normalized()
    giro = Matrix.Rotation(rueda.rotation_euler[2], 3, "Z")
    base = mw @ giro.inverted()                # quitar el giro propio (canal Z en modo ZYX)
    return base @ Vector((1, 0, 0)), base @ Vector((0, 1, 0)), base @ Vector((0, 0, 1))


def _colocar_pivote(m, biela, rueda):
    """El pivote es hijo de la rueda: así gira con ella sin drivers. Va de la cara
    de la rueda (la del lado de la varilla) hasta el canto de arriba de la varilla,
    en el sitio exacto donde está la punta."""
    alfa = biela["ts_b_f"] + biela["ts_b_gamma"]
    r = biela["ts_b_r"]
    h = biela["ts_b_h"]
    lado = 1 if h >= 0 else -1
    cara = lado * rueda.ts_engranaje.grosor / 2 * 0.8     # un poco metido en la rueda
    if "ts_b_caida" in biela:
        # hasta la punta de verdad (la del codo), metiéndose un poco en el tubo
        tope = h + biela["ts_b_caida"] + lado * biela.get("ts_b_grueso", 0.05) * 0.3
    else:
        tope = h + lado * biela.get("ts_b_grueso", 0.05) * 0.6
    m.location = (r * math.cos(alfa), r * math.sin(alfa), (cara + tope) / 2)
    m.rotation_euler = (0, 0, 0)
    m.scale = (1, 1, max(abs(tope - cara), 0.01) / 2)
    m.lock_location = m.lock_rotation = m.lock_scale = (True, True, True)
    m.update_tag()


class TS_OT_biela(bpy.types.Operator):
    """Convierte las varillas seleccionadas en bielas de la rueda ACTIVA (la
    última que seleccionas): un extremo da vueltas en el borde de la rueda y el
    otro entra y sale del cilindro, inclinándose como en una máquina de vapor"""
    bl_idname = "taller.biela"
    bl_label = "Biela (gira y empuja)"
    bl_options = {"REGISTER", "UNDO"}

    radio: bpy.props.FloatProperty(name="Radio de la manivela", default=0.3, min=0.001, unit="LENGTH")
    pivote: bpy.props.BoolProperty(name="Poner el pivote en la rueda", default=True)

    @classmethod
    def poll(cls, context):
        o = context.active_object
        if not (o and o.ts_engranaje.es_engranaje):
            cls.poll_message_set("Selecciona la varilla y, por último, la rueda que la mueve")
            return False
        if len(context.selected_objects) < 2:
            cls.poll_message_set("Selecciona también la varilla (Ctrl+clic en el Outliner), la rueda la última")
            return False
        return True

    def invoke(self, context, event):
        self.radio = round(E.radio_exterior(context.active_object.ts_engranaje) * 0.35, 3)
        return self.execute(context)

    def execute(self, context):
        rueda = context.active_object
        sel = [o for o in context.selected_objects if o != rueda and o.type == "MESH"]
        # varillas = lo alargado; lo demás (un bloque) es el cilindro donde entran
        varillas = [o for o in sel if _alargado(o)]
        cilindros = [o for o in sel if o not in varillas]
        if not varillas:
            self.report({"ERROR"}, "Ninguna pieza alargada seleccionada (la varilla)")
            return {"CANCELLED"}
        n_ok = 0
        for i, o in enumerate(varillas):
            cil = min(cilindros, key=lambda c: (_centro(c) - _centro(o)).length) if cilindros else None
            if self._unir(context, o, rueda, TAU * i / len(varillas), cil):
                n_ok += 1
        if n_ok:
            self.report({"INFO"}, f"{n_ok} biela(s) en «{rueda.name}». Dale al Play")
            return {"FINISHED"}
        return {"CANCELLED"}

    def _unir(self, context, o, rueda, fase, cilindro=None):
        # ¿ya era biela? Entonces se reutilizan sus medidas (si no, se mediría inclinada)
        previa = o.ts_biela.rueda == rueda and "ts_b_u" in o
        if o.ts_biela.rueda:
            for i in range(3):
                try:
                    o.driver_remove("rotation_euler", i)
                except TypeError:
                    pass
            if "ts_b_rot0" in o:
                ax0 = {"ZYX": 0, "XZY": 1}.get(o.rotation_mode, 2)
                o.rotation_euler[ax0] = o["ts_b_rot0"]
        # fuera lo de 'pistón' (solo deslizar) si lo tenía
        _quitar_drivers_loc(o)
        if o.ts_piston.rueda:
            if "ts_p_base" in o:
                o.location = Vector(o["ts_p_base"])
            o.ts_piston.rueda = None
        o.lock_location = (False, False, False)
        context.view_layer.update()

        # 1) su eje largo, en el mundo
        dims = list(o.dimensions)
        k = max(range(3), key=lambda i: dims[i])
        L = dims[k]
        eje = (o.matrix_world.to_3x3() @ Vector([1 if i == k else 0 for i in range(3)])).normalized()
        X0, Y0, n = _marco(rueda)
        C = rueda.matrix_world.translation
        rel = o.matrix_world.translation - C
        u = eje - n * eje.dot(n)
        if u.length < 1e-4:
            self.report({"ERROR"}, f"«{o.name}» está de pie respecto a la rueda: túmbala en su plano")
            return False
        u.normalize()
        if rel.dot(u) < 0:
            u = -u                               # u apunta de la rueda hacia el cilindro
        v = n.cross(u)
        e = rel.dot(v)                           # cuánto está de lado
        h = rel.dot(n)                           # a qué altura sobre la rueda
        if previa:
            u, v, e, h = Vector(o["ts_b_u"]), Vector(o["ts_b_v"]), o["ts_b_e"], o["ts_b_h"]
        if cilindro:
            # el cilindro manda: la biela apunta al centro del bloque, a su altura,
            # aunque la varilla estuviera colocada mirando a otro sitio
            rb = _centro(cilindro) - C
            ub = rb - n * rb.dot(n)
            if ub.length > 1e-4:
                u = ub.normalized()
                v = n.cross(u)
                e = 0.0
                h = rb.dot(n)
                lado = eje if eje.dot(u) >= 0 else -eje
                giro = lado.rotation_difference(u)
                loc, rot, esc = o.matrix_world.decompose()
                o.matrix_world = Matrix.LocRotScale(C + u * rb.dot(u) * 0.5 + n * h, giro @ rot, esc)
                context.view_layer.update()
        # 2) dónde engancha de verdad (punta del codo) y su largo real
        o["ts_b_k"] = k
        o["ts_b_n"] = list(n)
        unit_k = Vector([1 if i == k else 0 for i in range(3)])
        eje = (o.matrix_world.to_3x3() @ unit_k).normalized()
        o["ts_b_kdir"] = 1 if eje.dot(u) < 0 else -1      # ¿+k apunta a la rueda?
        lado = 1 if h >= 0 else -1
        # que el codo baje recto hacia la rueda: girar la varilla sobre su eje
        med = _puntos(o, lado)
        if med:
            A, eb, Bc, gl = med
            Mw = o.matrix_world.to_3x3()
            d = Mw @ (A - Bc)
            d -= eje * d.dot(eje)
            if d.length > gl * max(o.scale) * 0.3:
                objetivo = -n * lado
                objetivo -= eje * objetivo.dot(eje)
                ang = d.normalized().angle(objetivo.normalized())
                if d.cross(objetivo).dot(eje) < 0:
                    ang = -ang
                c0 = o.matrix_world.translation.copy()
                o.matrix_world = (Matrix.Translation(c0) @ Matrix.Rotation(ang, 4, eje)
                                  @ Matrix.Translation(-c0) @ o.matrix_world)
                context.view_layer.update()
        L = _ajustar_varilla(o, lado, compensar=True) or L
        context.view_layer.update()
        rel = o.matrix_world.translation - C
        if cilindro and ub.length > 1e-4:
            # el eje del tubo, a la altura del centro del bloque
            mw = o.matrix_world.copy()
            mw.translation = C + u * rel.dot(u) + n * h
            o.matrix_world = mw
            context.view_layer.update()
        elif not previa:
            e, h = rel.dot(v), rel.dot(n)

        r = self.radio
        if cilindro:
            # que la biela, en su punto más retirado (pivote al otro lado), siga
            # metida en el cilindro: alargarla a lo largo de su eje si hace falta
            caja = [cilindro.matrix_world @ Vector(c) for c in cilindro.bound_box]
            cara = min((c - C).dot(u) for c in caja)
            fondo = max((c - C).dot(u) for c in caja)
            prof = fondo - cara
            # la carrera (2r) tiene que caber en el bloque: si no, se reduce el radio
            if 2 * r > prof * 0.8:
                r = prof * 0.4
                self.report({"WARNING"}, f"Radio de la manivela reducido a {r:.2f} m: el bloque mide {prof:.2f} m")
            # lo justo para que en su punto más fuera siga metida y en el más dentro no salga por detrás
            dentro = (prof - 2 * r) / 2
            L_nuevo = math.sqrt((cara + dentro + r) ** 2 + e * e)
            if abs(L_nuevo - L) > L * 0.005:
                o.scale[k] *= L_nuevo / L
                context.view_layer.update()
                self.report({"INFO"}, f"«{o.name}»: largo de {L:.2f} a {L_nuevo:.2f} m para encajar en «{cilindro.name}»")
                L = _ajustar_varilla(o, lado, compensar=True) or L_nuevo
        r = min(r, max(L - abs(e), 0.01) * 0.9)
        if r < self.radio:
            self.report({"WARNING"}, f"Radio reducido a {r:.2f} m para que la biela llegue")
        gamma = math.atan2(u.dot(Y0), u.dot(X0))  # ángulo de u medido en la rueda

        # 3) el giro de la biela se suma en el canal que gira alrededor de n
        ax = max(range(3), key=lambda i: abs(n[i]))
        o.rotation_mode = _MODO_EJE[ax]
        sg = 1.0 if n[ax] > 0 else -1.0
        o["ts_b_rot0"] = o.rotation_euler[ax]
        o["ts_b_sg"] = sg
        for nombre, vec in (("u", u), ("v", v)):
            o[f"ts_b_{nombre}"] = list(vec)
        o["ts_b_L"] = L
        # el largo se lee de la escala en cada momento: si estiras la varilla con S,
        # el extremo de la rueda sigue en el pivote y el otro entra más en el cilindro
        o["ts_b_Lu"] = L / o.scale[k] if o.scale[k] else L
        o["ts_b_e"] = e
        o["ts_b_h"] = h
        o["ts_b_gamma"] = gamma
        if "ts_b_grueso" not in o:
            o["ts_b_grueso"] = max(dims[i] for i in range(3) if i != k)
        b = o.ts_biela
        b.rueda = rueda
        b.radio = r
        b.fase = fase
        espejo_biela(o)

        def var(drv, nombre, id_, ruta):
            E._var(drv, nombre, id_, ruta)

        comunes = [("p", rueda, "rotation_euler[2]"), ("r", o, '["ts_b_r"]'), ("f", o, '["ts_b_f"]'),
                   ("L", o, '["ts_b_L"]'),
                   ("e", o, '["ts_b_e"]'), ("h", o, '["ts_b_h"]'), ("g", o, '["ts_b_gamma"]')]
        # OJO: el largo NO se lee de la escala dentro del driver (sería un ciclo:
        # la posición dependería de la propia transformación y Blender la calcula
        # con un fotograma de retraso). Lo actualiza el handler al escalar con S.
        L_ = "L"
        # θ (en el plano, medido desde u) = giro de la rueda + desfase  (el pivote está en p + f + g de la rueda)
        th = "(p+f)"
        s = f"(r*sin({th})-e)"
        xp = f"(r*cos({th}) + sqrt({L_}*{L_} - {s}*{s}))"
        for i in range(3):
            d = o.driver_add("location", i).driver
            d.type = "SCRIPTED"
            for nombre, id_, ruta in comunes + [("c", rueda, f"location[{i}]"), ("u", o, f'["ts_b_u"][{i}]'),
                                               ("v", o, f'["ts_b_v"][{i}]'), ("n", o, f'["ts_b_n"][{i}]')]:
                var(d, nombre, id_, ruta)
            # a mitad de camino entre el pivote y el pistón
            d.expression = f"c + u*(r*cos({th}) + {xp})/2 + v*(r*sin({th}) + e)/2 + n*h"
        try:
            o.driver_remove("rotation_euler", ax)
        except TypeError:
            pass
        d = o.driver_add("rotation_euler", ax).driver
        d.type = "SCRIPTED"
        for nombre, id_, ruta in comunes + [("b0", o, '["ts_b_rot0"]'), ("sg", o, '["ts_b_sg"]')]:
            var(d, nombre, id_, ruta)
        d.expression = f"b0 + sg*asin((e - r*sin({th}))/{L_})"
        o.lock_location = (True, True, True)
        o.lock_rotation = (True, True, True)

        # 4) el pivote, hijo de la rueda: gira con ella
        if self.pivote:
            viejo = bpy.data.objects.get(o.get("ts_b_pivote", ""))
            if viejo:
                bpy.data.objects.remove(viejo)
            me = bpy.data.meshes.new("Pivote")
            bm = bmesh.new()
            grueso = min(dims[i] for i in range(3) if i != k)
            bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=grueso * 0.45,
                                  radius2=grueso * 0.45, depth=2.0)
            bm.to_mesh(me)
            bm.free()
            m = bpy.data.objects.new(f"Pivote ({o.name})", me)
            for c in o.users_collection:
                c.objects.link(m)
            m.parent = rueda
            m.matrix_parent_inverse = Matrix.Identity(4)
            o["ts_b_pivote"] = m.name
            if rueda.material_slots and rueda.material_slots[0].material:
                materiales.asignar(m, rueda.material_slots[0].material)
            _colocar_pivote(m, o, rueda)
        # el pivote está en el ángulo f + g de la rueda; θ = p + f mide desde u, que está en g
        return True


class TS_OT_soltar_biela(bpy.types.Operator):
    """Quita la biela: la varilla se queda quieta donde esté ahora"""
    bl_idname = "taller.soltar_biela"
    bl_label = "Soltar biela"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.ts_biela.rueda is not None

    def execute(self, context):
        o = context.active_object
        mw = o.matrix_world.copy()
        _quitar_drivers_loc(o)
        for i in range(3):
            try:
                o.driver_remove("rotation_euler", i)
            except TypeError:
                pass
        o.matrix_world = mw
        o.ts_biela.rueda = None
        o.lock_location = (False, False, False)
        o.lock_rotation = (False, False, False)
        m = bpy.data.objects.get(o.get("ts_b_pivote", ""))
        if m:
            bpy.data.objects.remove(m)
        return {"FINISHED"}


CLASES = (TS_Correa, TS_Piston, TS_Biela, TS_OT_mismo_eje, TS_OT_correa, TS_OT_piston, TS_OT_soltar_piston,
          TS_OT_biela, TS_OT_soltar_biela)


def registrar():
    bpy.types.Object.ts_correa = bpy.props.PointerProperty(type=TS_Correa)
    bpy.types.Object.ts_piston = bpy.props.PointerProperty(type=TS_Piston)
    bpy.types.Object.ts_biela = bpy.props.PointerProperty(type=TS_Biela)
    if actualizar_correas not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(actualizar_correas)


def quitar():
    if actualizar_correas in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(actualizar_correas)
    del bpy.types.Object.ts_correa
    del bpy.types.Object.ts_piston
    del bpy.types.Object.ts_biela
