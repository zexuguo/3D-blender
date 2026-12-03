"""Tuberías desde una curva, con Geometry Nodes.

Idea: tú dibujas solo el RECORRIDO (una curva Poly: cada vértice es un giro) y
un modificador de Geometry Nodes construye encima, en vivo:
  - el tubo, con los codos redondeados solos (Fillet Curve),
  - bridas con tornillos cada X metros y en los extremos,
  - grosor variable por punto (Alt+S en Edit Mode estrecha o ensancha el tubo).

Por qué así y no con Extra Mesh -> Pipe Joints: allí cada codo es un objeto
suelto que hay que alinear a mano con cada cilindro. Aquí mueves un vértice
(G) o añades un tramo (E) y todo se rehace solo. Nada se "hornea" hasta que tú
decidas aplicar el modificador.
"""
import math

import bpy

NOMBRE_GRUPO = "TS Tubería"
VERSION_GRUPO = 3  # súbelo si cambias el árbol de nodos, para regenerarlo


# ---------------------------------------------------------------- nodos ----
def _entrada(tree, nombre, tipo, valor=None, mini=None, maxi=None, desc=""):
    s = tree.interface.new_socket(nombre, in_out="INPUT", socket_type=tipo)
    if valor is not None:
        s.default_value = valor
    if mini is not None:
        s.min_value = mini
    if maxi is not None:
        s.max_value = maxi
    s.description = desc
    return s


def _construir_grupo():
    tree = bpy.data.node_groups.new(NOMBRE_GRUPO, "GeometryNodeTree")
    tree["ts_version"] = VERSION_GRUPO
    try:
        tree.is_modifier = True
    except AttributeError:
        pass

    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    _entrada(tree, "Radio", "NodeSocketFloat", 0.08, 0.001, 10.0, "Radio del tubo en metros")
    _entrada(tree, "Curva del codo", "NodeSocketFloat", 0.3, 0.0, 50.0,
             "Radio de giro en cada esquina. 0 = esquina en seco")
    _entrada(tree, "Segmentos del codo", "NodeSocketInt", 8, 1, 64, "Suavidad de los codos")
    _entrada(tree, "Resolución", "NodeSocketInt", 20, 3, 128, "Lados del tubo")
    _entrada(tree, "Bridas", "NodeSocketBool", True, desc="Anillos con tornillos")
    _entrada(tree, "Bridas cada", "NodeSocketFloat", 1.5, 0.05, 1000.0,
             "Distancia entre bridas en metros (siempre hay una en cada extremo)")
    _entrada(tree, "Tamaño brida", "NodeSocketFloat", 1.45, 1.0, 5.0, "Veces el radio del tubo")
    _entrada(tree, "Grosor brida", "NodeSocketFloat", 0.05, 0.001, 5.0, "En metros")
    _entrada(tree, "Tornillos", "NodeSocketInt", 8, 0, 64, "Tornillos por brida")
    _entrada(tree, "Material tubo", "NodeSocketMaterial")
    _entrada(tree, "Material bridas", "NodeSocketMaterial")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    _nodos(tree)
    return tree


