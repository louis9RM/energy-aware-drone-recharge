# ¿Cuándo debe recargar un dron? · Recarga dinámica con gemelo digital

[![ROS 2 Humble](https://img.shields.io/badge/ROS%202-Humble-22314E?logo=ros)](https://docs.ros.org/en/humble/)
[![Gazebo Classic 11](https://img.shields.io/badge/Gazebo-Classic%2011-F58113)](https://classic.gazebosim.org/)
[![Docker](https://img.shields.io/badge/Docker-listo-2496ED?logo=docker&logoColor=white)](#cómo-ejecutarla)
[![Licencia: MIT](https://img.shields.io/badge/c%C3%B3digo-MIT-green)](LICENSE)
[![Cómic: CC BY 4.0](https://img.shields.io/badge/c%C3%B3mic-CC%20BY%204.0-lightgrey)](#licencias)

Demo práctica de un aporte de investigación de 2026: un dron que **no** vuelve a recargar cuando la batería baja de un porcentaje fijo, sino cuando **lo que viene ya no le alcanza**.

> **«No recargues cuando estés casi vacío; recarga cuando lo que viene ya no te alcanza.»**

*English summary:* a ROS 2 + Gazebo demo of energy-safe recharging for drones, inspired by EA-MAOSS (IEEE Internet of Things Journal, 2026). A drone performs a warehouse inventory with a single charging pad. A fixed 10 % return-to-base rule loses the drone; a task-aware rule backed by a battery digital twin completes the mission.

---

## La idea en un cómic

![Cómic: cómo calculan los drones cuándo recargar](docs/comic.jpg)

## El problema

Muchos drones usan una regla fija: **«con el 10 % de batería, vuelve a la base»**. Esa regla no mira **dónde** está el dron ni **qué** le queda por hacer. Lejos de la base, el 10 % puede no alcanzar para volver; cerca, obliga a recargar antes de tiempo.

## El aporte del artículo

El artículo **EA-MAOSS** propone que el umbral de recarga sea **dinámico**:

1. **Gemelo digital de energía.** Antes de cada vuelo, un modelo de la batería predice cuánto costará.
2. **Umbral inferior dinámico** (*schedulability*). El dron solo acepta una tarea si le queda energía para **hacerla y aún volver a una estación** con margen de seguridad.
3. **Umbral superior.** Recarga **solo lo necesario**, sin llenar siempre al 100 %.

En sus simulaciones con enjambres de drones, la misión termina hasta un **49,8 % antes** y las recargas bajan hasta un **93,6 %** frente al umbral fijo del 10 %.

## La demo

Un dron hace el **inventario de un almacén**: debe escanear **10 etiquetas** en las estanterías, de las más cercanas a las más lejanas, con **una sola base de carga** al principio del pasillo.

![Demo en Gazebo: el dron con la regla del 10 % cae junto al último punto](docs/demo-tradicional.png)

*Regla fija del 10 %: escanea 9 de 10 puntos (en verde) y cae junto al último, a 8,5 m de la base.*

| Regla | Inventario | Recargas | Dron |
|---|---|---|---|
| **Tradicional**: vuelve al bajar del 10 % | 9 de 10 | 0 | **Cae**: desde el fondo, el 10 % no alcanza para volver |
| **Inteligente**: «¿me alcanza para hacerlo y volver?» | **10 de 10** | 2 (la 2.ª, solo hasta el 85 %) | Vuelve a la base |

Así decide el dron con la regla inteligente (salida real de la terminal):

```text
[ 19.0 s] Punto 7: el gemelo digital predice ir 7.4 + escanear 4.0 + volver 31.4 = 42.8 % (+5 margen); tengo 40.6 % → no me alcanza
[ 19.0 s] ↩ VUELVE A LA BASE: no me alcanza para el punto 7 y volver
...
[ 66.7 s] 🔋 En la base con 6.5 %. Recarga hasta 85 %
[ 80.6 s] Punto 10: el gemelo digital predice ir 34.8 + escanear 4.0 + volver 38.0 = 76.8 % (+5 margen); tengo 81.9 % → sigo
[ 91.8 s] ✔ Punto 10 escaneado  (10/10)  batería 44.2 %
```

## Cómo ejecutarla

Requisitos: **Linux con Docker** y escritorio gráfico (X11). Una tarjeta NVIDIA es opcional: si está, se usa.

```bash
git clone https://github.com/louis9RM/energy-aware-drone-recharge.git
cd energy-aware-drone-recharge
./demo.sh
```

La primera vez se construye la imagen (unos minutos). Se abren **Gazebo** y una terminal. En la terminal:

```bash
python3 mision.py tradicional
python3 mision.py inteligente
```

- Cerrar todo: `./demo.sh cerrar`
- Solo los cálculos, sin Gazebo (también fuera de Docker, con Python 3): `python3 mision.py inteligente --seco`

## Cómo funciona

```text
            ┌──────────────────────────── mision.py (nodo ROS 2) ───────────────────────────┐
            │                                                                                │
 punto k →  │  Gemelo digital: ir + escanear + volver = energía necesaria                    │
            │        │                                                                       │
            │        ├─ tradicional:  batería > 10 % ?            → sigue / vuelve a la base │
            │        └─ inteligente:  batería ≥ necesaria + margen? → sigue / vuelve y carga │
            │                                                      solo lo necesario         │
            └────────────────────── /set_entity_state, /spawn_entity ────────────────────────┘
                                                  │
                                    Gazebo Classic: almacén, dron, etiquetas
```

| Archivo | Qué es |
|---|---|
| [`mision.py`](mision.py) | Gemelo digital de la batería, las dos reglas de recarga y el movimiento del dron |
| [`mundo/generar_mundo.py`](mundo/generar_mundo.py) | Genera el almacén: estanterías, etiquetas y base de carga |
| [`Dockerfile`](Dockerfile), [`arrancar.sh`](arrancar.sh), [`demo.sh`](demo.sh) | Imagen y arranque |

Los parámetros (gasto por metro y por escaneo, margen de seguridad, velocidad de carga) están al principio de `mision.py`. Cámbialos y comprueba cuándo deja de funcionar cada regla.

## Qué se toma del artículo y qué no

| | En el artículo | En esta demo |
|---|---|---|
| Umbral de recarga según la tarea siguiente | ✅ | ✅ |
| Recargar solo lo necesario (umbral superior) | ✅ | ✅ |
| Gemelo digital de energía | Entrenado con vuelos reales de un DJI Matrice 100 | Modelo lineal con ruido del ±4 % |
| Cómo se decide | Lo **aprende** un agente con aprendizaje por refuerzo (PPO) | Regla programada |
| Drones | Enjambres de 4 a 8, con estaciones compartidas | 1 dron, 1 base |
| Modo centralizado / descentralizado | ✅ | ❌ |

La batería se gasta mucho más rápido que en la realidad para que cada prueba dure unos dos minutos. Las cifras de mejora citadas arriba son las del artículo, no las de esta demo.

## Referencia

M. Mokhtari, M. Saffari, B. Vanderborght y J. Famaey, «EA-MAOSS: A Digital-Twin-Enabled Hybrid Multi-Agent Framework for Energy-Safe Task Scheduling in UAV Swarms», *IEEE Internet of Things Journal*, 2026. DOI: [10.1109/JIOT.2026.3757578](https://doi.org/10.1109/JIOT.2026.3757578)

```bibtex
@article{mokhtari2026eamaoss,
  title   = {{EA-MAOSS}: A Digital-Twin-Enabled Hybrid Multi-Agent Framework for Energy-Safe Task Scheduling in {UAV} Swarms},
  author  = {Mokhtari, Mohmmadsadegh and Saffari, Mohsen and Vanderborght, Bram and Famaey, Jeroen},
  journal = {IEEE Internet of Things Journal},
  year    = {2026},
  doi     = {10.1109/JIOT.2026.3757578}
}
```

Este repositorio es una demo divulgativa independiente; no está afiliado a los autores del artículo.

## Licencias

- **Código:** [MIT](LICENSE).
- **Cómic** (`docs/comic.jpg`): ilustración creada con NotebookLM a partir del artículo; se comparte bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es). Puedes usarla citando este repositorio.
- **Modelo 3D del dron:** [sjtu_drone](https://github.com/NovoG93/sjtu_drone), licencia GPL-3.0. **No se incluye** en este repositorio: el `Dockerfile` lo descarga al construir la imagen.

---

Hecho por **El Creador** · [thecreatorcampus.ai](https://thecreatorcampus.ai). Si te sirve, deja una ⭐ y compártelo.
