#!/bin/bash
# Запуск rosbridge только на localhost.
# Наружу торчит единственный API backend'а с авторизацией (см. docs/architecture.md, D6).
set -e

source /opt/ros/melodic/setup.bash
# штатные воркспейсы: нужны для transbot_msgs и остальных пакетов Yahboom
source /home/jetson/software/transbot_library/devel/setup.bash --extend
source /home/jetson/transbot_ws/devel/setup.bash --extend

export ROS_MASTER_URI="${ROS_MASTER_URI:-http://127.0.0.1:11311}"
export ROS_IP="${ROS_IP:-127.0.0.1}"
export ROS_HOME=/home/jetson/.ros

for _ in $(seq 1 150); do
    if nodes=$(rosnode list 2>/dev/null) && [ -n "$nodes" ]; then
        break
    fi
    sleep 2
done

exec roslaunch rosbridge_server rosbridge_websocket.launch \
    address:=127.0.0.1 \
    port:=9090
