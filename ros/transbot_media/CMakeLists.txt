cmake_minimum_required(VERSION 3.0.2)
project(transbot_media)

find_package(catkin REQUIRED COMPONENTS rospy sensor_msgs)

catkin_package()

catkin_install_python(PROGRAMS
  scripts/media_service.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)
