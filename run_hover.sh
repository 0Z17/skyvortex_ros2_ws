#!/usr/bin/env bash
set -eo pipefail

unset CONDA_PREFIX CONDA_DEFAULT_ENV PYTHONPATH
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

WS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${WS_ROOT}"
export ROS_LOG_DIR="${WS_ROOT}/log/ros"
mkdir -p "${ROS_LOG_DIR}"
source /opt/ros/jazzy/setup.bash
source install/local_setup.bash

exec ros2 run skyvortex_test ros2_offboard_hover "$@"
