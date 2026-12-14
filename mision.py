#!/usr/bin/env python3
"""
Misión de inventario con un dron en el almacén: ¿cuándo debe volver a recargar?

    python3 mision.py tradicional     vuelve a recargar cuando la batería baja del 10 % (umbral fijo)
    python3 mision.py inteligente     antes de cada punto se pregunta «¿me alcanza para hacerlo Y volver?»
    python3 mision.py inteligente --seco    sin Gazebo: sólo los cálculos (para probar)

Idea tomada de EA-MAOSS (Mokhtari et al., IEEE Internet of Things Journal, 2026,
DOI 10.1109/JIOT.2026.3757578): un umbral de recarga que depende de la tarea que viene
(«schedulability»: hay energía para hacerla y aún llegar a la base) en lugar de un porcentaje fijo,
y un gemelo digital de la batería que predice el gasto antes de cada vuelo.
Aquí la regla está programada; en el artículo, un agente la aprende con aprendizaje por refuerzo.
"""
import argparse
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mundo'))
from generar_mundo import BASE, PUNTOS  # noqa: E402

# ---------------------------------------------------------------- parámetros de la demo
# La batería se gasta mucho más rápido que en la realidad para que cada prueba dure unos 2 minutos.
GASTO_POR_METRO = 3.0      # % de batería por metro volado
GASTO_ESCANEO = 4.0        # % por escanear una etiqueta
RUIDO = 0.04               # el gasto real se desvía hasta un ±4 % de lo que predice el gemelo digital
UMBRAL_FIJO = 10.0         # forma tradicional: con esto o menos, vuelve a casa
MARGEN = 5.0               # forma inteligente: colchón de seguridad sobre la predicción
VELOCIDAD = 1.2            # m/s
SEGUNDOS_ESCANEO = 1.5
CARGA_POR_SEGUNDO = 6.0    # % por segundo en la base
ALTURA = 1.3               # altura de vuelo (la de las etiquetas)
Y_VUELO = 0.55             # el dron escanea desde el pasillo, a 0,55 m del centro
FPS = 30

POS_BASE = (BASE[0], BASE[1], 0.25)
SOBRE_BASE = (BASE[0], BASE[1], ALTURA)
OBJETIVOS = [(x, Y_VUELO if y > 0 else -Y_VUELO, ALTURA) for x, y, _ in PUNTOS]

# ---------------------------------------------------------------- pantalla
R, V, A, G, N, B = '\033[31m', '\033[32m', '\033[33m', '\033[90m', '\033[0m', '\033[1m'


def barra(b):
    llenos = max(0, min(20, int(round(b / 5))))
    color = V if b > 40 else (A if b > UMBRAL_FIJO else R)
    return '%s%s%s%s %5.1f %%' % (color, '█' * llenos, G + '░' * (20 - llenos), N, max(b, 0))


def distancia(p, q):
    return math.dist(p, q)


class GemeloDigital:
    """Modelo de energía del dron: predice cuánto gastará un vuelo antes de hacerlo.
    (En el artículo se entrena con datos reales de vuelo de un DJI Matrice 100; aquí es un modelo lineal.)"""

    def vuelo(self, p, q):
        return GASTO_POR_METRO * distancia(p, q)

    def tarea(self, desde, punto):
        """Ir al punto, escanearlo y volver a la base."""
        return self.vuelo(desde, punto) + GASTO_ESCANEO + self.vuelo(punto, SOBRE_BASE) + self.vuelo(SOBRE_BASE, POS_BASE)


