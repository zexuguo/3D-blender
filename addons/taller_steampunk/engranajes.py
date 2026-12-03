"""Engranajes editables que engranan de verdad.

Mejoras respecto a Extra Mesh -> Gears:
  1. Los parámetros se quedan guardados en el objeto (panel N -> Taller).
     Puedes cambiar dientes, radios o grosor cuando quieras, no solo al crearlo.
  2. Estilos de verdad: macizo, con radios y con agujeros de aligeramiento,
     con buje más grueso y alma más fina (como los engranajes reales).
  3. "Engranar": crea un segundo engranaje pegado al primero, con los dientes
     encajados. Si giras o mueves el primero, los demás le siguen (drivers),
     y la velocidad cambia según el número de dientes.
  4. "Girar": anima el tren entero sin poner ni un fotograma clave.

Geometría: tamaño de los dientes = MÓDULO (m). Para que dos engranajes encajen
tienen que tener el mismo módulo, y la distancia entre centros es
    m * (dientes1 + dientes2) / 2
Así funcionan los engranajes reales, y es lo que usan los drivers.
"""
import math

import bmesh
import bpy

from . import tuberias
from mathutils import Matrix, Vector

TAU = math.tau


# ------------------------------------------------------------ geometría ----
def _solido_anillo(bm, exterior, interior, z0, z1, mat=0):
    """Une dos contornos con el mismo nº de puntos (lista de (x, y)) en una pieza
    cerrada entre las alturas z0 y z1 (una 'arandela' con forma)."""
    n = len(exterior)
    eb = [bm.verts.new((x, y, z0)) for x, y in exterior]
    et = [bm.verts.new((x, y, z1)) for x, y in exterior]
    ib = [bm.verts.new((x, y, z0)) for x, y in interior]
    it = [bm.verts.new((x, y, z1)) for x, y in interior]
    caras = []
    for i in range(n):
        j = (i + 1) % n
        caras += [
            bm.faces.new((et[i], et[j], it[j], it[i])),   # tapa de arriba
            bm.faces.new((eb[j], eb[i], ib[i], ib[j])),   # tapa de abajo
            bm.faces.new((eb[i], eb[j], et[j], et[i])),   # pared exterior
            bm.faces.new((ib[j], ib[i], it[i], it[j])),   # pared interior
        ]
    for f in caras:
        f.material_index = mat


def _circulo(r, n, desfase=0.0):
    return [(r * math.cos(desfase + TAU * i / n), r * math.sin(desfase + TAU * i / n)) for i in range(n)]


def _perfil_dientes(z, m, interior=False):
    """Contorno dentado. El diente i está centrado en el ángulo i*paso.
    interior=True: corona con los dientes hacia dentro (la punta mira al centro)."""
    r = m * z / 2              # radio primitivo (donde los dientes se tocan)
    ra = r + m                 # punta
    rf = max(r - 1.25 * m, m)  # fondo
    if interior:
        ra, rf = r - m, r + 1.25 * m
    paso = TAU / z
    pts, angs = [], []
    # fracciones del paso: fondo, primitivo, punta (0.235 en vez de 0.25 deja holgura)
    for i in range(z):
        c = i * paso
        for f, rad in ((-0.30, rf), (-0.235, r), (-0.15, ra), (0.15, ra), (0.235, r), (0.30, rf), (0.5, rf)):
            a = c + f * paso
            pts.append((rad * math.cos(a), rad * math.sin(a)))
            angs.append(a)
    return pts, angs, rf


def radio_efectivo(p):
    """El radio que 'trabaja': donde se tocan los dientes, o el fondo de la
    ranura de la polea (ahí apoya la correa). Es el que marca las velocidades."""
    if p.tipo == "POLEA":
        return p.radio_polea * (1 - RANURA)
    return p.modulo * p.dientes / 2


def radio_correa(p):
    """Dónde apoya una correa: el fondo de la ranura de una polea, o el borde
    de fuera (liso) de una corona."""
    if p.tipo == "INTERIOR":
        return radio_exterior(p)
    return radio_efectivo(p)


def radio_exterior(p):
    if p.tipo == "POLEA":
        return p.radio_polea
    if p.tipo == "INTERIOR":
        return p.modulo * p.dientes / 2 + 1.25 * p.modulo + p.ancho_aro
    return p.modulo * (p.dientes + 2) / 2


def tamano_ref(p):
    """Una medida 'pequeña' de la pieza para holguras y biseles."""
    return p.radio_polea * 0.08 if p.tipo == "POLEA" else p.modulo


RANURA = 0.12   # la ranura de la polea, en fracción del radio