def _nodos(tree):
    """Los nodos del grupo. Se puede volver a llamar sobre un grupo viejo: borra
    sus nodos y los rehace, y las tuberías ya hechas conservan sus ajustes."""
    tree.nodes.clear()
    N, L = tree.nodes, tree.links

    def nodo(tipo, x, y, **entradas):
        n = N.new(tipo)
        n.location = (x * 200, y * -160)
        for k, v in entradas.items():
            n.inputs[k].default_value = v
        return n

    def mates(op, a, b, x, y):
        n = nodo("ShaderNodeMath", x, y)
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    gi = nodo("NodeGroupInput", -6, 0)
    go = nodo("NodeGroupOutput", 8, 0)
    g = gi.outputs

    # --- recorrido con codos redondeados
    fillet = nodo("GeometryNodeFilletCurve", -4, 0, **{"Limit Radius": True})
    fillet.inputs["Mode"].default_value = "Poly"
    L.new(g["Geometry"], fillet.inputs["Curve"])
    L.new(g["Curva del codo"], fillet.inputs["Radius"])
    L.new(g["Segmentos del codo"], fillet.inputs["Count"])

    # --- el tubo
    perfil = nodo("GeometryNodeCurvePrimitiveCircle", -2, 2)
    L.new(g["Resolución"], perfil.inputs["Resolution"])
    L.new(g["Radio"], perfil.inputs["Radius"])
    radio_curva = nodo("GeometryNodeInputRadius", -2, 3)
    tubo = nodo("GeometryNodeCurveToMesh", 0, 0, **{"Fill Caps": True})
    L.new(fillet.outputs["Curve"], tubo.inputs["Curve"])
    L.new(perfil.outputs["Curve"], tubo.inputs["Profile Curve"])
    L.new(radio_curva.outputs["Radius"], tubo.inputs["Scale"])
    suave = nodo("GeometryNodeSetShadeSmooth", 2, 0)
    L.new(tubo.outputs["Mesh"], suave.inputs["Mesh"])
    mat_tubo = nodo("GeometryNodeSetMaterial", 4, 0)
    L.new(suave.outputs["Mesh"], mat_tubo.inputs["Geometry"])
    L.new(g["Material tubo"], mat_tubo.inputs["Material"])

    # --- puntos donde van las bridas (repartidos a igual distancia, extremos incluidos)
    remuestreo = nodo("GeometryNodeResampleCurve", -2, 5)
    remuestreo.inputs["Mode"].default_value = "Length"
    # la dirección del tubo se toma de la curva YA redondeada, antes de repartir las
    # bridas: si se calcula después (entre brida y brida), en una tubería corta con
    # codo sale la cuerda que corta el codo y la brida queda torcida
    captura = nodo("GeometryNodeCaptureAttribute", -3, 5)
    captura.domain = "POINT"
    captura.capture_items.new("VECTOR", "Tangente")
    L.new(fillet.outputs["Curve"], captura.inputs[0])
    L.new(nodo("GeometryNodeInputTangent", -4, 6).outputs[0], captura.inputs["Tangente"])
    L.new(captura.outputs[0], remuestreo.inputs["Curve"])
    L.new(g["Bridas cada"], remuestreo.inputs["Length"])
    # marcar los extremos (esos siempre llevan brida)
    marca = nodo("GeometryNodeStoreNamedAttribute", -1, 5)
    marca.data_type = "BOOLEAN"
    marca.domain = "POINT"
    marca.inputs["Name"].default_value = "ts_extremo"
    L.new(remuestreo.outputs["Curve"], marca.inputs["Geometry"])
    L.new(nodo("GeometryNodeCurveEndpointSelection", -2, 6).outputs[0], marca.inputs["Value"])
    puntos = nodo("GeometryNodeCurveToPoints", 0, 5)
    puntos.mode = "EVALUATED"
    L.new(marca.outputs["Geometry"], puntos.inputs["Curve"])

    # --- las esquinas del recorrido (los puntos del medio de la curva original)
    poly = nodo("GeometryNodeCurveSplineType", -4, 7)
    poly.spline_type = "POLY"
    L.new(g["Geometry"], poly.inputs[0])
    sin_extremos = nodo("GeometryNodeDeleteGeometry", -3, 7)
    sin_extremos.domain = "POINT"
    L.new(poly.outputs[0], sin_extremos.inputs[0])
    L.new(nodo("GeometryNodeCurveEndpointSelection", -4, 8).outputs[0], sin_extremos.inputs["Selection"])
    esquinas = nodo("GeometryNodeCurveToPoints", -2, 7)
    esquinas.mode = "EVALUATED"
    L.new(sin_extremos.outputs[0], esquinas.inputs["Curve"])
    # --- quitar las bridas que caerían encima de un codo (salvo las de los extremos):
    # el codo ocupa ~ 'Curva del codo' a cada lado de la esquina
    cerca = nodo("GeometryNodeProximity", 0, 7)
    cerca.target_element = "POINTS"
    L.new(esquinas.outputs["Points"], cerca.inputs[0])
    limite = mates("ADD", mates("MULTIPLY", g["Curva del codo"], 1.5, -1, 9), g["Grosor brida"], 0, 9)
    menor = nodo("FunctionNodeCompare", 1, 8)
    menor.data_type = "FLOAT"
    menor.operation = "LESS_THAN"
    L.new(cerca.outputs["Distance"], menor.inputs[0])
    L.new(limite, menor.inputs[1])
    extremo = nodo("GeometryNodeInputNamedAttribute", 0, 9)
    extremo.data_type = "BOOLEAN"
    extremo.inputs["Name"].default_value = "ts_extremo"
    quitar = nodo("FunctionNodeBooleanMath", 1, 9)
    quitar.operation = "NIMPLY"                     # cerca de un codo Y NO extremo
    L.new(menor.outputs[0], quitar.inputs[0])
    L.new(extremo.outputs["Attribute"], quitar.inputs[1])
    fuera = nodo("GeometryNodeDeleteGeometry", 2, 7)
    fuera.domain = "POINT"
    L.new(puntos.outputs["Points"], fuera.inputs[0])
    L.new(quitar.outputs[0], fuera.inputs["Selection"])

    giro = nodo("FunctionNodeAlignRotationToVector", 2, 6)
    giro.axis = "Z"
    L.new(captura.outputs["Tangente"], giro.inputs["Vector"])

    # --- una brida: disco + anillo de tornillos hexagonales
    r_brida = mates("MULTIPLY", g["Radio"], g["Tamaño brida"], -2, 8)
    disco = nodo("GeometryNodeMeshCylinder", 0, 8)
    L.new(g["Resolución"], disco.inputs["Vertices"])
    L.new(r_brida, disco.inputs["Radius"])
    L.new(g["Grosor brida"], disco.inputs["Depth"])

    # los tornillos van a medio camino entre el tubo y el borde de la brida
    r_anillo = mates("MULTIPLY", mates("ADD", g["Radio"], r_brida, -3, 10), 0.5, -2, 10)
    anillo = nodo("GeometryNodeMeshCircle", 0, 10)
    anillo.fill_type = "NONE"
    L.new(g["Tornillos"], anillo.inputs["Vertices"])
    L.new(r_anillo, anillo.inputs["Radius"])
    tornillo = nodo("GeometryNodeMeshCylinder", 0, 12, Vertices=6)
    L.new(mates("MULTIPLY", mates("SUBTRACT", r_brida, g["Radio"], -3, 12), 0.22, -2, 12),
          tornillo.inputs["Radius"])
    L.new(mates("MULTIPLY", g["Grosor brida"], 1.9, -2, 13), tornillo.inputs["Depth"])
    tornillos = nodo("GeometryNodeInstanceOnPoints", 2, 10)
    L.new(anillo.outputs["Mesh"], tornillos.inputs["Points"])
    L.new(tornillo.outputs["Mesh"], tornillos.inputs["Instance"])
    tornillos_r = nodo("GeometryNodeRealizeInstances", 3, 10)
    L.new(tornillos.outputs["Instances"], tornillos_r.inputs["Geometry"])
    brida = nodo("GeometryNodeJoinGeometry", 4, 8)
    L.new(tornillos_r.outputs["Geometry"], brida.inputs["Geometry"])
    L.new(disco.outputs["Mesh"], brida.inputs["Geometry"])

    # --- colocar una brida en cada punto, girada según el tubo y escalada con su grosor
    radio_punto = nodo("GeometryNodeInputRadius", 2, 7)
    bridas = nodo("GeometryNodeInstanceOnPoints", 5, 5)
    L.new(fuera.outputs[0], bridas.inputs["Points"])
    L.new(brida.outputs["Geometry"], bridas.inputs["Instance"])
    L.new(giro.outputs["Rotation"], bridas.inputs["Rotation"])
    L.new(radio_punto.outputs["Radius"], bridas.inputs["Scale"])
    bridas_r = nodo("GeometryNodeRealizeInstances", 6, 5)
    L.new(bridas.outputs["Instances"], bridas_r.inputs["Geometry"])
    mat_bridas = nodo("GeometryNodeSetMaterial", 7, 5)
    L.new(bridas_r.outputs["Geometry"], mat_bridas.inputs["Geometry"])
    L.new(g["Material bridas"], mat_bridas.inputs["Material"])

    interruptor = nodo("GeometryNodeSwitch", 7, 3)
    interruptor.input_type = "GEOMETRY"
    L.new(g["Bridas"], interruptor.inputs["Switch"])
    L.new(mat_bridas.outputs["Geometry"], interruptor.inputs["True"])

    todo = nodo("GeometryNodeJoinGeometry", 7, 0)
    L.new(interruptor.outputs[0], todo.inputs["Geometry"])
    L.new(mat_tubo.outputs["Geometry"], todo.inputs["Geometry"])
    L.new(todo.outputs["Geometry"], go.inputs[0])