# ---------------------------------------------------------------- Gazebo (o nada, con --seco)
class Gazebo:
    def __init__(self):
        import rclpy
        from gazebo_msgs.srv import DeleteEntity, SetEntityState, SpawnEntity
        self.rclpy = rclpy
        rclpy.init()
        self.nodo = rclpy.create_node('mision_dron')
        self.estado = self.nodo.create_client(SetEntityState, '/set_entity_state')
        self.crear = self.nodo.create_client(SpawnEntity, '/spawn_entity')
        self.borrar = self.nodo.create_client(DeleteEntity, '/delete_entity')
        self.T = (SetEntityState, SpawnEntity, DeleteEntity)
        for c in (self.estado, self.crear, self.borrar):
            if not c.wait_for_service(timeout_sec=20):
                sys.exit('No encuentro Gazebo (%s). ¿Está abierta la simulación?' % c.srv_name)

    def _esperar(self, futuro):
        self.rclpy.spin_until_future_complete(self.nodo, futuro, timeout_sec=5)

    def poner(self, pos, yaw=0.0, alabeo=0.0):
        req = self.T[0].Request()
        req.state.name = 'dron'
        req.state.pose.position.x, req.state.pose.position.y, req.state.pose.position.z = pos
        cr, sr, cy, sy = math.cos(alabeo / 2), math.sin(alabeo / 2), math.cos(yaw / 2), math.sin(yaw / 2)
        q = req.state.pose.orientation
        q.w, q.x, q.y, q.z = cr * cy, sr * cy, cr * sy, -sr * sy
        req.state.reference_frame = 'world'
        self.estado.call_async(req)
        self.rclpy.spin_once(self.nodo, timeout_sec=0)

    def marcar(self, k):
        """Etiqueta k escaneada: aparece una etiqueta verde encima de la gris."""
        x, y, z = PUNTOS[k - 1]
        y = (1.10 - 0.035) if y > 0 else (-1.10 + 0.035)
        req = self.T[1].Request()
        req.name = 'escaneada_%d' % k
        verde = ('<material><ambient>0.1 0.85 0.2 1</ambient><diffuse>0.1 0.85 0.2 1</diffuse>'
                 '<emissive>0 0.4 0 1</emissive></material>')
        arriba = 1.35 - abs(y)                 # de la cara de la estantería a su centro, para la marca de arriba
        req.xml = ('<sdf version="1.6"><model name="escaneada_%d"><static>true</static><pose>%.3f %.3f %.3f 0 0 0</pose>'
                   '<link name="l"><visual name="cara"><geometry><box><size>0.42 0.03 0.32</size></box></geometry>%s</visual>'
                   '<visual name="arriba"><pose>0 %.3f %.3f 0 0 0</pose><geometry><box><size>1.62 0.44 0.03</size></box></geometry>%s</visual>'
                   '</link></model></sdf>') % (k, x, y, z, verde, arriba if y > 0 else -arriba, 1.82 - z, verde)
        self._esperar(self.crear.call_async(req))

    def reiniciar(self):
        for k in range(1, len(PUNTOS) + 1):
            req = self.T[2].Request()
            req.name = 'escaneada_%d' % k
            self._esperar(self.borrar.call_async(req))
        self.poner(POS_BASE)


class SinGazebo:
    def poner(self, pos, yaw=0.0, alabeo=0.0):
        pass

    def marcar(self, k):
        pass

    def reiniciar(self):
        pass


