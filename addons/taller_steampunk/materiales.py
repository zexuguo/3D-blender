"""Materiales procedurales steampunk.

Por qué procedurales: las tuberías y engranajes salen de Geometry Nodes o de
código y no tienen UV buenas. Estos materiales usan las coordenadas del objeto
(Object), así que se ven bien en cualquier forma sin desplegar UV.

Los colores salen de la paleta de Direccion-de-Arte.md del drago.
"""
import bpy


def _hex(h):
    """'#4F8F80' -> (r, g, b, 1) en espacio lineal (el que usa Blender por dentro)."""
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, 1.0)


# nombre: (metal, pátina, verdín por defecto, rugosidad metal, rugosidad pátina, escala ruido)
RECETAS = {
    "LATON_VERDIN": ("TS Latón con verdín", "#B8913F", "#3F6E62", 0.30, 0.32, 0.85, 5.0),
    "COBRE_VERDIN": ("TS Cobre con verdín", "#B0703C", "#4F8F80", 0.40, 0.30, 0.85, 4.0),
    "COBRE_LIMPIO": ("TS Cobre limpio", "#B0703C", "#3E6E62", 0.08, 0.25, 0.8, 6.0),
    "HIERRO_OXIDO": ("TS Hierro oxidado", "#3A3F4B", "#7A4528", 0.50, 0.45, 0.95, 3.0),
    "HIERRO_FUNDIDO": ("TS Hierro fundido", "#2B2E33", "#4A3A30", 0.15, 0.55, 0.9, 6.0),
}

ITEMS = [
    ("LATON_VERDIN", "Latón con verdín", "Engranajes, corazón-caldera, aureola"),
    ("COBRE_VERDIN", "Cobre con verdín", "Tuberías viejas (#4F8F80)"),
    ("COBRE_LIMPIO", "Cobre limpio", "Bridas y detalles que brillan (#B0703C)"),
    ("HIERRO_OXIDO", "Hierro oxidado", "Estructura de la cúpula, chapas"),
    ("HIERRO_FUNDIDO", "Hierro fundido", "Columnas victorianas, piezas negras"),
]


def material(clave):
    """Devuelve el material (lo crea la primera vez y luego lo reutiliza)."""
    nombre, metal, patina, verdin, r_metal, r_patina, escala = RECETAS[clave]
    mat = bpy.data.materials.get(nombre)
    if mat:
        return mat
    mat = bpy.data.materials.new(nombre)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links

    def nodo(tipo, x, y, **kw):
        n = N.new(tipo)
        n.location = (x, y)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    out = nodo("ShaderNodeOutputMaterial", 900, 0)
    bsdf = nodo("ShaderNodeBsdfPrincipled", 600, 0)
    coord = nodo("ShaderNodeTexCoord", -1100, 0)

    # 1) Ruido grande: manchas de pátina repartidas
    ruido = nodo("ShaderNodeTexNoise", -850, 100)
    ruido.inputs["Scale"].default_value = escala
    ruido.inputs["Detail"].default_value = 8.0
    ruido.inputs["Roughness"].default_value = 0.6
    L.new(coord.outputs["Object"], ruido.inputs["Vector"])

    # 2) Oclusión ambiental: la pátina se acumula en huecos y rincones,
    #    como en la realidad (ahí no se frota ni se limpia).
    ao = nodo("ShaderNodeAmbientOcclusion", -850, -200)
    ao.only_local = True
    ao.inputs["Distance"].default_value = 0.08
    hueco = nodo("ShaderNodeMath", -650, -200, operation="SUBTRACT")
    hueco.inputs[0].default_value = 1.0
    L.new(ao.outputs["AO"], hueco.inputs[1])

    # 3) Control único "Cantidad de pátina" (0 = limpio, 1 = cubierto)
    cant = nodo("ShaderNodeValue", -850, 350, label="Cantidad de pátina")
    cant.outputs[0].default_value = verdin
    # umbral = 0.75 - 0.4 * cantidad  -> más cantidad, umbral más bajo, más manchas
    umb = nodo("ShaderNodeMath", -650, 350, operation="MULTIPLY_ADD")
    umb.inputs[1].default_value = -0.4
    umb.inputs[2].default_value = 0.75
    L.new(cant.outputs[0], umb.inputs[0])
    umb2 = nodo("ShaderNodeMath", -450, 350, operation="ADD")
    umb2.inputs[1].default_value = 0.08
    L.new(umb.outputs[0], umb2.inputs[0])

    suma = nodo("ShaderNodeMath", -450, 100, operation="MULTIPLY_ADD")
    suma.inputs[1].default_value = 1.1
    L.new(hueco.outputs[0], suma.inputs[0])
    L.new(ruido.outputs["Fac"], suma.inputs[2])

    mascara = nodo("ShaderNodeMapRange", -250, 150, interpolation_type="SMOOTHSTEP")
    mascara.label = "Máscara de pátina"
    L.new(suma.outputs[0], mascara.inputs["Value"])
    L.new(umb.outputs[0], mascara.inputs["From Min"])
    L.new(umb2.outputs[0], mascara.inputs["From Max"])

    # 4) Color, metal y rugosidad según la máscara
    color = nodo("ShaderNodeMix", 50, 250, data_type="RGBA")
    color.inputs["A"].default_value = _hex(metal)
    color.inputs["B"].default_value = _hex(patina)
    L.new(mascara.outputs["Result"], color.inputs["Factor"])

    metalico = nodo("ShaderNodeMath", 50, 50, operation="SUBTRACT")
    metalico.inputs[0].default_value = 1.0
    L.new(mascara.outputs["Result"], metalico.inputs[1])

    rug = nodo("ShaderNodeMapRange", 50, -150)
    rug.inputs["To Min"].default_value = r_metal
    rug.inputs["To Max"].default_value = r_patina
    L.new(mascara.outputs["Result"], rug.inputs["Value"])

    # 5) Relieve fino: la pátina es más gruesa que el metal
    ruido_fino = nodo("ShaderNodeTexNoise", -250, -350)
    ruido_fino.inputs["Scale"].default_value = escala * 8
    ruido_fino.inputs["Detail"].default_value = 4.0
    L.new(coord.outputs["Object"], ruido_fino.inputs["Vector"])
    relieve = nodo("ShaderNodeBump", 300, -300)
    relieve.inputs["Strength"].default_value = 0.05
    relieve.inputs["Distance"].default_value = 0.02
    L.new(ruido_fino.outputs["Fac"], relieve.inputs["Height"])

    L.new(color.outputs["Result"], bsdf.inputs["Base Color"])
    L.new(metalico.outputs[0], bsdf.inputs["Metallic"])
    L.new(rug.outputs["Result"], bsdf.inputs["Roughness"])
    L.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    mat.diffuse_color = _hex(metal)  # color en el modo Solid del viewport
    mat.metallic = 0.8
    return mat