def _construir_corona(obj):
    """Corona con dientes por dentro: un aro, sin buje ni radios (el piñón va dentro)."""
    p = obj.ts_engranaje
    z, m, t = p.dientes, p.modulo, p.grosor
    dentado, angs, rf = _perfil_dientes(z, m, interior=True)
    r_ext = rf + p.ancho_aro
    bm = bmesh.new()
    _solido_anillo(bm, [(r_ext * math.cos(a), r_ext * math.sin(a)) for a in angs], dentado, -t / 2, t / 2)
    return bm


def construir(obj):
    p = obj.ts_engranaje
    z, m, t = p.dientes, p.modulo, p.grosor
    if p.tipo == "INTERIOR":
        _terminar(obj, _construir_corona(obj))
        _agujeros(obj, 0, 0, 0)  # sin alma: quita el Boolean si lo hubiera
        return
    bm = bmesh.new()
    if p.tipo == "POLEA":
        # 1) llanta con ranura: dos pestañas y, entre ellas, el fondo donde apoya la correa
        R = p.radio_polea
        m = R * 0.08
        r_fondo = R * (1 - RANURA)
        r_aro = max(r_fondo - p.ancho_aro, m * 0.6)
        tp = t * 0.22
        _solido_anillo(bm, _circulo(R, 96), _circulo(r_aro, 96), -t / 2, -t / 2 + tp)
        _solido_anillo(bm, _circulo(R, 96), _circulo(r_aro, 96), t / 2 - tp, t / 2)
        _solido_anillo(bm, _circulo(r_fondo, 96), _circulo(r_aro, 96), -t / 2 + tp * 0.9, t / 2 - tp * 0.9)
    else:
        exterior, angs, rf = _perfil_dientes(z, m)
        r_aro = max(rf - p.ancho_aro, m * 0.6)
        # 1) corona dentada
        interior = [(r_aro * math.cos(a), r_aro * math.sin(a)) for a in angs]
        _solido_anillo(bm, exterior, interior, -t / 2, t / 2)
    r_buje = min(max(p.radio_buje, p.agujero + m * 0.3), r_aro - m * 0.3)
    r_aguj = min(p.agujero, r_buje - m * 0.2)

    # 2) buje (más grueso que la corona, como en las piezas reales)
    tb = t * p.grosor_buje
    if r_aguj > 0.0005:
        _solido_anillo(bm, _circulo(r_buje, 32), _circulo(r_aguj, 32), -tb / 2, tb / 2)
    else:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r_buje,
                              radius2=r_buje, depth=tb)

    # 3) alma entre buje y corona
    ta = t * p.grosor_alma
    solape = m * 0.05  # se mete un poco en buje y corona para que no queden rendijas
    if p.estilo == "RADIOS":
        largo = r_aro - r_buje + 2 * solape
        centro = (r_aro + r_buje) / 2
        for k in range(p.radios):
            a = TAU * k / p.radios + math.pi / max(z, 1)
            mat = (Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((centro, 0, 0))
                   @ Matrix.Diagonal((largo, p.ancho_radio, ta, 1)))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    else:
        nseg = 64
        _solido_anillo(bm, _circulo(r_aro + solape, nseg), _circulo(r_buje - solape, nseg), -ta / 2, ta / 2)
        # (estilo AGUJEROS: los agujeros los resta un Boolean, ver _agujeros)

    _terminar(obj, bm)
    _agujeros(obj, r_aro, r_buje, ta)


def _terminar(obj, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = obj.data
    me.clear_geometry()
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(35))
    except AttributeError:
        pass
    me.update()


def _agujeros(obj, r_aro, r_buje, ta):
    """Estilo 'Agujeros': un modificador Boolean resta un anillo de cilindros.
    Se hace con Boolean (y no a mano) porque así el borde queda limpio."""
    p = obj.ts_engranaje
    mod = obj.modifiers.get("TS Agujeros")
    if p.estilo != "AGUJEROS" or p.radios < 1 or p.tipo == "INTERIOR":
        if mod:
            cortador = mod.object
            obj.modifiers.remove(mod)
            if cortador and cortador.users <= 1:
                bpy.data.meshes.remove(cortador.data)
        return
    centro = (r_aro + r_buje) / 2
    r = min((r_aro - r_buje) * 0.36, centro * math.sin(math.pi / p.radios) * 0.75)
    bm = bmesh.new()
    for k in range(p.radios):
        a = TAU * k / p.radios
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r, radius2=r, depth=ta * 3,
                              matrix=Matrix.Translation((centro * math.cos(a), centro * math.sin(a), 0)))
    if mod and mod.object:
        cortador = mod.object
        cortador.data.clear_geometry()
    else:
        cortador = bpy.data.objects.new(obj.name + " (cortador)", bpy.data.meshes.new("TS cortador"))
        mod = mod or obj.modifiers.new("TS Agujeros", "BOOLEAN")
        mod.object = cortador
        mod.solver = "EXACT"
        # el cortador va oculto y emparentado al engranaje, así le sigue al moverlo
        # en la misma colección que su engranaje (antes iba suelto a la raíz de la escena)
        destino = obj.users_collection[0] if obj.users_collection else bpy.context.scene.collection
        destino.objects.link(cortador)
        cortador.hide_viewport = True
        cortador.hide_render = True
        cortador.parent = obj
    bm.to_mesh(cortador.data)
    bm.free()
    cortador.matrix_parent_inverse = Matrix.Identity(4)
    cortador.location = (0, 0, 0)
    _ordenar_modificadores(obj)  # el Boolean tiene que ir antes que el Bisel


