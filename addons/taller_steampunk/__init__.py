"""Taller Steampunk — herramientas para El Último Drago.

Dónde está todo:
  - Shift+A → Taller steampunk   (crear tuberías, engranajes y piezas)
  - Panel N → pestaña Taller      (editar lo que está seleccionado, siempre)
"""
import bpy

from . import engranajes, materiales, mecanismos, piezas, tuberias


class TS_PT_base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Taller"


class TS_PT_tuberias(TS_PT_base, bpy.types.Panel):
    bl_label = "Tuberías"
    bl_idname = "TS_PT_tuberias"

    def draw(self, context):
        lay = self.layout
        fila = lay.row(align=True)
        fila.operator("taller.tuberia_nueva", icon="ADD")
        fila.operator("taller.curva_a_tuberia", icon="CURVE_DATA")
        obj = context.active_object
        mod = tuberias.modificador(obj)
        if not mod:
            lay.label(text="Selecciona una tubería para editarla", icon="INFO")
            return
        caja = lay.box()
        caja.label(text=obj.name, icon="MOD_SCREW")
        for it in tuberias.entradas_visibles(mod):
            struct, prop = tuberias.entrada_rna(mod, it.identifier)
            caja.prop(struct, prop, text=it.name)
        poly = all(s.type == "POLY" for s in obj.data.splines) if obj.type == "CURVE" else True
        if not poly:
            caja.label(text="Curva Bézier: los codos no se redondean", icon="ERROR")
            caja.operator("taller.tuberia_poly", icon="IPO_LINEAR")
        estrecho, cortas = tuberias.problemas(obj, mod)
        if estrecho:
            av = lay.box()
            av.alert = True
            av.label(text="El codo es más estrecho que el tubo:", icon="ERROR")
            av.label(text="se arruga. Sube la Curva del codo.")
            av.operator("taller.codo_medida", icon="SPHERECURVE")
        if cortas:
            av = lay.box()
            av.alert = True
            av.label(text=f"{cortas} esquina(s) con un tramo muy corto:", icon="ERROR")
            av.label(text="el codo no cabe y se aplasta. En Edit")
            av.label(text="Mode aleja ese punto (G), o borra")
            av.label(text="el punto sobrante (X), o baja el codo.")
            av.operator("taller.alargar_tramos", icon="ARROW_LEFTRIGHT")
        col = lay.column(align=True)
        col.label(text="Edit Mode (Tab): G mover · E alargar · Alt+S grosor")


def _nuevo(lay, texto, icono, tipo, **kw):
    op = lay.operator("taller.engranaje_nuevo", text=texto, icon=icono)
    op.tipo = tipo
    for k, v in kw.items():
        setattr(op, k, v)