def grupo():
    tree = bpy.data.node_groups.get(NOMBRE_GRUPO)
    if tree and tree.get("ts_version") == VERSION_GRUPO:
        return tree
    if tree:  # versión vieja: mismas entradas, nodos nuevos (las tuberías hechas se actualizan)
        _nodos(tree)
        tree["ts_version"] = VERSION_GRUPO
        return tree
    return _construir_grupo()


def leer_entrada(mod, nombre):
    ident = _id_entrada(mod, nombre)
    if not ident:
        return None
    struct, prop = entrada_rna(mod, ident)
    return struct.value if prop == "value" else mod.get(ident)


def problemas(obj, mod):
    """Lo que hace que una tubería salga rara, para avisar en el panel:
    (codo_estrecho, esquinas_cortas). Medidas en el mundo."""
    radio = leer_entrada(mod, "Radio") or 0
    codo = leer_entrada(mod, "Curva del codo") or 0
    estrecho = 0 < codo < radio * 1.2
    cortas = 0
    if obj.type == "CURVE":
        mw = obj.matrix_world
        for sp in obj.data.splines:
            pts = [mw @ p.co.xyz for p in (sp.points if sp.type == "POLY" else sp.bezier_points)]
            for i in range(1, len(pts) - 1):
                a, b = pts[i] - pts[i - 1], pts[i + 1] - pts[i]
                if a.length < 1e-6 or b.length < 1e-6:
                    continue
                desvio = a.angle(b)                       # 0 = recto, 90° = esquina en L
                necesita = codo * math.tan(desvio / 2)    # lo que ocupa el codo en cada tramo
                if min(a.length, b.length) < necesita * 0.98:
                    cortas += 1
    return estrecho, cortas