def _ordenar_modificadores(obj):
    idx = obj.modifiers.find("TS Agujeros")
    if idx > 0:
        obj.modifiers.move(idx, 0)


# ------------------------------------------------------------- trenes ----
def espejo(obj):
    """Copia los datos que usan los drivers a Custom Properties normales
    (Object Properties → Custom Properties). Así el .blend funciona aunque se
    abra en un Blender SIN este addon (p. ej. el sobremesa para el render)."""
    p = obj.ts_engranaje
    obj["ts_dientes"] = p.dientes
    obj["ts_modulo"] = p.modulo
    obj["ts_angulo"] = p.angulo
    obj["ts_vueltas"] = p.vueltas
    obj["ts_radio"] = radio_correa(p)
    obj["ts_altura"] = p.altura
    obj["ts_fase"] = p.fase


def _al_cambiar_tren(self, context):
    espejo(self.id_data)
    self.id_data.update_tag()   # que los drivers que leen estos datos se recalculen ya


def hijos(obj, relacion="DIENTES"):
    """Los que cuelgan de obj. relacion=None: todos (dientes, mismo eje y correa)."""
    return [o for o in bpy.data.objects if o.ts_engranaje.es_engranaje and o.ts_engranaje.pareja == obj
            and (relacion is None or o.ts_engranaje.relacion == relacion)]


def _al_cambiar(self, context):
    obj = self.id_data
    if not self.es_engranaje or obj.type != "MESH":
        return
    espejo(obj)
    construir(obj)
    # el módulo lo marca la pareja: se propaga hacia los hijos
    for h in hijos(obj):
        if abs(h.ts_engranaje.modulo - self.modulo) > 1e-9:
            h.ts_engranaje.modulo = self.modulo


def _al_cambiar_tipo(self, context):
    """Corona/engranaje/polea: además de rehacer la forma, los que cuelgan de
    él necesitan otras fórmulas (p. ej. dentro de una corona se gira al mismo lado)."""
    _al_cambiar(self, context)
    obj = self.id_data
    if self.es_engranaje:
        for h in hijos(obj, None):
            enganchar(h, obj)


def _al_girar(self, context):
    obj = self.id_data
    if self.pareja:
        return
    try:
        obj.driver_remove("rotation_euler", 2)
    except TypeError:
        pass
    # con Girar activado, el giro Z lo manda la animación: se bloquea para que
    # la R no "pelee" con el driver (giraba y al soltar volvía a su sitio)
    obj.lock_rotation[2] = self.girar
    if self.girar:
        reproducir(context)
        espejo(obj)
        d = obj.driver_add("rotation_euler", 2).driver
        d.type = "SCRIPTED"
        _var(d, "fps", context.scene, "render.fps", "SCENE")
        _var(d, "v", obj, '["ts_vueltas"]')
        d.expression = "frame / fps * v * 2 * pi"


def _var(driver, nombre, id_, ruta, tipo="OBJECT"):
    v = driver.variables.new()
    v.name = nombre
    v.type = "SINGLE_PROP"
    v.targets[0].id_type = tipo
    v.targets[0].id = id_
    v.targets[0].data_path = ruta


