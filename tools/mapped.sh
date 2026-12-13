#!/bin/sh
# Functional cell-level test. TT's post-route workflow is separate.
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
pdk=https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell
fetch() {
    test -s "build/$1" || curl -fsSL "$pdk/$2" -o "build/$1"
}
fetch typ.lib lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib
fetch stdcell.v verilog/sg13cmos5l_stdcell.v
fetch udp.v verilog/sg13cmos5l_udp.v
yosys -ql build/map.log tools/map.ys
grep 'Chip area' build/map.log
cat build/udp.v build/stdcell.v build/mapped.v > build/all.v
cp build/all.v test/local_mapped.v
trap 'rm -f test/local_mapped.v' EXIT
tools/test.sh SIM_BUILD=sim_build/mapped PROJECT_SOURCES=../test/local_mapped.v "COMPILE_ARGS=-DFUNCTIONAL -DSIM" "$@"
