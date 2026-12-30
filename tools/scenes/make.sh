#!/usr/bin/env bash
# Makes the pictures of the game again, from the measured terrain up.
#
#   PYTHON=/path/to/python tools/scenes/make.sh WORK [lake meadow sunset]
#
# PYTHON is a Python 3.13 that has bpy and the other packages listed in the README.
# WORK is a folder for everything in between. What is already there is used again,
# so to make one thing anew, delete its file in WORK first.
set -euo pipefail

if [ $# -eq 0 ]; then
  echo "Usage: PYTHON=/path/to/python $0 WORK [lake meadow sunset]" >&2
  exit 1
fi

here=$(cd "$(dirname "$0")" && pwd)
python=${PYTHON:-python3}
mkdir -p "$1"
work=$(cd "$1" && pwd)
shift
scenes=("$@")
[ $# -gt 0 ] || scenes=(lake meadow sunset)

export SCENE_CACHE="$work/cache"
mkdir -p "$work"/{cache,flowers,trees,lake,meadow,sunset}

# make FILE SCRIPT ARGUMENTS...   runs the script unless FILE, the last thing it writes, is there
make() {
  if compgen -G "$work/$1" > /dev/null; then return; fi
  echo "$(date +%H:%M) ${2%.py} ${3#"$work"/}"
  "$python" "$here/$2" "${@:3}" > "$work/last.log" 2>&1 || { tail -30 "$work/last.log" >&2; exit 1; }
}

make trees/larch-25.png trees.py "$work/trees"
for scene in "${scenes[@]}"; do
  case $scene in
    lake)
      make lake/terrain.npz lake_terrain.py "$work/lake/terrain.npz"
      make lake/village.json lake_village.py "$work/lake"
      make 'lake/boat-*.exr' lake_boat.py "$work/lake"
      ;;
    meadow)
      make meadow/terrain.npz meadow_terrain.py "$work/meadow/terrain.npz"
      make meadow/field.json meadow_field.py "$work/meadow"
      make meadow/car.exr cablecar.py "$work/meadow"
      make flowers/alpenrose-1.exr flowers.py "$work/flowers"
      ;;
    sunset)
      make sunset/fog.npz sunset_terrain.py "$work/sunset/terrain.npz"
      make sunset/village.json sunset_village.py "$work/sunset"
      ;;
  esac
done

echo "$(date +%H:%M) painting: ${scenes[*]}"
"$python" "$here/export.py" "$work" "${scenes[@]}"
