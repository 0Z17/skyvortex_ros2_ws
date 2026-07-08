#!/usr/bin/env bash
set -eo pipefail

WS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

unset CONDA_PREFIX CONDA_DEFAULT_ENV CONDA_PROMPT_MODIFIER PYTHONPATH PYTHONHOME
unset ISAAC_PATH CARB_APP_PATH EXP_PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

cd "${WS_ROOT}"

export ROS_LOG_DIR="${WS_ROOT}/log/ros"
mkdir -p "${ROS_LOG_DIR}"

source /opt/ros/jazzy/setup.bash
source "${WS_ROOT}/install/local_setup.bash"

exec ros2 run skyvortex_test px4_position_plot_bridge "$@"