def enganchar(b, a):
    """Drivers para que b siga a a. Tres maneras (b.ts_engranaje.relacion):
      DIENTES  b engrana con a: pegado a su borde, girando según los dientes.
      EJE      b va en el mismo eje que a, encima: gira exactamente igual.
      CORREA   b es una polea unida a la polea a por una correa: b se coloca
               donde quieras (G), solo se le manda el giro y la inclinación.
    Todo son 'simple expressions': funcionan aunque Blender tenga desactivado
    ejecutar Python del archivo, y sin el addon instalado."""
    b.rotation_mode = "ZYX"   # con ZYX, el canal Z es el giro sobre su propio eje
    a.rotation_mode = "ZYX"
    for ruta, i in (("location", 0), ("location", 1), ("location", 2),
                    ("rotation_euler", 0), ("rotation_euler", 1), ("rotation_euler", 2)):
        try:
            b.driver_remove(ruta, i)
        except TypeError:
            pass

    def drv(ruta, i, expr, variables):
        d = b.driver_add(ruta, i).driver
        d.type = "SCRIPTED"
        for nombre, id_, camino in variables:
            _var(d, nombre, id_, camino)
        d.expression = expr

    espejo(a)
    espejo(b)
    rel = b.ts_engranaje.relacion
    rx = [("rx", a, "rotation_euler[0]")]
    ry = [("ry", a, "rotation_euler[1]")]
    drv("rotation_euler", 0, "rx", rx)
    drv("rotation_euler", 1, "ry", ry)
    inclin = rx + ry
    phi = [("phi1", a, "rotation_euler[2]")]

    if rel == "CORREA":
        # misma velocidad en la correa: radio_a * giro_a = radio_b * giro_b, mismo sentido
        drv("rotation_euler", 2, "(ra/rb)*phi1 + f",
            phi + [("ra", a, '["ts_radio"]'), ("rb", b, '["ts_radio"]'), ("f", b, '["ts_fase"]')])
        return

    if rel == "EJE":
        # encima de a, a 'h' metros por su eje (el eje local Z de a, inclinado por Rx·Ry)
        h = [("h", b, '["ts_altura"]')]
        drv("location", 0, "ax + h*sin(ry)", h + inclin + [("ax", a, "location[0]")])
        drv("location", 1, "ay - h*sin(rx)*cos(ry)", h + inclin + [("ay", a, "location[1]")])
        drv("location", 2, "az + h*cos(rx)*cos(ry)", h + inclin + [("az", a, "location[2]")])
        drv("rotation_euler", 2, "phi1 + f", phi + [("f", b, '["ts_fase"]')])
        return

    # DIENTES
    dentro = a.ts_engranaje.tipo == "INTERIOR"                    # b es un piñón dentro de la corona a
    alrededor = b.ts_engranaje.tipo == "INTERIOR" and not dentro  # b es una corona alrededor de a
    comunes = [("m", a, '["ts_modulo"]'), ("z1", a, '["ts_dientes"]'),
               ("z2", b, '["ts_dientes"]'), ("th", b, '["ts_angulo"]')] + inclin
    # dentro de una corona el piñón está más cerca del centro: (z1 - z2) en vez de (z1 + z2)
    # alrededor: el centro de la corona queda en el lado contrario (signo menos)
    dist = "m*(z1-z2)/2" if dentro else ("(-m*(z2-z1)/2)" if alrededor else "m*(z1+z2)/2")
    # desplazamiento (dist·cos th, dist·sin th, 0) girado por la inclinación de a (Rx·Ry)
    drv("location", 0, f"ax + {dist}*cos(th)*cos(ry)", comunes + [("ax", a, "location[0]")])
    drv("location", 1, f"ay + {dist}*(sin(th)*cos(rx) + cos(th)*sin(ry)*sin(rx))",
        comunes + [("ay", a, "location[1]")])
    drv("location", 2, f"az + {dist}*(sin(th)*sin(rx) - cos(th)*sin(ry)*cos(rx))",
        comunes + [("az", a, "location[2]")])
    giro = phi + [("z1", a, '["ts_dientes"]'), ("z2", b, '["ts_dientes"]'), ("th", b, '["ts_angulo"]')]
    if dentro or alrededor:
        # piñón y corona se tocan por el mismo lado: giran AL MISMO LADO; donde la corona tiene un
        # diente (en el ángulo th), el piñón tiene un hueco
        drv("rotation_euler", 2, "th - pi/z2 + (z1/z2)*(phi1 - th)", giro)
    else:
        # fase: donde a tiene un diente, b tiene un hueco (ver explicación en la nota del vault)
        drv("rotation_euler", 2, "th + pi + (z1/z2)*(th - phi1) - pi/z2", giro)


def reproducir(context):
    """Arranca el Play para que se vea el giro sin tener que saber que hay que
    darle a Espacio. En modo sin ventana (renders) no hay pantalla: no hace nada."""
    pantalla = getattr(context, "screen", None)
    if pantalla and not pantalla.is_animation_playing:
        try:
            bpy.ops.screen.animation_play()
        except RuntimeError:
            pass


def bloquear(obj, si):
    """Un engranaje enganchado a otro lo colocan los drivers. Se bloquea G/R
    para que no parezca que se mueve y luego 'salte' de vuelta al soltar.
    La polea de una correa sí se mueve con G (la correa la sigue): solo se bloquea el giro."""
    loc = si and obj.ts_engranaje.relacion != "CORREA"
    obj.lock_location = (loc, loc, loc)
    obj.lock_rotation = (si, si, si)


