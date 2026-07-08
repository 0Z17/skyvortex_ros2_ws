#!/usr/bin/env bash
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PX4_ROOT="${PX4_ROOT:-$(cd "${SCRIPT_DIR}/.." && pwd)/PX4-fully-actuated-v1.15.2}"

unset CONDA_PREFIX CONDA_DEFAULT_ENV CONDA_PROMPT_MODIFIER PYTHONPATH PYTHONHOME
unset ISAAC_PATH CARB_APP_PATH EXP_PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

cd "${PX4_ROOT}"

export PX4_SIMULATOR=gz
export PX4_GZ_MODELS="${PX4_ROOT}/Tools/simulation/gz/models"
export PX4_GZ_WORLDS="${PX4_ROOT}/Tools/simulation/gz/worlds"
export GZ_SIM_RESOURCE_PATH="${GZ_SIM_RESOURCE_PATH:-}:${PX4_GZ_MODELS}:${PX4_GZ_WORLDS}"
export GZ_CONFIG_PATH="/usr/share/gz:${GZ_CONFIG_PATH:-}"

if [[ -f "${PX4_ROOT}/build/px4_sitl_default/rootfs/gz_env.sh" ]]; then
  source "${PX4_ROOT}/build/px4_sitl_default/rootfs/gz_env.sh"
fi

if ! command -v gz >/dev/null 2>&1; then
  echo "ERROR: gz command not found. Install Gazebo Sim first."
  exit 1
fi

if ! gz sim --versions >/dev/null 2>&1; then
  echo "ERROR: 'gz sim' is not available."
  echo "For ROS 2 Jazzy on Ubuntu 24.04, try: sudo apt install gz-harmonic"
  echo "For older PX4/Gazebo Garden setups, try: sudo apt install gz-garden"
  exit 1
fi

if [[ ! -d "${PX4_ROOT}" ]]; then
  echo "ERROR: PX4_ROOT does not exist: ${PX4_ROOT}"
  echo "Set it first, for example: export PX4_ROOT=/path/to/PX4-1.15"
  exit 1
fi

echo "PX4 root: ${PX4_ROOT}"
echo "GZ_SIM_RESOURCE_PATH=${GZ_SIM_RESOURCE_PATH}"
echo "Starting: make px4_sitl gz_skyvortex"

exec make px4_sitl gz_skyvortex "$@"
