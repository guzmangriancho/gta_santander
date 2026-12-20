#!/usr/bin/env bash
set -euo pipefail
EP=$(cd -- "$(dirname -- "$0")" && pwd)
GAME=${GAME:-$(cd "$EP/../../../.." && pwd)/game}
GODOT=${GODOT:-godot}
mode=${1:-todo}
mkdir -p "$EP/salida"
capture() {
    local stage=$1 shots=$2 width=$3 target=$4 span=${5:-}
    mkdir -p "$EP/salida/$target"
    "$GODOT" --path "$GAME" --resolution 160x240 --rendering-method gl_compatibility \
        --fixed-fps 24 --render-thread safe --disable-vsync --single-threaded-scene \
        --audio-driver Dummy --script res://scripts/filming/Native09.gd -- \
        "$EP/plan.json" "$EP/salida/$target" "$EP/native" "$width" 18 "$stage" "$shots" "$span"
}
case $mode in
    todo)
        capture flight subida1,subida2,bahia,bajada1,bajada2 1080 placas 0:0
        capture coast costa,torre,arco,proa,reliquias,llega,golpe,boca,entra_mar,rompe,cede,baliza,vuelta 1080 tomas ''
        ;;
    portada) capture coast cede 720 captura-portada 64:65 ;;
    prueba) capture coast "${2:-cede}" 360 pruebas "${3:-61:65}" ;;
    *) echo 'Uso: rodar.sh [todo|portada|prueba [plano] [desde:hasta]]' >&2; exit 2 ;;
esac