def desplazamiento(obj):
    """Cuánto se ha separado la forma de su origen (en coordenadas del objeto).
    El addon siempre construye el engranaje centrado en el origen, así que si
    no lo está es que se movió la malla en Edit Mode: el origen (el punto
    naranja, y el eje sobre el que gira) se quedó atrás."""
    vs = obj.data.vertices
    if not vs:
        return Vector()
    xs, ys, zs = zip(*(v.co for v in vs))
    return Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))


def escalado(obj):
    sx, sy, sz = (abs(v) for v in obj.scale)
    return max(abs(sx - 1), abs(sy - 1), abs(sz - 1)) > 1e-4


def hornear_escala(obj):
    """Si se ha agrandado con S, pasa ese tamaño a las medidas del engranaje
    (módulo, grosor, buje...) y deja la escala en 1. Los drivers calculan la
    distancia entre centros con el módulo, no con la escala: con S el
    engranaje crece pero su pareja se coloca como si no, y queda metida dentro."""
    if not escalado(obj):
        return False
    sx, sy, sz = (abs(v) for v in obj.scale)
    r = (sx + sy) / 2
    p = obj.ts_engranaje
    p.es_engranaje = False        # para no reconstruir una vez por cada medida
    p.modulo = p.modulo * r
    p.radio_polea = p.radio_polea * r
    for k in ("ancho_aro", "radio_buje", "agujero", "ancho_radio"):
        setattr(p, k, getattr(p, k) * r)
    p.grosor = p.grosor * sz
    p.es_engranaje = True
    obj.scale = (1, 1, 1)
    bev = obj.modifiers.get("Bisel")
    if bev:
        bev.width = tamano_ref(p) * 0.08
    espejo(obj)
    construir(obj)
    for h in hijos(obj):           # el tamaño del diente lo marca la pareja
        h.ts_engranaje.modulo = p.modulo
    return True


def descentrado(obj):
    p = obj.ts_engranaje
    radio = radio_exterior(p)
    return desplazamiento(obj).length > max(radio * 0.02, 0.0005)


class TS_Engranaje(bpy.types.PropertyGroup):
    es_engranaje: bpy.props.BoolProperty(default=False)
    tipo: bpy.props.EnumProperty(
        name="Tipo", update=_al_cambiar_tipo, default="EXTERIOR",
        items=[("EXTERIOR", "Engranaje", "Dientes por fuera"),
               ("INTERIOR", "Corona", "Dientes por dentro: el piñón gira dentro de ella"),
               ("POLEA", "Polea", "Sin dientes, con ranura para una correa")])
    radio_polea: bpy.props.FloatProperty(name="Radio", default=0.3, min=0.01, unit="LENGTH",
                                         update=_al_cambiar)
    relacion: bpy.props.EnumProperty(
        name="Unido por", default="DIENTES",
        items=[("DIENTES", "Dientes", "Engrana con su pareja"),
               ("EJE", "Mismo eje", "Va en el eje de su pareja y gira igual"),
               ("CORREA", "Correa", "Una correa lo une a su pareja")])
    altura: bpy.props.FloatProperty(name="Separación en el eje", default=0.2, unit="LENGTH",
                                    update=_al_cambiar_tren,
                                    description="A qué distancia de su pareja va, a lo largo del eje")
    fase: bpy.props.FloatProperty(name="Giro inicial", default=0.0, subtype="ANGLE",
                                  update=_al_cambiar_tren)
    dientes: bpy.props.IntProperty(name="Dientes", default=24, min=6, max=300, update=_al_cambiar)
    modulo: bpy.props.FloatProperty(
        name="Módulo", default=0.05, min=0.001, max=5.0, unit="LENGTH", precision=3, update=_al_cambiar,
        description="Tamaño del diente. Dos engranajes solo encajan si tienen el mismo módulo")
    grosor: bpy.props.FloatProperty(name="Grosor", default=0.12, min=0.001, unit="LENGTH", update=_al_cambiar)
    estilo: bpy.props.EnumProperty(
        name="Estilo", update=_al_cambiar, default="RADIOS",
        items=[("MACIZO", "Macizo", "Alma llena, más fina que la corona"),
               ("RADIOS", "Radios", "Brazos entre el buje y la corona"),
               ("AGUJEROS", "Agujeros", "Alma con agujeros redondos (aligeramiento)")])
    radios: bpy.props.IntProperty(name="Radios / agujeros", default=6, min=0, max=24, update=_al_cambiar)
    ancho_radio: bpy.props.FloatProperty(name="Ancho de radio", default=0.08, min=0.001, unit="LENGTH",
                                         update=_al_cambiar)
    ancho_aro: bpy.props.FloatProperty(name="Ancho del aro", default=0.08, min=0.001, unit="LENGTH",
                                       update=_al_cambiar, description="Grosor de la corona bajo los dientes")
    radio_buje: bpy.props.FloatProperty(name="Radio del buje", default=0.12, min=0.001, unit="LENGTH",
                                        update=_al_cambiar)
    agujero: bpy.props.FloatProperty(name="Agujero del eje", default=0.05, min=0.0, unit="LENGTH",
                                     update=_al_cambiar)
    grosor_buje: bpy.props.FloatProperty(name="Buje (× grosor)", default=1.5, min=0.1, max=10,
                                         update=_al_cambiar)
    grosor_alma: bpy.props.FloatProperty(name="Alma (× grosor)", default=0.55, min=0.05, max=2,
                                         update=_al_cambiar)
    # tren de engranajes
    pareja: bpy.props.PointerProperty(name="Engrana con", type=bpy.types.Object)
    angulo: bpy.props.FloatProperty(name="Posición", default=0.0, subtype="ANGLE", update=_al_cambiar_tren,
                                    description="Dónde se coloca alrededor de su pareja")
    girar: bpy.props.BoolProperty(name="Girar (animación)", default=False, update=_al_girar,
                                  description="Anima el giro con un driver: sin fotogramas clave")
    vueltas: bpy.props.FloatProperty(name="Vueltas por segundo", default=0.1, soft_min=-2, soft_max=2,
                                     update=_al_cambiar_tren)