# ---------------------------------------------------------------- la misión
class Mision:
    def __init__(self, modo, sim, seco):
        self.modo, self.sim, self.seco = modo, sim, seco
        self.gemelo = GemeloDigital()
        self.bateria = 100.0
        self.pos = POS_BASE
        self.reloj = 0.0               # tiempo de misión (s)
        self.escaneados = 0
        self.recargas = 0
        self.caido = False
        self.azar = random.Random(7)   # mismo «viento» en las dos pruebas

    # ---- registro
    def decir(self, texto):
        print('\r\033[K%s[%5.1f s]%s %s' % (G, self.reloj, N, texto))

    def linea_estado(self, accion):
        if self.seco:
            return
        sys.stdout.write('\r\033[K  %s  %s  %s' % (barra(self.bateria), G + accion + N, ''))
        sys.stdout.flush()

    # ---- movimiento
    def volar(self, destino, accion, vigilar_umbral=False):
        """Vuela en línea recta. Devuelve 'ok', 'umbral' (cruzó el 10 % y debe abortar) o 'caido'."""
        origen = self.pos
        d = distancia(origen, destino)
        if d < 1e-3:
            return 'ok'
        factor = 1 + self.azar.uniform(-RUIDO, RUIDO)          # gasto real = predicción ± ruido
        pasos = max(1, int(d / VELOCIDAD * FPS))
        yaw = math.atan2(destino[1] - origen[1], destino[0] - origen[0]) if math.hypot(
            destino[0] - origen[0], destino[1] - origen[1]) > 0.05 else None
        self.yaw = yaw if yaw is not None else getattr(self, 'yaw', 0.0)
        for i in range(1, pasos + 1):
            f = i / pasos
            self.pos = tuple(o + (t - o) * f for o, t in zip(origen, destino))
            self.bateria -= GASTO_POR_METRO * (d / pasos) * factor
            self.reloj += 1 / FPS
            self.sim.poner(self.pos, self.yaw)
            if i % 3 == 0:
                self.linea_estado(accion)
            if not self.seco:
                time.sleep(1 / FPS)
            if self.bateria <= 0:
                self.caer()
                return 'caido'
            if vigilar_umbral and self.bateria <= UMBRAL_FIJO:
                return 'umbral'
        return 'ok'

    def caer(self):
        self.caido, self.bateria = True, 0.0
        x, y, z = self.pos
        pasos = int(0.8 * FPS)
        for i in range(1, pasos + 1):
            f = i / pasos
            self.sim.poner((x, y, z + (0.12 - z) * f * f), self.yaw, alabeo=1.2 * f)
            if not self.seco:
                time.sleep(1 / FPS)
        self.decir('%s%s💥 SIN BATERÍA: el dron cae a %.1f m de la base%s' % (R, B, distancia(self.pos, POS_BASE), N))

    def volver_y_recargar(self, motivo, hasta):
        self.decir('%s↩ VUELVE A LA BASE%s: %s' % (A + B, N, motivo))
        for destino, accion in ((SOBRE_BASE, 'volviendo a la base'), (POS_BASE, 'aterrizando')):
            if self.volar(destino, accion) == 'caido':
                return False
        self.recargas += 1
        hasta = min(100.0, hasta)
        self.decir('🔋 En la base con %.1f %%. Recarga hasta %.0f %%' % (self.bateria, hasta))
        while self.bateria < hasta:
            self.bateria = min(hasta, self.bateria + CARGA_POR_SEGUNDO / FPS)
            self.reloj += 1 / FPS
            if int(self.reloj * FPS) % 3 == 0:
                self.linea_estado('recargando')
            if not self.seco:
                time.sleep(1 / FPS)
        self.decir('🔋 Carga lista: %.0f %%' % self.bateria)
        return True

    def despegar(self):
        return self.volar(SOBRE_BASE, 'despegando') != 'caido'

    def energia_para_terminar(self, desde_k):
        """Gemelo digital: energía para hacer los puntos desde_k..10 saliendo de la base y volver."""
        total, pos = 0.0, SOBRE_BASE
        for p in OBJETIVOS[desde_k - 1:]:
            total += self.gemelo.vuelo(pos, p) + GASTO_ESCANEO
            pos = p
        return self.gemelo.vuelo(POS_BASE, SOBRE_BASE) + total + self.gemelo.vuelo(pos, SOBRE_BASE) + \
            self.gemelo.vuelo(SOBRE_BASE, POS_BASE)

    # ---- las dos reglas de recarga
    def decidir(self, k):
        """¿Va al punto k o vuelve antes a recargar? Devuelve (va, motivo, carga_hasta)."""
        destino = OBJETIVOS[k - 1]
        if self.modo == 'tradicional':
            if self.bateria <= UMBRAL_FIJO:
                return False, 'batería ≤ %.0f %%' % UMBRAL_FIJO, 100
            self.decir('Punto %d: tengo %.1f %% > %.0f %% → %ssigo%s' % (k, self.bateria, UMBRAL_FIJO, V, N))
            return True, '', 0
        # inteligente: «¿me alcanza para hacerlo Y volver?» (schedulability del artículo)
        ir = self.gemelo.vuelo(self.pos, destino)
        volver = self.gemelo.vuelo(destino, SOBRE_BASE) + self.gemelo.vuelo(SOBRE_BASE, POS_BASE)
        necesito = ir + GASTO_ESCANEO + volver
        texto = ('Punto %d: el gemelo digital predice ir %.1f + escanear %.1f + volver %.1f = %.1f %% (+%.0f margen); tengo %.1f %%'
                 % (k, ir, GASTO_ESCANEO, volver, necesito, MARGEN, self.bateria))
        if self.bateria >= necesito + MARGEN:
            self.decir(texto + ' → %ssigo%s' % (V, N))
            return True, '', 0
        self.decir(texto + ' → %sno me alcanza%s' % (R + B, N))
        # carga sólo lo necesario para terminar lo que falta (umbral superior dinámico del artículo)
        return False, 'no me alcanza para el punto %d y volver' % k, self.energia_para_terminar(k) + MARGEN

    def ejecutar(self):
        titulo = {'tradicional': 'FORMA TRADICIONAL: recargar cuando la batería baja del 10 %',
                  'inteligente': 'FORMA DEL ARTÍCULO: recargar cuando lo que viene ya no me alcanza'}[self.modo]
        print('\n' + B + '═' * 100 + N)
        print(B + '  INVENTARIO CON DRON · ' + titulo + N)
        print(B + '═' * 100 + N)
        self.sim.reiniciar()
        if not self.despegar():
            return self.resumen()
        k = 1
        while k <= len(OBJETIVOS) and not self.caido:
            va, motivo, hasta = self.decidir(k)
            if not va:
                if not self.volver_y_recargar(motivo, hasta) or not self.despegar():
                    break
                continue
            r = self.volar(OBJETIVOS[k - 1], 'volando al punto %d' % k, vigilar_umbral=self.modo == 'tradicional')
            if r == 'caido':
                break
            if r == 'umbral':
                if not self.volver_y_recargar('la batería bajó del %.0f %% en pleno vuelo' % UMBRAL_FIJO, 100) \
                        or not self.despegar():
                    break
                continue
            # escanear
            gasto = GASTO_ESCANEO * (1 + self.azar.uniform(-RUIDO, RUIDO))
            pasos = int(SEGUNDOS_ESCANEO * FPS)
            for _ in range(pasos):
                self.bateria -= gasto / pasos
                self.reloj += 1 / FPS
                if not self.seco:
                    time.sleep(1 / FPS)
            if self.bateria <= 0:
                self.caer()
                break
            self.sim.marcar(k)
            self.escaneados += 1
            self.decir('%s✔ Punto %d escaneado%s  (%d/%d)  batería %.1f %%' % (V, k, N, self.escaneados, len(OBJETIVOS), self.bateria))
            k += 1
        if not self.caido:
            self.decir('Inventario terminado: vuelve a la base')
            for destino, accion in ((SOBRE_BASE, 'volviendo a la base'), (POS_BASE, 'aterrizando')):
                if self.volar(destino, accion, vigilar_umbral=False) == 'caido':
                    break
        return self.resumen()

    def resumen(self):
        ok = not self.caido and self.escaneados == len(OBJETIVOS)
        print('\r\033[K\n' + B + '─' * 100 + N)
        print('  %sRESULTADO (%s)%s' % (B, self.modo, N))
        print('   Inventario:  %d de %d puntos' % (self.escaneados, len(OBJETIVOS)))
        print('   Recargas:    %d' % self.recargas)
        print('   Tiempo:      %.1f s' % self.reloj)
        print('   Dron:        %s' % ((V + 'de vuelta en la base' + N) if not self.caido else (R + B + 'CAÍDO, perdido en el almacén' + N)))
        print('  %s%s%s' % (V + B if ok else R + B, '✔ MISIÓN CUMPLIDA' if ok else '✘ MISIÓN FALLIDA', N))
        print(B + '─' * 100 + N + '\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('modo', choices=['tradicional', 'inteligente'])
    ap.add_argument('--seco', action='store_true', help='sin Gazebo, sin esperas: sólo los cálculos')
    a = ap.parse_args()
    Mision(a.modo, SinGazebo() if a.seco else Gazebo(), a.seco).ejecutar()
