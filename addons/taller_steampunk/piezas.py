"""Piezas de atrezo: válvula de volante, manómetro y remaches.

Regla de Direccion-de-Arte: "cada pieza steampunk debe parecer que HACE algo".
Por eso hay válvulas y manómetros para poner en las tuberías (regular, medir) y
remaches para las chapas y remiendos de la cúpula (sujetar).
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import materiales, tuberias


def _toro(bm, R, r, seg=32, seg_r=10, matriz=Matrix(), mat=0):
    filas = []
    for i in range(seg):
        a = math.tau * i / seg
        fila = []
        for j in range(seg_r):
            b = math.tau * j / seg_r
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
            fila.append(bm.verts.new(matriz @ p))
        filas.append(fila)
    for i in range(seg):
        for j in range(seg_r):
            f = bm.faces.new((filas[i][j], filas[(i + 1) % seg][j],
                              filas[(i + 1) % seg][(j + 1) % seg_r], filas[i][(j + 1) % seg_r]))
            f.material_index = mat
            f.smooth = True


def _cilindro(bm, r, alto, matriz=Matrix(), seg=24, mat=0, r2=None, suave=True):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r,
                                radius2=r if r2 is None else r2, depth=alto, matrix=matriz)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat
            f.smooth = suave and len(f.verts) == 4


def _caja(bm, tam, matriz, mat=0):
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=matriz @ Matrix.Diagonal((*tam, 1)))
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat


def _objeto(context, nombre, bm, mats):
    me = bpy.data.meshes.new(nombre)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(nombre, me)
    tuberias.coleccion_destino(context).objects.link(obj)
    for m in mats:
        me.materials.append(m)
    obj.location = context.scene.cursor.location
    for o in context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    return obj


class TS_OT_valvula(bpy.types.Operator):
    """Válvula de volante: rueda con radios, vástago y cuerpo. Se crea en el
    cursor 3D; colócala sobre una tubería (consejo: Snap a Face)"""
    bl_idname = "taller.valvula"
    bl_label = "Válvula"
    bl_options = {"REGISTER", "UNDO"}

    radio: bpy.props.FloatProperty(name="Radio del volante", default=0.15, min=0.005, unit="LENGTH")
    radios: bpy.props.IntProperty(name="Radios", default=5, min=2, max=12)
    alto: bpy.props.FloatProperty(name="Altura del vástago", default=1.2, min=0.1, max=5,
                                  description="Veces el radio del volante")

    def execute(self, context):
        R = self.radio
        bm = bmesh.new()
        h = R * self.alto
        _toro(bm, R, R * 0.1, matriz=Matrix.Translation((0, 0, h)))
        for k in range(self.radios):
            a = math.tau * k / self.radios
            m = (Matrix.Translation((0, 0, h)) @ Matrix.Rotation(a, 4, "Z")
                 @ Matrix.Translation((R / 2, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
            _cilindro(bm, R * 0.045, R, m, seg=8)
        _cilindro(bm, R * 0.16, R * 0.22, Matrix.Translation((0, 0, h)), seg=6, suave=False)   # tuerca
        _cilindro(bm, R * 0.07, h, Matrix.Translation((0, 0, h / 2)), seg=12)                  # vástago
        _cilindro(bm, R * 0.35, h * 0.35, Matrix.Translation((0, 0, h * 0.175)), seg=24,       # cuerpo
                  r2=R * 0.2)
        _cilindro(bm, R * 0.42, R * 0.08, Matrix.Translation((0, 0, R * 0.04)), seg=24, suave=False)
        _objeto(context, "Válvula", bm, [materiales.material("LATON_VERDIN")])
        return {"FINISHED"}


class TS_OT_manometro(bpy.types.Operator):
    """Manómetro: esfera con marcas, aguja, cristal y toma. Mira hacia -Y
    (la vista frontal) y la toma sale hacia abajo"""
    bl_idname = "taller.manometro"
    bl_label = "Manómetro"
    bl_options = {"REGISTER", "UNDO"}

    radio: bpy.props.FloatProperty(name="Radio", default=0.12, min=0.005, unit="LENGTH")
    presion: bpy.props.FloatProperty(name="Aguja", default=0.7, min=0, max=1, subtype="FACTOR",
                                     description="0 = vacío, 1 = a tope (cerca del rojo da tensión)")
    luz: bpy.props.FloatProperty(name="Brillo de la esfera", default=0.0, min=0, max=20,
                                 description="Emisión de la esfera: un punto cálido de luz")

    def execute(self, context):
        R = self.radio
        bm = bmesh.new()
        # construido con la cara hacia +Z y luego girado entero para mirar a -Y
        prof = R * 0.4
        _cilindro(bm, R, prof, Matrix.Translation((0, 0, -prof / 2 - R * 0.03)), seg=40, mat=0)  # caja
        _toro(bm, R, R * 0.07, seg=40, seg_r=8, matriz=Matrix.Translation((0, 0, 0)), mat=0)  # bisel
        _cilindro(bm, R * 0.94, R * 0.01, Matrix.Translation((0, 0, -R * 0.02)), seg=40, mat=1, suave=False)
        # marcas cada 30°, en un arco de 270° (como los de verdad)
        for k in range(10):
            a = math.radians(225 - 270 * k / 9)
            m = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((R * 0.75, 0, -R * 0.012))
            _caja(bm, (R * 0.16, R * 0.025, R * 0.01), m, mat=2)
        a = math.radians(225 - 270 * self.presion)
        m = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((R * 0.3, 0, -R * 0.0))
        _caja(bm, (R * 0.85, R * 0.035, R * 0.012), m, mat=2)                                  # aguja
        _cilindro(bm, R * 0.07, R * 0.03, Matrix.Translation((0, 0, R * 0.005)), seg=12, mat=0)
        _cilindro(bm, R * 0.95, R * 0.01, Matrix.Translation((0, 0, R * 0.04)), seg=40, mat=3, suave=False)
        toma = Matrix.Translation((0, -R * 1.25, -prof / 2)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        _cilindro(bm, R * 0.12, R * 0.6, toma, seg=6, mat=0, suave=False)
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2, 4, "X"), verts=bm.verts)
        mats = [materiales.material("LATON_VERDIN"),
                materiales.material_simple("TS Esfera de manómetro", "#E9DFC8", 0.6, emision=self.luz),
                materiales.material_simple("TS Tinta negra", "#1A1A1A", 0.4),
                materiales.material_simple("TS Cristal", "#FFFFFF", 0.05, cristal=True)]
        if self.luz:
            mats[1] = materiales.material_simple(f"TS Esfera luminosa {self.luz:g}", "#F2C88A", 0.6,
                                                 emision=self.luz)
        _objeto(context, "Manómetro", bm, mats)
        return {"FINISHED"}


class TS_OT_remaches(bpy.types.Operator):
    """Pone remaches a lo largo de las aristas seleccionadas (Edit Mode).
    Ideal para chapas, remiendos de la cúpula y la cápsula"""
    bl_idname = "taller.remaches"
    bl_label = "Remaches en aristas"
    bl_options = {"REGISTER", "UNDO"}

    separacion: bpy.props.FloatProperty(name="Separación", default=0.12, min=0.005, unit="LENGTH")
    tam: bpy.props.FloatProperty(name="Radio", default=0.018, min=0.001, unit="LENGTH")
    hundir: bpy.props.FloatProperty(name="Hundir", default=0.3, min=0, max=1, subtype="FACTOR",
                                    description="Cuánto se mete la cabeza en la superficie")
    desplazar: bpy.props.FloatProperty(name="Separar del borde", default=0.0, unit="LENGTH",
                                       description="Mueve la fila hacia dentro de la cara")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "MESH" and o.mode == "EDIT"

    def execute(self, context):
        obj = context.active_object
        bm = bmesh.from_edit_mesh(obj.data)
        sel = [e for e in bm.edges if e.select]
        if not sel:
            self.report({"WARNING"}, "Selecciona aristas en Edit Mode")
            return {"CANCELLED"}
        mw = obj.matrix_world
        giro = mw.to_3x3().inverted().transposed()  # las normales se transforman así
        puntos = []
        for e in sel:
            a, b = e.verts[0].co, e.verts[1].co
            largo = (mw @ b - mw @ a).length
            n = max(1, round(largo / self.separacion))
            normal = Vector()
            for f in e.link_faces:
                normal += f.normal
            if normal.length < 1e-6:
                normal = (e.verts[0].normal + e.verts[1].normal)
            normal = (giro @ normal).normalized()
            dentro = Vector()
            if self.desplazar and e.link_faces:
                # hacia el centro de la primera cara: así la fila no queda en el filo
                f = e.link_faces[0]
                medio = (a + b) / 2
                dentro = (mw @ f.calc_center_median() - mw @ medio).normalized() * self.desplazar
            for i in range(n):
                t = (i + 0.5) / n
                puntos.append((mw @ a.lerp(b, t) + dentro, normal))

        nuevo = bmesh.new()
        r = self.tam
        for pos, nor in puntos:
            m = (Matrix.Translation(pos - nor * r * self.hundir)
                 @ nor.to_track_quat("Z", "Y").to_matrix().to_4x4())
            res = bmesh.ops.create_uvsphere(nuevo, u_segments=10, v_segments=6, radius=r, matrix=m)
            # se aplasta un poco: los remaches son cabezas redondeadas, no bolas
            centro = m.translation
            for v in res["verts"]:
                d = v.co - centro
                v.co = centro + d - nor * (d.dot(nor) * 0.45)
            for v in res["verts"]:
                for f in v.link_faces:
                    f.smooth = True
        me = bpy.data.meshes.new("Remaches")
        nuevo.to_mesh(me)
        nuevo.free()
        rem = bpy.data.objects.new(obj.name + " · remaches", me)
        (obj.users_collection[0] if obj.users_collection else context.collection).objects.link(rem)
        mat = obj.active_material or materiales.material("HIERRO_OXIDO")
        me.materials.append(mat)
        self.report({"INFO"}, f"{len(puntos)} remaches → {rem.name}")
        return {"FINISHED"}


CLASES = (TS_OT_valvula, TS_OT_manometro, TS_OT_remaches)