@bpy.app.handlers.persistent
def actualizar_grupo(*_):
    """Al abrir un .blend con tuberías de una versión vieja, ponerlas al día."""
    tree = bpy.data.node_groups.get(NOMBRE_GRUPO)
    if tree and tree.get("ts_version", 0) < VERSION_GRUPO:
        grupo()


# --------------------------------------------------------------- ayudas ----
def modificador(obj):
    if obj is None:
        return None
    for m in obj.modifiers:
        if m.type == "NODES" and m.node_group and m.node_group.name.startswith(NOMBRE_GRUPO):
            return m
    return None


def _id_entrada(mod, nombre):
    for it in mod.node_group.interface.items_tree:
        if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == nombre:
            return it.identifier
    return None


def entrada_rna(mod, ident):
    """Devuelve (struct, propiedad) para leer/escribir una entrada del modificador.
    Blender 5.x: mod.properties.inputs.Socket_N.value
    Blender 4.x: mod["Socket_N"] (propiedad ID)"""
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        s = getattr(props.inputs, ident, None)
        if s is not None:
            return s, "value"
    return mod, f'["{ident}"]'


def poner_entrada(mod, nombre, valor):
    ident = _id_entrada(mod, nombre)
    if not ident:
        return
    struct, prop = entrada_rna(mod, ident)
    if prop == "value":
        struct.value = valor
    else:
        mod[ident] = valor


def entradas_visibles(mod):
    for it in mod.node_group.interface.items_tree:
        if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.socket_type != "NodeSocketGeometry":
            yield it