def material_simple(nombre, color, rugosidad=0.5, metalico=0.0, emision=0.0, cristal=False):
    """Materiales pequeños para piezas (esfera del manómetro, cristal, aguja)."""
    mat = bpy.data.materials.get(nombre)
    if mat:
        return mat
    mat = bpy.data.materials.new(nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = _hex(color)
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metalico
    if emision:
        bsdf.inputs["Emission Color"].default_value = _hex(color)
        bsdf.inputs["Emission Strength"].default_value = emision
    if cristal:
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["IOR"].default_value = 1.45
    mat.diffuse_color = _hex(color)
    return mat


def asignar(obj, mat, hueco=0):
    """Pone el material en el hueco indicado (crea huecos si faltan)."""
    while len(obj.material_slots) <= hueco:
        obj.data.materials.append(None)
    obj.material_slots[hueco].material = mat


class TS_OT_material(bpy.types.Operator):
    """Pone un material steampunk a los objetos seleccionados.
    En tuberías del Taller se aplica al tubo o a las bridas"""
    bl_idname = "taller.material"
    bl_label = "Aplicar material steampunk"
    bl_options = {"REGISTER", "UNDO"}

    tipo: bpy.props.EnumProperty(name="Material", items=ITEMS, default="LATON_VERDIN")
    parte: bpy.props.EnumProperty(
        name="En tuberías",
        items=[("TUBO", "Tubo", ""), ("BRIDAS", "Bridas", ""), ("AMBOS", "Las dos", "")],
        default="TUBO",
    )

    def execute(self, context):
        from . import tuberias
        mat = material(self.tipo)
        n = 0
        for obj in context.selected_objects:
            mod = tuberias.modificador(obj)
            if mod:
                if self.parte in {"TUBO", "AMBOS"}:
                    tuberias.poner_entrada(mod, "Material tubo", mat)
                if self.parte in {"BRIDAS", "AMBOS"}:
                    tuberias.poner_entrada(mod, "Material bridas", mat)
                obj.update_tag()
                n += 1
            elif obj.type in {"MESH", "CURVE"}:
                asignar(obj, mat, 0)
                n += 1
        if not n:
            self.report({"WARNING"}, "Selecciona algún objeto")
            return {"CANCELLED"}
        self.report({"INFO"}, f"{mat.name} en {n} objeto(s)")
        return {"FINISHED"}


CLASES = (TS_OT_material,)
