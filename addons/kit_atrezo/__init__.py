"""Kit de Atrezo: piezas sueltas para colocar a mano. No monta la escena.

Añadir:  Shift+A -> Kit de atrezo   o   N -> pestaña Kit      (salen en el cursor 3D)
"""
import random

import bpy

from .piezas import GRUPOS, PIEZAS, SIN_FORMA
from .util import Pieza


def pieza_de(o):
    """La pieza a la que pertenece el objeto (sirve aunque se seleccione su luz)."""
    while o is not None and not o.get("ka_pieza"):
        o = o.parent
    return o if o is not None and o["ka_pieza"] in PIEZAS else None


def luces(o):
    return [h for h in o.children if h.type == "LIGHT" and h.get("ka_luz")]


def poner_luz(o):
    """Aplica los ajustes a las luces de la pieza."""
    a = o.kit
    o.color = (*a.color, 1)     # la llama y la bombilla usan este color
    for i, h in enumerate(luces(o)):
        l, base = h.data, h["ka_base"] * a.potencia
        l.color = a.color
        h.hide_render = h.hide_viewport = not a.encendida
        try:
            l.driver_remove("energy")
        except TypeError:
            pass
        l.energy = base
        if a.parpadeo > 0:
            f, k = h["ka_fase"], a.parpadeo
            d = l.driver_add("energy").driver
            d.type = "SCRIPTED"
            d.expression = (f"{base:.3f}*(1 + {.12 * k:.3f}*sin(frame*{.61 + .07 * (f % 3):.3f} + {f:.2f})"
                            f" + {.08 * k:.3f}*sin(frame*{1.47 + .05 * (f % 4):.3f} + {f * 2:.2f}))")


def modelar(o):
    """Vuelve a hacer la forma de la pieza. No cambia su sitio, giro ni tamaño."""
    a = o.kit
    _, fn, _, _, _, tope = PIEZAS[o["ka_pieza"]]
    P = Pieza()
    ls = fn(P, random.Random(a.semilla), min(a.cantidad, tope) if tope else 1)
    if o.data.users > 1:        # copia hecha con Alt+D: se separa para no cambiar las demas
        o.data = o.data.copy()
    P.a_malla(o.data, 40, normales=o["ka_pieza"] not in ("PETALO", "HIERBA"))
    viejas = luces(o)
    for i, (pos, vatios, radio) in enumerate(ls):
        if i < len(viejas):
            h = viejas[i]
        else:
            h = bpy.data.objects.new(f"Luz de {o.name}", bpy.data.lights.new(f"Luz de {o.name}", "POINT"))
            for c in o.users_collection:
                c.objects.link(h)
            h.parent, h["ka_luz"], h["ka_fase"] = o, True, random.uniform(0, 6.28)
        h.location, h["ka_base"], h.data.shadow_soft_size = pos, vatios, radio
    poner_luz(o)


def _forma(self, context):
    if not self.parar and self.id_data.get("ka_pieza") in PIEZAS:
        modelar(self.id_data)


def _luz(self, context):
    if not self.parar and self.id_data.get("ka_pieza") in PIEZAS:
        poner_luz(self.id_data)


class KA_Ajustes(bpy.types.PropertyGroup):
    parar: bpy.props.BoolProperty(default=False, options={"HIDDEN"})
    semilla: bpy.props.IntProperty(name="Forma", description="Cada número es una forma distinta", default=1, min=0, max=99999, update=_forma)
    cantidad: bpy.props.IntProperty(name="Cuántas", default=1, min=1, max=80, update=_forma)
    encendida: bpy.props.BoolProperty(name="Luz encendida", default=True, update=_luz)
    potencia: bpy.props.FloatProperty(name="Potencia", description="1 es lo normal", default=1, min=0, max=50, soft_max=5, step=10, update=_luz)
    parpadeo: bpy.props.FloatProperty(name="Parpadeo", description="0 = luz quieta", default=0, min=0, max=3, step=10, update=_luz)
    color: bpy.props.FloatVectorProperty(name="Color", subtype="COLOR", size=3, default=(1, .50, .16), min=0, max=1, update=_luz)


class KA_OT_nueva(bpy.types.Operator):
    """Añade esta pieza en el cursor 3D. Muévela con G, gírala con R y cambia su tamaño con S"""
    bl_idname, bl_label = "kit.nueva", "Añadir pieza"
    bl_options = {"REGISTER", "UNDO"}
    tipo: bpy.props.EnumProperty(name="Pieza", items=[(k, v[0], "") for k, v in PIEZAS.items()])

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        nombre, _, grupo, _, n, _ = PIEZAS[self.tipo]
        col = context.collection
        if col.hide_select or col.hide_viewport:    # en una coleccion bloqueada no se podria seleccionar
            col = context.scene.collection
        o = bpy.data.objects.new(nombre, bpy.data.meshes.new(nombre))
        col.objects.link(o)
        o["ka_pieza"] = self.tipo
        o.location = context.scene.cursor.location
        a = o.kit
        a.parar = True
        a.semilla, a.cantidad = random.randint(1, 9999), max(1, n)
        a.parpadeo = 1 if grupo == "Velas" else 0
        a.parar = False
        modelar(o)
        for x in context.selected_objects:
            x.select_set(False)
        o.select_set(True)
        context.view_layer.objects.active = o
        return {"FINISHED"}