class TS_PT_engranajes(TS_PT_base, bpy.types.Panel):
    bl_label = "Engranajes y mecanismos"
    bl_idname = "TS_PT_engranajes"

    def draw(self, context):
        lay = self.layout
        fila = lay.row(align=True)
        _nuevo(fila, "Engranaje", "ADD", "EXTERIOR")
        _nuevo(fila, "Corona", "ADD", "INTERIOR", dientes=48, radio=1.0, estilo="MACIZO")
        _nuevo(fila, "Polea", "ADD", "POLEA", radio=0.3)
        obj = context.active_object
        if obj and obj.ts_correa.a:
            self._correa(lay, obj)
            return
        if obj and obj.ts_piston.rueda:
            self._piston(lay, obj)
            return
        if obj and obj.ts_biela.rueda:
            self._biela(lay, obj)
            return
        if not (obj and obj.ts_engranaje.es_engranaje):
            lay.label(text="Selecciona una pieza para editarla", icon="INFO")
            return
        p = obj.ts_engranaje
        self._avisos(lay, context, obj)

        caja = lay.box()
        caja.label(text=obj.name, icon="PREFERENCES")
        caja.prop(p, "tipo", expand=True)
        if p.tipo == "POLEA":
            caja.prop(p, "radio_polea")
        else:
            caja.prop(p, "dientes")
            fila = caja.row()
            fila.enabled = p.pareja is None or p.relacion != "DIENTES"
            fila.prop(p, "modulo", text="Tamaño del diente" if fila.enabled else "Diente (lo marca su pareja)")
        caja.prop(p, "grosor")
        if p.tipo != "INTERIOR":
            caja.prop(p, "estilo", expand=True)
            if p.estilo != "MACIZO":
                caja.prop(p, "radios")
        caja.label(text=f"Mide {2 * engranajes.radio_exterior(p):.2f} m de lado a lado")

        self._tren(lay, context, obj, p)

    def _avisos(self, lay, context, obj):
        if obj.mode == "EDIT":
            av = lay.box()
            av.alert = True
            av.label(text="Estás en Edit Mode", icon="ERROR")
            av.label(text="Aquí mueves la forma, no la pieza:")
            av.label(text="el eje (punto naranja) se queda atrás.")
            av.label(text="Pulsa Tab para volver a Object Mode.")
        elif engranajes.descentrado(obj):
            av = lay.box()
            av.alert = True
            av.label(text="La forma se ha separado de su eje", icon="ERROR")
            av.label(text="Girará descentrado y saltará al editarlo.")
            av.operator("taller.centrar", icon="PIVOT_CURSOR")
        if engranajes.escalado(obj):
            av = lay.box()
            av.alert = True
            av.label(text="Lo has cambiado de tamaño con S", icon="ERROR")
            av.label(text="Lo que vaya unido a él no encajará.")
            av.operator("taller.hornear_escala", icon="FULLSCREEN_ENTER")
            av.label(text="Para el tamaño: Dientes / Radio en el panel")
        ts = context.scene.tool_settings
        if ts.transform_pivot_point == "CURSOR":
            av = lay.box()
            av.label(text="R y S giran alrededor del cursor 3D", icon="INFO")
            av.prop(ts, "transform_pivot_point", text="Usar")

    def _tren(self, lay, context, obj, p):
        tren = lay.box()
        tren.label(text="Mecanismo", icon="LINKED")
        if p.pareja:
            info = tren.column(align=True)
            que = {"DIENTES": "Engrana con", "EJE": "Va en el eje de", "CORREA": "Correa desde"}[p.relacion]
            info.label(text=f"{que} «{p.pareja.name}»", icon="LOCKED")
            if p.relacion == "CORREA":
                info.label(text="Muévela con G: la correa la sigue.")
                info.label(text="El giro se lo da la correa.")
            else:
                info.label(text="Se coloca y gira solo: no se mueve con G.")
                info.label(text=f"Para moverlo, mueve «{p.pareja.name}».")
            fila = tren.row(align=True)
            fila.operator("taller.seleccionar_pareja", icon="RESTRICT_SELECT_OFF")
            fila.operator("taller.soltar", icon="UNLINKED")
            if p.relacion == "DIENTES":
                tren.prop(p, "angulo", text="Posición alrededor")
                pa = p.pareja.ts_engranaje
                rel = p.dientes / pa.dientes
                sentido = "al mismo lado" if "INTERIOR" in (pa.tipo, p.tipo) else "al revés"
                tren.label(text=f"Gira {1 / rel:.2f}× más rápido y {sentido}" if rel < 1
                           else f"Gira {rel:.2f}× más lento y {sentido}")
            elif p.relacion == "EJE":
                tren.prop(p, "altura")
                tren.prop(p, "fase")
            else:
                tren.prop(p, "fase")
                ra = engranajes.radio_correa(p.pareja.ts_engranaje)
                rb = engranajes.radio_correa(p)
                tren.label(text=f"Gira {ra / rb:.2f}× de rápido y al mismo lado")
        else:
            tren.label(text="Esta pieza es la que manda.")
            tren.prop(p, "girar", text="Girar (animación)", toggle=True, icon="FILE_REFRESH")
            if p.girar:
                tren.prop(p, "vueltas")
        if _hay_giro(obj):
            jugando = context.screen and context.screen.is_animation_playing
            tren.operator("screen.animation_play", icon="PAUSE" if jugando else "PLAY",
                          text="Parar" if jugando else "Ver cómo gira")

        col = tren.column(align=True)
        if p.tipo == "INTERIOR":
            col.operator("taller.engranar", icon="ADD", text="Piñón dentro")
            col.operator("taller.correa", icon="ADD", text="Correa por fuera del aro")
        elif p.tipo == "EXTERIOR":
            col.operator("taller.engranar", icon="ADD", text="Engranar otro")
            col.operator("taller.corona_alrededor", icon="ADD")
        else:
            col.operator("taller.correa", icon="ADD")
        op = col.operator("taller.mismo_eje", icon="ADD", text="Polea en el mismo eje")
        op.tipo = "POLEA"
        op = col.operator("taller.mismo_eje", icon="ADD", text="Engranaje en el mismo eje")
        op.tipo = "EXTERIOR"
        col.operator("taller.biela", icon="CON_PIVOT")
        col.operator("taller.piston", icon="SORT_DESC", text="Pistón (solo adelante y atrás)")
        if p.tipo in ("POLEA", "INTERIOR") and len(context.selected_objects) < 2:
            tren.label(text="Correa a tu disco: Shift+clic en él y en", icon="INFO")
            tren.label(text="esta la última, y el botón de correa.")
        if len(context.selected_objects) < 2:
            tren.label(text="Biela: Ctrl+clic en la varilla, en el", icon="INFO")
            tren.label(text="bloque (cilindro) y en esta rueda la última.")
            if p.tipo == "EXTERIOR":
                tren.label(text="Corona ya hecha: Shift+clic en ella y", icon="INFO")
                tren.label(text="en este el último, y Corona alrededor.")

    def _correa(self, lay, obj):
        c = obj.ts_correa
        caja = lay.box()
        caja.label(text=f"Correa: {c.a.name} → {c.b.name if c.b else '?'}", icon="MOD_CURVE")
        caja.prop(c, "ancho")
        caja.prop(c, "grosor")
        caja.label(text="Se redibuja sola al mover las poleas.")
        caja.label(text="Para cambiar el recorrido, mueve las poleas.")

    def _biela(self, lay, obj):
        b = obj.ts_biela
        caja = lay.box()
        caja.label(text=f"Biela: la mueve «{b.rueda.name}»", icon="CON_PIVOT")
        caja.prop(b, "radio")
        caja.label(text=f"El pistón va y viene {2 * b.radio:.2f} m")
        caja.prop(b, "fase")
        caja.label(text=f"Largo: {max(obj.dimensions):.2f} m (cámbialo con S)")
        caja.label(text="Un extremo gira con el pivote de la rueda;")
        caja.label(text="el otro entra y sale del cilindro.")
        caja.operator("taller.soltar_biela", icon="UNLINKED")

    def _piston(self, lay, obj):
        p = obj.ts_piston
        caja = lay.box()
        caja.label(text=f"Pistón: lo mueve «{p.rueda.name}»", icon="SORT_DESC")
        caja.prop(p, "carrera")
        caja.prop(p, "fase")
        caja.label(text="No se mueve con G: lo mueve la rueda.")
        caja.operator("taller.soltar_piston", icon="UNLINKED")


