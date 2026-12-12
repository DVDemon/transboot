#!/bin/bash
# Медиа-слой: глубина (astra_camera) + публикация RGB/глубины в MediaMTX по RTSP.
set -e

source /opt/ros/melodic/setup.bash
source /home/jetson/software/transbot_library/devel/setup.bash --extend
source /home/jetson/transbot_ws/devel/setup.bash --extend
source /home/jetson/src/ros/ws/install/setup.bash --extend

export ROS_MASTER_URI="${ROS_MASTER_URI:-http://127.0.0.1:11311}"
export ROS_IP="${ROS_IP:-127.0.0.1}"
export ROS_HOME=/home/jetson/.ros

for _ in $(seq 1 150); do
    if nodes=$(rosnode list 2>/dev/null) && [ -n "$nodes" ]; then
        break
    fi
    sleep 2
done

exec roslaunch transbot_media media.launch
