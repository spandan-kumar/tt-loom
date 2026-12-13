#!/bin/sh
# GNU Make splits paths on spaces. Stage only simulation sources in that case.
set -eu
cd "$(dirname "$0")/.."
case "$PWD" in
    *" "*)
        root=$PWD
        work=$(mktemp -d /tmp/loom.XXXXXXXX)
        trap 'rm -rf "$work"' EXIT
        mkdir "$work/test"
        cp -R src tools examples "$work/"
        cp test/*.py test/*.v test/Makefile "$work/test/"
        cp -R .venv "$work/"
        cd "$work"
        printf '#!/bin/sh\nexec "%s" -m cocotb_tools.config "$@"\n' "$work/.venv/bin/python" > .venv/bin/cocotb-config.tmp
        mv .venv/bin/cocotb-config.tmp .venv/bin/cocotb-config
        chmod +x .venv/bin/cocotb-config
        ;;
esac
export PATH="$PWD/.venv/bin:$PATH"
cd test
status=0
make "$@" || status=$?
if test -n "${work:-}"; then
    if test -d output; then mkdir -p "$root/test/output"; cp output/*.json "$root/test/output/"; fi
    for file in results.xml tb.fst; do
        if test -f "$file"; then cp "$file" "$root/test/"; fi
    done
fi
exit "$status"
