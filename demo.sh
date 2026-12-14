#!/bin/bash
# Demo «¿Cuándo debe recargar un dron?»
#   ./demo.sh            construye la imagen (la 1.ª vez), abre Gazebo y una terminal para la misión
#   ./demo.sh cerrar     cierra todo
set -e
cd "$(dirname "$(readlink -f "$0")")"
IMAGEN=dron-recarga
NOMBRE=dron-recarga

docker rm -f $NOMBRE >/dev/null 2>&1 || true
[ "$1" = cerrar ] && { echo "Demo cerrada."; exit 0; }

docker image inspect $IMAGEN >/dev/null 2>&1 || docker build -t $IMAGEN .

# Con tarjeta NVIDIA (y nvidia-container-toolkit) Gazebo va más fluido; sin ella también funciona
GPU=()
docker info 2>/dev/null | grep -q nvidia && GPU=(--runtime nvidia -e NVIDIA_VISIBLE_DEVICES=all -e NVIDIA_DRIVER_CAPABILITIES=all)

xhost +local:docker >/dev/null 2>&1 || true
docker run -d --name $NOMBRE "${GPU[@]}" -e DISPLAY="$DISPLAY" -v /tmp/.X11-unix:/tmp/.X11-unix \
    -e ROS_LOCALHOST_ONLY=1 $IMAGEN >/dev/null
echo "Abriendo Gazebo..."

AYUDA='source /opt/ros/humble/setup.bash; clear
echo "Misión de inventario con dron. Escribe una de estas dos órdenes:"
echo
echo "   python3 mision.py tradicional     (recarga cuando la batería baja del 10 %)"
echo "   python3 mision.py inteligente     (recarga cuando lo que viene ya no le alcanza)"
echo'
if command -v gnome-terminal >/dev/null; then
    sleep 8
    gnome-terminal --title "Misión del dron" --geometry 130x40 -- \
        docker exec -it $NOMBRE bash -c "$AYUDA; exec bash"
else
    echo "Abre otra terminal y escribe:  docker exec -it $NOMBRE bash"
fi
