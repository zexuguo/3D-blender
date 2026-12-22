# 3D con Blender

Mis proyectos de modelado 3D y las herramientas que me hago para ellos.

![Tres engranajes de latón, acero y cobre que giran encajados, con una tubería con bridas detrás](docs/img/escena.webp)

*Los engranajes y la tubería del addon, dibujados con código propio (sin Blender) con sus mismas reglas: módulo, perfil del diente y distancia entre centros. No es un render de la escena. Código en [`docs/escena/`](docs/escena/).*

## El Último Drago (`ultimo-drago/`)

Escena steampunk en Blender.

| Carpeta | Contenido |
|---|---|
| `referencias/` | Imágenes de referencia |
| `pruebas/` | Pruebas de modelado |
| `texturas/`, `assets/` | Texturas y piezas reutilizables |
| `final/` | Renders finales |
| `ultimo-drago_v01.blend` | Archivo principal |

## Addon «Taller steampunk» (`addons/taller_steampunk/`)

Addon de Blender en Python para construir la escena más rápido:

- **Shift+A → Taller steampunk**: crea tuberías, engranajes y piezas.
- **Panel N → pestaña Taller**: edita la pieza seleccionada (radio, dientes, recorrido de la tubería…).
- Módulos: `tuberias.py`, `engranajes.py`, `piezas.py`, `materiales.py`.

Instalación: Blender → Edit → Preferences → Add-ons → Install from disk → la carpeta `taller_steampunk`.