def _hay_giro(obj):
    """¿Algo de esta cadena gira? (sube por las parejas hasta la que manda)"""
    vistos = set()
    while obj and obj.name not in vistos:
        vistos.add(obj.name)
        p = obj.ts_engranaje
        if p.pareja is None:
            return p.girar
        obj = p.pareja
    return False


class TS_PT_engranajes_mas(TS_PT_base, bpy.types.Panel):
    """Los ajustes finos, plegados para no agobiar"""
    bl_label = "Más opciones"
    bl_idname = "TS_PT_engranajes_mas"
    bl_parent_id = "TS_PT_engranajes"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.ts_engranaje.es_engranaje

    def draw(self, context):
        p = context.active_object.ts_engranaje
        col = self.layout.column(align=True)
        if p.estilo == "RADIOS":
            col.prop(p, "ancho_radio")
        col.prop(p, "ancho_aro")
        col.prop(p, "radio_buje")
        col.prop(p, "agujero")
        col = self.layout.column(align=True)
        col.prop(p, "grosor_buje")
        col.prop(p, "grosor_alma")
        self.layout.operator("taller.centrar", icon="PIVOT_CURSOR")


class TS_PT_piezas(TS_PT_base, bpy.types.Panel):
    bl_label = "Piezas"
    bl_idname = "TS_PT_piezas"

    def draw(self, context):
        lay = self.layout
        fila = lay.row(align=True)
        fila.operator("taller.valvula", icon="MESH_TORUS")
        fila.operator("taller.manometro", icon="MESH_CIRCLE")
        col = lay.column()
        col.enabled = bool(context.active_object and context.active_object.mode == "EDIT")
        col.operator("taller.remaches", icon="PARTICLE_POINT")
        if not col.enabled:
            lay.label(text="Remaches: selecciona aristas en Edit Mode", icon="INFO")
        lay.label(text="Ajustes de la pieza: panel abajo a la izq. (F9)")


