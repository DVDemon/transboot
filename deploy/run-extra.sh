#!/bin/bash
# Запуск дополнительного ROS-слоя Transbot (TF лидара/камеры + watchdog).
# Используется systemd-юнитом transbot-extra.service.
set -e

source /opt/ros/melodic/setup.bash
# штатные воркспейсы: нужны для transbot_msgs и остальных пакетов Yahboom
source /home/jetson/software/transbot_library/devel/setup.bash --extend
source /home/jetson/transbot_ws/devel/setup.bash --extend
source /home/jetson/src/ros/ws/install/setup.bash --extend

export ROS_MASTER_URI="${ROS_MASTER_URI:-http://127.0.0.1:11311}"
export ROS_IP="${ROS_IP:-127.0.0.1}"
export ROS_HOME=/home/jetson/.ros

# Ждём, пока поднимется штатный стек: rosmaster стартует только после логина в GUI,
# а наш сервис systemd — сразу после сети.
for _ in $(seq 1 150); do
    if nodes=$(rosnode list 2>/dev/null) && [ -n "$nodes" ]; then
        break
    fi
    sleep 2
done

exec roslaunch transbot_extra extra.launch