def convertir(obj, radio=None):
    """Pone el modificador de tubería en una curva y sus materiales por defecto."""
    from . import materiales
    obj.data.bevel_depth = 0.0       # si no, saldría un tubo doble
    obj.data.extrude = 0.0
    obj.data.dimensions = "3D"
    mod = modificador(obj) or obj.modifiers.new("Tubería", "NODES")
    mod.node_group = grupo()
    poner_entrada(mod, "Material tubo", materiales.material("COBRE_VERDIN"))
    poner_entrada(mod, "Material bridas", materiales.material("COBRE_LIMPIO"))
    if radio:
        poner_entrada(mod, "Radio", radio)
    return mod


def _capas_usables(layer_coll, bloqueada=False, salida=None):
    """Recorre el Outliner y devuelve {colección: se_puede_usar}.
    Usable = no excluida, visible y SELECCIONABLE (también sus padres).
    Si metemos algo nuevo en una colección bloqueada, el usuario no puede ni
    seleccionarlo: fue justo lo que pasó con 05_Atrezo."""
    if salida is None:
        salida = {}
    c = layer_coll.collection
    bloqueada = (bloqueada or layer_coll.exclude or layer_coll.hide_viewport
                 or c.hide_viewport or c.hide_select)
    salida[c] = not bloqueada
    for hija in layer_coll.children:
        _capas_usables(hija, bloqueada, salida)
    return salida


def coleccion_destino(context):
    """Dónde va lo que se crea: 05_Maquinaria (o 05_Atrezo) si existe y se puede usar; si no,
    la colección activa; y si tampoco, la colección raíz de la escena.
    Devuelve una colección en la que el objeto nuevo SIEMPRE se puede seleccionar."""
    usables = _capas_usables(context.view_layer.layer_collection)
    # 05_Maquinaria si existe (idea 4); si no, la antigua 05_Atrezo
    for clave in ("maquinaria", "atrezo"):
        for c in bpy.data.collections:
            if clave in c.name.lower() and usables.get(c):
                return c
    if usables.get(context.collection):
        return context.collection
    return context.scene.collection


def avisar_destino(op, coleccion):
    """Mensaje en la barra de abajo para que se sepa dónde ha ido a parar."""
    op.report({"INFO"}, f"Creado en la colección «{coleccion.name}»")


# ------------------------------------------------------------ operadores ----
class TS_OT_alargar_tramos(bpy.types.Operator):
    """Alarga los tramos de los EXTREMOS que son demasiado cortos para que quepa
    el codo (mueve el punto final en la misma dirección). Los tramos del medio
    no se tocan: ahí hay que mover los puntos a mano"""
    bl_idname = "taller.alargar_tramos"
    bl_label = "Alargar los extremos cortos"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "CURVE" and modificador(o) is not None

    def execute(self, context):
        o = context.active_object
        mod = modificador(o)
        codo = leer_entrada(mod, "Curva del codo") or 0
        radio = leer_entrada(mod, "Radio") or 0
        grosor = leer_entrada(mod, "Grosor brida") or 0
        mw, inv = o.matrix_world, o.matrix_world.inverted()
        if o.mode == "EDIT":
            bpy.ops.object.mode_set(mode="OBJECT")
        n = 0
        for sp in o.data.splines:
            if sp.type != "POLY" or len(sp.points) < 3:
                continue
            P = sp.points
            for fin, vecino, otro in ((0, 1, 2), (len(P) - 1, len(P) - 2, len(P) - 3)):
                a = mw @ P[fin].co.xyz
                b = mw @ P[vecino].co.xyz
                c = mw @ P[otro].co.xyz
                tramo, sig = a - b, c - b
                if tramo.length < 1e-6 or sig.length < 1e-6:
                    continue
                desvio = math.pi - tramo.angle(sig)
                necesita = codo * math.tan(desvio / 2) + grosor + radio * 0.5
                if tramo.length < necesita:
                    nuevo = b + tramo.normalized() * necesita
                    P[fin].co = (*(inv @ nuevo), P[fin].co[3])
                    n += 1
        o.data.update_tag()
        self.report({"INFO"} if n else {"WARNING"},
                    f"{n} extremo(s) alargado(s)" if n else "Los tramos cortos están en medio: mueve esos puntos a mano (Tab, G)")
        return {"FINISHED"}


