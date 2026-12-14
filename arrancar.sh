#!/bin/bash
# Abre Gazebo con el almacén y el dron (dentro del contenedor)
source /opt/ros/humble/setup.bash
source /usr/share/gazebo/setup.sh
export GAZEBO_MODEL_PATH=/opt/modelos:$GAZEBO_MODEL_PATH
exec ros2 launch gazebo_ros gazebo.launch.py world:=/opt/demo/mundo/almacen_drones.world gui:=${GUI:-true}