def nuevo_engranaje(context, nombre="Engranaje", **params):
    from . import materiales, tuberias
    me = bpy.data.meshes.new(nombre)
    obj = bpy.data.objects.new(nombre, me)
    tuberias.coleccion_destino(context).objects.link(obj)
    obj.rotation_mode = "ZYX"
    p = obj.ts_engranaje
    # se rellena con es_engranaje=False para no reconstruir 10 veces
    for k, v in params.items():
        setattr(p, k, v)
    p.es_engranaje = True
    materiales.asignar(obj, materiales.material("LATON_VERDIN"))
    bev = obj.modifiers.new("Bisel", "BEVEL")
    bev.width = tamano_ref(p) * 0.08
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.harden_normals = False
    construir(obj)
    return obj


# ------------------------------------------------------------ operadores ----
class TS_OT_engranaje_nuevo(bpy.types.Operator):
    """Crea un engranaje en el cursor 3D. Se puede editar siempre desde N → Taller"""
    bl_idname = "taller.engranaje_nuevo"
    bl_label = "Engranaje nuevo"
    bl_options = {"REGISTER", "UNDO"}

    dientes: bpy.props.IntProperty(name="Dientes", default=24, min=6, max=300)
    radio: bpy.props.FloatProperty(name="Radio aproximado", default=0.6, min=0.01, unit="LENGTH",
                                   description="Calcula el módulo para que mida esto")
    estilo: bpy.props.EnumProperty(items=TS_Engranaje.__annotations__["estilo"].keywords["items"],
                                   name="Estilo", default="RADIOS")
    vertical: bpy.props.BoolProperty(name="De pie (mirando a -Y)", default=False,
                                     description="Para aureolas y relojes de pared")
    tipo: bpy.props.EnumProperty(items=TS_Engranaje.__annotations__["tipo"].keywords["items"],
                                 name="Tipo", default="EXTERIOR")

    def execute(self, context):
        if self.tipo == "POLEA":
            R = self.radio
            obj = nuevo_engranaje(
                context, nombre="Polea", tipo="POLEA", radio_polea=R, estilo=self.estilo,
                grosor=R * 0.35, ancho_aro=R * 0.08, radio_buje=R * 0.2, agujero=R * 0.07,
                ancho_radio=R * 0.1, radios=5, modulo=R * 0.05)
        elif self.tipo == "INTERIOR":
            # radio = el de fuera del aro
            m = self.radio / (self.dientes / 2 + 1.25 + 1.6)
            obj = nuevo_engranaje(
                context, nombre="Corona", tipo="INTERIOR", dientes=self.dientes, modulo=m,
                grosor=max(m * 2.4, 0.01), ancho_aro=m * 1.6, estilo="MACIZO")
        else:
            m = 2 * self.radio / (self.dientes + 2)
            r = m * self.dientes / 2
            obj = nuevo_engranaje(
                context, dientes=self.dientes, modulo=m, estilo=self.estilo,
                grosor=max(m * 2.4, 0.01), ancho_aro=m * 1.6, radio_buje=r * 0.22,
                agujero=r * 0.08, ancho_radio=r * 0.12, radios=6 if self.dientes >= 18 else 4)
        obj.location = context.scene.cursor.location
        if self.vertical:
            obj.rotation_euler = (math.pi / 2, 0, 0)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        tuberias.avisar_destino(self, obj.users_collection[0])
        return {"FINISHED"}


