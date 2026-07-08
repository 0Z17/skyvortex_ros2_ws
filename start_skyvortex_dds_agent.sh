#!/usr/bin/env bash
set -eo pipefail

unset CONDA_PREFIX CONDA_DEFAULT_ENV CONDA_PROMPT_MODIFIER PYTHONPATH PYTHONHOME
unset ISAAC_PATH CARB_APP_PATH EXP_PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_AGENT="${MICRO_XRCE_AGENT:-$(cd "${SCRIPT_DIR}/.." && pwd)/Micro-XRCE-DDS-Agent/build/MicroXRCEAgent}"

if [[ -x "${LOCAL_AGENT}" ]]; then
  exec "${LOCAL_AGENT}" udp4 -p 8888 "$@"
fi

if command -v MicroXRCEAgent >/dev/null 2>&1; then
  exec MicroXRCEAgent udp4 -p 8888 "$@"
fi

echo "ERROR: MicroXRCEAgent not found."
echo "Expected local build at: ${LOCAL_AGENT}"
echo "Or install it globally and ensure MicroXRCEAgent is on PATH."
exit 1
