# Demo «¿Cuándo debe recargar un dron?» — ROS 2 Humble + Gazebo Classic 11
FROM osrf/ros:humble-desktop-full

RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-humble-gazebo-ros-pkgs git \
    && rm -rf /var/lib/apt/lists/*

# Modelo 3D del dron: sjtu_drone (licencia GPL-3, https://github.com/NovoG93/sjtu_drone).
# Se descarga al construir la imagen: no se incluye en este repositorio.
RUN git clone https://github.com/NovoG93/sjtu_drone.git /tmp/sjtu \
    && git -C /tmp/sjtu checkout 3f8627ebddf390fd35ffb84b8654b62e0b66fca2 \
    && mkdir -p /opt/modelos && cp -r /tmp/sjtu/sjtu_drone_description/models/sjtu_drone /opt/modelos/ \
    && cp /tmp/sjtu/LICENSE /opt/modelos/sjtu_drone/LICENSE \
    && rm -rf /tmp/sjtu

COPY mundo /opt/demo/mundo
COPY mision.py arrancar.sh /opt/demo/
RUN python3 /opt/demo/mundo/generar_mundo.py && chmod +x /opt/demo/arrancar.sh

ENV GAZEBO_MODEL_PATH=/opt/modelos
WORKDIR /opt/demo
CMD ["/opt/demo/arrancar.sh"]
