#!/usr/bin/env bash
set -euo pipefail
source_folder=$(cd "$(dirname "$0")" && pwd)
blender=${BLENDER:-blender}
work=${1:-/tmp/contour-icon}
mkdir -p "$work"
"$blender" -b --python-exit-code 1 --python "$source_folder/scene.py" -- "$work" "${SIZE:-1024}" "${SAMPLES:-64}"
"$blender" -b --python-exit-code 1 --python "$source_folder/outline.py" -- "$work" "$source_folder/.."
