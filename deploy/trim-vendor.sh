#!/bin/bash
# Гасит неиспользуемые узлы штатного стека: патруль и демо-зрения opencv.
# Они не нужны нашему приложению, но занимают CPU.
set -e
source /opt/ros/melodic/setup.bash
export ROS_MASTER_URI="${ROS_MASTER_URI:-http://127.0.0.1:11311}"
export ROS_IP="${ROS_IP:-127.0.0.1}"
export ROS_HOME=/home/jetson/.ros

# ждём штатный стек
for _ in $(seq 1 150); do
    if nodes=$(rosnode list 2>/dev/null) && [ -n "$nodes" ]; then
        break
    fi
    sleep 2
done

for node in /TransbotPatrol /edge_detection /contour_moments; do
    if rosnode list 2>/dev/null | grep -qx "$node"; then
        rosnode kill "$node" >/dev/null 2>&1 && echo "остановлен $node"
    fi
done