class TS_OT_engranar(bpy.types.Operator):
    """Crea un engranaje que encaja con el activo. Si giras o mueves el activo,
    el nuevo le sigue"""
    bl_idname = "taller.engranar"
    bl_label = "Engranar otro"
    bl_options = {"REGISTER", "UNDO"}

    dientes: bpy.props.IntProperty(name="Dientes", default=12, min=6, max=300)
    angulo: bpy.props.FloatProperty(name="Posición", default=0.0, subtype="ANGLE")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        if o is None or not o.ts_engranaje.es_engranaje:
            return False
        if o.ts_engranaje.tipo == "POLEA":
            cls.poll_message_set("Una polea no tiene dientes: usa «Correa a otra polea»")
            return False
        return True

    def invoke(self, context, event):
        # cada engranaje nuevo, en otra posición, para que no se monten
        a = context.active_object
        n = len(hijos(a))
        if a.ts_engranaje.tipo == "INTERIOR":
            # el piñón, dentro: un tercio de los dientes de la corona
            self.dientes = max(6, a.ts_engranaje.dientes // 3)
        self.angulo = (math.radians(-35) + n * math.radians(110))
        if a.ts_engranaje.pareja:
            self.angulo = a.ts_engranaje.angulo + math.radians(-60)
        return self.execute(context)

    def execute(self, context):
        a = context.active_object
        if hornear_escala(a):
            self.report({"INFO"}, f"La escala de «{a.name}» pasa a sus medidas para que encajen")
        pa = a.ts_engranaje
        dentro = pa.tipo == "INTERIOR"
        if dentro and self.dientes > pa.dientes - 6:
            # dentro de la corona solo cabe un piñón bastante más pequeño
            self.dientes = max(6, pa.dientes - 6)
            self.report({"WARNING"}, f"Dentro de la corona caben como mucho {self.dientes} dientes")
        escala = self.dientes / pa.dientes
        r = pa.modulo * self.dientes / 2
        b = nuevo_engranaje(
            context, nombre="Piñón" if dentro else a.name.split(".")[0], dientes=self.dientes,
            modulo=pa.modulo, grosor=pa.grosor, estilo="RADIOS" if dentro else pa.estilo,
            ancho_aro=pa.ancho_aro,
            radio_buje=max(pa.radio_buje * min(escala, 1.0), r * 0.2),
            agujero=min(pa.agujero, r * 0.1), ancho_radio=pa.ancho_radio * max(min(escala, 1), 0.5),
            radios=pa.radios if self.dientes >= 18 else min(pa.radios, 4),
            grosor_buje=pa.grosor_buje, grosor_alma=pa.grosor_alma)
        if a.material_slots and a.material_slots[0].material:
            b.material_slots[0].material = a.material_slots[0].material
        b.ts_engranaje.pareja = a
        b.ts_engranaje.relacion = "DIENTES"
        b.ts_engranaje.angulo = self.angulo
        enganchar(b, a)
        bloquear(b, True)
        self.report({"INFO"}, f"«{b.name}» sigue a «{a.name}»: mueve o gira «{a.name}» y él le acompaña")
        for o in context.selected_objects:
            o.select_set(False)
        b.select_set(True)
        context.view_layer.objects.active = b
        return {"FINISHED"}


class TS_OT_corona_alrededor(bpy.types.Operator):
    """Pone una corona (dientes por dentro) alrededor del engranaje activo y la
    hace girar con él. Si también tienes seleccionada una corona suelta, usa esa"""
    bl_idname = "taller.corona_alrededor"
    bl_label = "Corona alrededor"
    bl_options = {"REGISTER", "UNDO"}

    dientes: bpy.props.IntProperty(name="Dientes de la corona", default=48, min=12, max=400)
    angulo: bpy.props.FloatProperty(name="Posición", default=math.pi, subtype="ANGLE",
                                    description="Hacia dónde queda el engranaje dentro de la corona")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        if not (o and o.ts_engranaje.es_engranaje and o.ts_engranaje.tipo == "EXTERIOR"):
            cls.poll_message_set("Selecciona el engranaje que irá dentro (el último, el activo)")
            return False
        return True

    def invoke(self, context, event):
        a = context.active_object
        sueltas = self._sueltas(context, a)
        self.dientes = sueltas[0].ts_engranaje.dientes if sueltas else a.ts_engranaje.dientes * 3
        return self.execute(context)

    def _sueltas(self, context, a):
        return [o for o in context.selected_objects if o != a and o.ts_engranaje.es_engranaje
                and o.ts_engranaje.tipo == "INTERIOR"]

    def execute(self, context):
        a = context.active_object
        hornear_escala(a)
        pa = a.ts_engranaje
        z = max(self.dientes, pa.dientes + 6)   # tiene que caber el engranaje dentro
        sueltas = self._sueltas(context, a)
        if sueltas:
            b = sueltas[0]
            hornear_escala(b)
            if b.ts_engranaje.pareja:
                self.report({"ERROR"}, f"«{b.name}» ya va unida a «{b.ts_engranaje.pareja.name}»: suéltala antes")
                return {"CANCELLED"}
            pb = b.ts_engranaje
            pb.es_engranaje = False
            pb.modulo = pa.modulo   # mismo tamaño de diente, o no encajan
            pb.dientes = z
            pb.es_engranaje = True
            construir(b)
        else:
            b = nuevo_engranaje(context, nombre="Corona", tipo="INTERIOR", dientes=z, modulo=pa.modulo,
                                grosor=pa.grosor, ancho_aro=pa.modulo * 1.6, estilo="MACIZO")
        pb = b.ts_engranaje
        pb.pareja = a
        pb.relacion = "DIENTES"
        pb.angulo = self.angulo
        enganchar(b, a)
        bloquear(b, True)
        for o in context.selected_objects:
            o.select_set(False)
        b.select_set(True)
        context.view_layer.objects.active = b
        self.report({"INFO"}, f"«{b.name}» rodea a «{a.name}» y gira con él (al mismo lado)")
        return {"FINISHED"}


class TS_OT_soltar(bpy.types.Operator):
    """Separa este engranaje de su pareja (quita los drivers y lo deja donde está)"""
    bl_idname = "taller.soltar"
    bl_label = "Soltar de su pareja"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.ts_engranaje.pareja is not None

    def execute(self, context):
        o = context.active_object
        mw = o.matrix_world.copy()
        for ruta in ("location", "rotation_euler"):
            for i in range(3):
                try:
                    o.driver_remove(ruta, i)
                except TypeError:
                    pass
        o.ts_engranaje.pareja = None
        bloquear(o, False)
        o.matrix_world = mw
        self.report({"INFO"}, f"«{o.name}» ya va por libre: muévelo con G")
        return {"FINISHED"}


class TS_OT_seleccionar_pareja(bpy.types.Operator):
    """Selecciona el engranaje al que sigue este (el que sí se mueve)"""
    bl_idname = "taller.seleccionar_pareja"
    bl_label = "Ir a su pareja"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.ts_engranaje.pareja is not None

    def execute(self, context):
        a = context.active_object.ts_engranaje.pareja
        for o in context.selected_objects:
            o.select_set(False)
        try:
            a.select_set(True)
        except RuntimeError:
            self.report({"WARNING"}, f"«{a.name}» está en una colección bloqueada u oculta")
            return {"CANCELLED"}
        context.view_layer.objects.active = a
        return {"FINISHED"}


class TS_OT_hornear_escala(bpy.types.Operator):
    """Pasa el tamaño que le diste con S a sus medidas de verdad (escala 1),
    para que los engranajes que encajan con él se coloquen bien"""
    bl_idname = "taller.hornear_escala"
    bl_label = "Aplicar el tamaño"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "MESH" and o.ts_engranaje.es_engranaje

    def execute(self, context):
        o = context.active_object
        if hornear_escala(o):
            self.report({"INFO"}, "Tamaño aplicado: la escala vuelve a 1")
        return {"FINISHED"}


class TS_OT_centrar(bpy.types.Operator):
    """Vuelve a poner el origen (el punto naranja, que es el eje de giro) en el
    centro del engranaje, sin moverlo de donde lo ves"""
    bl_idname = "taller.centrar"
    bl_label = "Arreglar el eje"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "MESH" and o.ts_engranaje.es_engranaje

    def execute(self, context):
        o = context.active_object
        if o.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        if o.ts_engranaje.pareja is None:
            # el origen va adonde está ahora la forma (en el mundo)
            m = o.matrix_world.copy()
            m.translation = m @ desplazamiento(o)
            o.matrix_world = m
        # al reconstruir, la forma vuelve a quedar centrada en el origen
        # (si va engranado, los drivers lo recolocan pegado a su pareja)
        construir(o)
        self.report({"INFO"}, "Eje arreglado: el origen vuelve a estar en el centro")
        return {"FINISHED"}


CLASES = (TS_Engranaje, TS_OT_engranaje_nuevo, TS_OT_engranar, TS_OT_corona_alrededor, TS_OT_soltar, TS_OT_seleccionar_pareja, TS_OT_hornear_escala, TS_OT_centrar)


def registrar_propiedad():
    bpy.types.Object.ts_engranaje = bpy.props.PointerProperty(type=TS_Engranaje)


def quitar_propiedad():
    del bpy.types.Object.ts_engranaje