class ConPieza:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and any(pieza_de(o) for o in context.selected_objects)


class KA_OT_otra(ConPieza, bpy.types.Operator):
    """Cambia la forma al azar. Con varias piezas seleccionadas, cada una queda distinta"""
    bl_idname, bl_label = "kit.otra_forma", "Otra forma"

    def execute(self, context):
        for p in {pieza_de(o) for o in context.selected_objects} - {None}:
            if p["ka_pieza"] not in SIN_FORMA:
                p.kit.semilla = random.randint(1, 99999)
        return {"FINISHED"}


class KA_OT_duplicar(ConPieza, bpy.types.Operator):
    """Duplica la pieza CON su luz, al lado de la original. (Shift+D solo copia lo que esté seleccionado)"""
    bl_idname, bl_label = "kit.duplicar", "Duplicar con su luz"

    def execute(self, context):
        nuevas = []
        for p in {pieza_de(o) for o in context.selected_objects} - {None}:
            q = p.copy()
            q.data = p.data.copy()
            for c in p.users_collection:
                c.objects.link(q)
            for h in luces(p):
                k = h.copy()
                k.data = h.data.copy()
                for c in h.users_collection:
                    c.objects.link(k)
                k.parent, k["ka_fase"] = q, random.uniform(0, 6.28)
            q.location.y += max(.15, p.dimensions.y * 1.15)
            poner_luz(q)
            nuevas.append(q)
        for x in context.selected_objects:
            x.select_set(False)
        for q in nuevas:
            q.select_set(True)
        context.view_layer.objects.active = nuevas[0]
        return {"FINISHED"}


class KA_OT_borrar(ConPieza, bpy.types.Operator):
    """Borra la pieza y su luz, para que no quede una luz suelta"""
    bl_idname, bl_label = "kit.borrar", "Borrar con su luz"

    def execute(self, context):
        for p in {pieza_de(o) for o in context.selected_objects} - {None}:
            for h in luces(p):
                bpy.data.objects.remove(h, do_unlink=True)
            bpy.data.objects.remove(p, do_unlink=True)
        return {"FINISHED"}


class KA_PT_piezas(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Kit"
    bl_label, bl_idname = "Añadir una pieza", "KA_PT_piezas"

    def draw(self, context):
        lay = self.layout
        lay.label(text="Sale en el cursor 3D", icon="PIVOT_CURSOR")
        for g in GRUPOS:
            lay.label(text=g)
            f = lay.grid_flow(columns=2, even_columns=True, align=True)
            for k, v in PIEZAS.items():
                if v[2] == g:
                    f.operator("kit.nueva", text=v[0], icon=v[3]).tipo = k


class KA_PT_ajustes(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Kit"
    bl_label, bl_idname = "Ajustar la pieza", "KA_PT_ajustes"

    def draw(self, context):
        lay, o = self.layout, context.object
        p = pieza_de(o) if o and o.select_get() else None
        if p is None:
            lay.label(text="Selecciona una pieza del kit", icon="INFO")
            return
        tipo, a = p["ka_pieza"], p.kit
        nombre, _, _, icono, _, tope = PIEZAS[tipo]
        lay.label(text=nombre, icon=icono)
        c = lay.column(align=True)
        if tope:
            c.prop(a, "cantidad")
        if tipo not in SIN_FORMA:
            c.operator("kit.otra_forma", icon="FILE_REFRESH")
        if luces(p):
            b = lay.box()
            b.prop(a, "encendida", icon="OUTLINER_OB_LIGHT")
            c = b.column(align=True)
            c.active = a.encendida
            c.prop(a, "potencia")
            c.prop(a, "parpadeo")
            c.prop(a, "color")
        c = lay.column(align=True)
        c.operator("kit.duplicar", icon="DUPLICATE")
        c.operator("kit.borrar", icon="TRASH")


class KA_MT_add(bpy.types.Menu):
    bl_label, bl_idname = "Kit de atrezo", "KA_MT_add"

    def draw(self, context):
        for i, g in enumerate(GRUPOS):
            if i:
                self.layout.separator()
            for k, v in PIEZAS.items():
                if v[2] == g:
                    self.layout.operator("kit.nueva", text=v[0], icon=v[3]).tipo = k


def _menu(self, context):
    self.layout.menu(KA_MT_add.bl_idname, icon="OUTLINER_OB_LIGHT")


CLASES = (KA_Ajustes, KA_OT_nueva, KA_OT_otra, KA_OT_duplicar, KA_OT_borrar, KA_PT_piezas, KA_PT_ajustes, KA_MT_add)


def register():
    for c in CLASES:
        bpy.utils.register_class(c)
    bpy.types.Object.kit = bpy.props.PointerProperty(type=KA_Ajustes)
    bpy.types.VIEW3D_MT_add.prepend(_menu)


def unregister():
    bpy.types.VIEW3D_MT_add.remove(_menu)
    del bpy.types.Object.kit
    for c in reversed(CLASES):
        bpy.utils.unregister_class(c)