class TS_PT_materiales(TS_PT_base, bpy.types.Panel):
    bl_label = "Materiales"
    bl_idname = "TS_PT_materiales"

    def draw(self, context):
        lay = self.layout
        col = lay.column(align=True)
        for clave, nombre, _ in materiales.ITEMS:
            op = col.operator("taller.material", text=nombre)
            op.tipo = clave
            op.parte = "TUBO"
        if tuberias.modificador(context.active_object):
            lay.label(text="Bridas: F9 tras aplicar → 'En tuberías'", icon="INFO")
        lay.label(text="Pátina: nodo 'Cantidad de pátina'", icon="NODE_MATERIAL")


class TS_MT_add(bpy.types.Menu):
    bl_label = "Taller steampunk"
    bl_idname = "TS_MT_add"

    def draw(self, context):
        lay = self.layout
        lay.operator_context = "EXEC_DEFAULT"
        lay.operator("taller.tuberia_nueva", icon="MOD_SCREW")
        lay.operator("taller.engranaje_nuevo", icon="PREFERENCES")
        op = lay.operator("taller.engranaje_nuevo", text="Corona (dientes por dentro)", icon="PREFERENCES")
        op.tipo, op.dientes, op.radio, op.estilo = "INTERIOR", 48, 1.0, "MACIZO"
        op = lay.operator("taller.engranaje_nuevo", text="Polea", icon="MESH_CIRCLE")
        op.tipo, op.radio = "POLEA", 0.3
        lay.separator()
        lay.operator("taller.valvula", icon="MESH_TORUS")
        lay.operator("taller.manometro", icon="MESH_CIRCLE")


def _menu(self, context):
    self.layout.menu(TS_MT_add.bl_idname, icon="TOOL_SETTINGS")


CLASES = (*materiales.CLASES, *tuberias.CLASES, *engranajes.CLASES, *mecanismos.CLASES, *piezas.CLASES,
          TS_PT_tuberias, TS_PT_engranajes, TS_PT_engranajes_mas, TS_PT_piezas, TS_PT_materiales, TS_MT_add)


def register():
    for c in CLASES:
        bpy.utils.register_class(c)
    engranajes.registrar_propiedad()
    if tuberias.actualizar_grupo not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(tuberias.actualizar_grupo)
    mecanismos.registrar()
    bpy.types.VIEW3D_MT_add.prepend(_menu)


def unregister():
    bpy.types.VIEW3D_MT_add.remove(_menu)
    if tuberias.actualizar_grupo in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(tuberias.actualizar_grupo)
    mecanismos.quitar()
    engranajes.quitar_propiedad()
    for c in reversed(CLASES):
        bpy.utils.unregister_class(c)