class TS_OT_codo_medida(bpy.types.Operator):
    """Pone la curva del codo a 1,5 veces el radio del tubo, para que no se arrugue"""
    bl_idname = "taller.codo_medida"
    bl_label = "Codo a la medida del tubo"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return modificador(context.active_object) is not None

    def execute(self, context):
        mod = modificador(context.active_object)
        poner_entrada(mod, "Curva del codo", round((leer_entrada(mod, "Radio") or 0.1) * 1.5, 3))
        context.active_object.update_tag()
        return {"FINISHED"}


class TS_OT_tuberia_nueva(bpy.types.Operator):
    """Crea una tubería nueva en el cursor 3D. Entra en Edit Mode y mueve (G) o
    extruye (E) sus puntos: codos y bridas se rehacen solos"""
    bl_idname = "taller.tuberia_nueva"
    bl_label = "Tubería nueva"
    bl_options = {"REGISTER", "UNDO"}

    forma: bpy.props.EnumProperty(
        name="Forma inicial",
        items=[
            ("RECTA", "Recta", "Un tramo recto"),
            ("L", "En L", "Sube y gira"),
            ("U", "En U", "Pasa por encima de algo"),
            ("Z", "En Z", "Escalón"),
        ],
        default="L",
    )
    largo: bpy.props.FloatProperty(name="Largo", default=2.0, min=0.1, unit="LENGTH")
    radio: bpy.props.FloatProperty(name="Radio", default=0.08, min=0.001, unit="LENGTH")

    def execute(self, context):
        a = self.largo
        puntos = {
            "RECTA": [(0, 0, 0), (a, 0, 0)],
            "L": [(0, 0, 0), (0, 0, a), (a, 0, a)],
            "U": [(0, 0, 0), (0, 0, a), (a, 0, a), (a, 0, 0)],
            "Z": [(0, 0, 0), (a, 0, 0), (a, 0, a * 0.6), (2 * a, 0, a * 0.6)],
        }[self.forma]
        cu = bpy.data.curves.new("Tubería", "CURVE")
        sp = cu.splines.new("POLY")
        sp.points.add(len(puntos) - 1)
        for p, co in zip(sp.points, puntos):
            p.co = (*co, 1.0)
        obj = bpy.data.objects.new("Tubería", cu)
        coleccion_destino(context).objects.link(obj)
        obj.location = context.scene.cursor.location
        convertir(obj, self.radio)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class TS_OT_curva_a_tuberia(bpy.types.Operator):
    """Convierte las curvas seleccionadas en tuberías (consejo: curvas Poly,
    cada vértice es un codo)"""
    bl_idname = "taller.curva_a_tuberia"
    bl_label = "Curva → tubería"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        curvas = [o for o in context.selected_objects if o.type == "CURVE"]
        if not curvas:
            self.report({"WARNING"}, "Selecciona una o más curvas")
            return {"CANCELLED"}
        for o in curvas:
            convertir(o)
        self.report({"INFO"}, f"{len(curvas)} tubería(s)")
        return {"FINISHED"}


class TS_OT_tuberia_poly(bpy.types.Operator):
    """Pasa la curva a tipo Poly: así cada vértice es un codo con su curva.
    (En curvas Bézier los codos no se redondean con 'Curva del codo')"""
    bl_idname = "taller.tuberia_poly"
    bl_label = "Pasar a Poly"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "CURVE"

    def execute(self, context):
        obj = context.active_object
        modo = obj.mode
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.curve.select_all(action="SELECT")
        bpy.ops.curve.spline_type_set(type="POLY")
        bpy.ops.object.mode_set(mode=modo)
        return {"FINISHED"}


CLASES = (TS_OT_tuberia_nueva, TS_OT_curva_a_tuberia, TS_OT_tuberia_poly, TS_OT_codo_medida,
          TS_OT_alargar_tramos)
