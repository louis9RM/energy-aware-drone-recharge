#!/usr/bin/env python3
"""
Genera almacen_drones.world:  python3 mundo/generar_mundo.py

Almacén de 16 x 6 m (x de -2 a 14, y de -3 a 3) con un pasillo central entre dos filas de
estanterías. Base de carga al principio del pasillo, en (-1.2, 0). En cada estantería, una
etiqueta gris en la cara que da al pasillo: es un punto de inventario que el dron debe escanear.
Las posiciones (BASE, PUNTOS) las importa también mision.py, para que mundo y misión coincidan.
"""
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = (-1.2, 0.0)
X_ESTANTERIAS = (1.6, 3.8, 6.0, 8.2, 10.4)
Y_ESTANTERIA = 1.35          # centro de cada fila (norte +, sur -); la cara del pasillo está en ±1.10
ALTO_ETIQUETA = 1.3
# Puntos de inventario en zigzag, de cerca a lejos: 1 = norte de la 1.ª estantería, 2 = sur de la 1.ª...
PUNTOS = [(x, lado * 1.08, ALTO_ETIQUETA) for x in X_ESTANTERIAS for lado in (1, -1)]

CABECERA = """<?xml version="1.0"?>
<sdf version="1.6">
  <world name="almacen_drones">
    <scene>
      <shadows>false</shadows>
      <ambient>0.6 0.6 0.6 1</ambient>
      <background>0.75 0.8 0.9 1</background>
      <grid>false</grid>
    </scene>
    <gui>
      <camera name="user_camera">
        <pose>1.0 -11.5 16.0 0 0.92 1.13</pose>
      </camera>
    </gui>
    <!-- /set_entity_state: la misión mueve el dron; /spawn_entity y /delete_entity los carga gazebo_ros -->
    <plugin name="estado" filename="libgazebo_ros_state.so">
      <ros><namespace>/</namespace></ros>
      <update_rate>1.0</update_rate>
    </plugin>
    <physics type="ode">
      <real_time_update_rate>1000</real_time_update_rate>
      <max_step_size>0.001</max_step_size>
    </physics>
    <light name="sol" type="directional">
      <cast_shadows>false</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.85 0.85 0.85 1</diffuse>
      <specular>0.1 0.1 0.1 1</specular>
      <direction>-0.3 0.2 -1</direction>
    </light>
    <model name="suelo">
      <static>true</static>
      <link name="link">
        <collision name="c"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry></collision>
        <visual name="v"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry>
          <material><ambient>0.55 0.55 0.55 1</ambient><diffuse>0.55 0.55 0.55 1</diffuse></material></visual>
      </link>
    </model>
"""
PIE = """  </world>
</sdf>
"""

DRON = """    <model name="dron">
      <pose>{x:.2f} {y:.2f} 0.25 0 0 0</pose>
      <link name="link">
        <gravity>false</gravity>
        <inertial><mass>1.0</mass></inertial>
        <visual name="v">
          <geometry><mesh><uri>model://sjtu_drone/quadrotor_4.dae</uri><scale>2.2 2.2 2.2</scale></mesh></geometry>
        </visual>
      </link>
    </model>
"""


def caja(nombre, x, y, lx, ly, alto, color, z0=0.0, colision=True):
    geo = '<box><size>%.3f %.3f %.3f</size></box>' % (lx, ly, alto)
    col = '<collision name="c"><geometry>%s</geometry></collision>' % geo if colision else ''
    return """    <model name="{n}">
      <static>true</static>
      <pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose>
      <link name="link">
        {col}
        <visual name="v"><geometry>{g}</geometry><material><ambient>{c}</ambient><diffuse>{c}</diffuse></material></visual>
      </link>
    </model>
""".format(n=nombre, x=x, y=y, z=z0 + alto / 2, g=geo, c=color, col=col)


def etiqueta(nombre, x, y, color):
    """Etiqueta de inventario en la cara de la estantería (gris = pendiente, verde = escaneada)."""
    return caja(nombre, x, y, 0.4, 0.03, 0.3, color, z0=ALTO_ETIQUETA - 0.15, colision=False)


def estanteria(nombre, x, y):
    piezas = [caja(nombre, x, y, 2.0, 0.5, 1.8, '0.25 0.35 0.6 1')]
    for i, xb in enumerate((-0.6, 0.0, 0.6)):
        for j, z in enumerate((0.45, 1.05)):
            piezas.append(caja('%s_bulto_%d_%d' % (nombre, i, j), x + xb, y, 0.45, 0.4, 0.35,
                               '0.72 0.55 0.33 1', z0=z, colision=False))
    return ''.join(piezas)


def mundo():
    p = [CABECERA]
    gris = '0.82 0.82 0.82 1'
    p.append(caja('pared_norte', 6.0, 3.05, 16.2, 0.1, 1.2, '0.85 0.85 0.8 1'))
    p.append(caja('pared_sur', 6.0, -3.05, 16.2, 0.1, 1.2, '0.85 0.85 0.8 1'))
    p.append(caja('pared_oeste', -2.05, 0.0, 0.1, 6.0, 1.2, '0.85 0.85 0.8 1'))
    p.append(caja('pared_este', 14.05, 0.0, 0.1, 6.0, 1.2, '0.85 0.85 0.8 1'))
    for i, x in enumerate(X_ESTANTERIAS):
        p.append(estanteria('estanteria_n%d' % i, x, Y_ESTANTERIA))
        p.append(estanteria('estanteria_s%d' % i, x, -Y_ESTANTERIA))
    for k, (x, y, _) in enumerate(PUNTOS, 1):
        # la etiqueta se pega a la cara de la estantería que da al pasillo
        p.append(etiqueta('etiqueta_%d' % k, x, (1.10 if y > 0 else -1.10) - (0.016 if y > 0 else -0.016), gris))
        # y una marca encima de la estantería, para verla desde la cámara (gris = pendiente)
        p.append(caja('marca_%d' % k, x, 1.35 if y > 0 else -1.35, 1.6, 0.42, 0.02, gris, z0=1.8, colision=False))
    p.append(caja('franja_n', 6.0, 1.05, 12.0, 0.06, 0.002, '0.95 0.8 0.1 1', colision=False))
    p.append(caja('franja_s', 6.0, -1.05, 12.0, 0.06, 0.002, '0.95 0.8 0.1 1', colision=False))
    # Base de carga: plataforma azul con marco amarillo
    p.append(caja('base_marco', BASE[0], BASE[1], 1.0, 1.0, 0.04, '0.95 0.8 0.1 1', colision=False))
    p.append(caja('base_carga', BASE[0], BASE[1], 0.8, 0.8, 0.08, '0.1 0.3 0.8 1', colision=False))
    p.append(DRON.format(x=BASE[0], y=BASE[1]))
    p.append(PIE)
    return ''.join(p)


if __name__ == '__main__':
    with open(os.path.join(AQUI, 'almacen_drones.world'), 'w') as f:
        f.write(mundo())
    print('almacen_drones.world generado')
