#!/bin/bash
set -euo pipefail
revision=$(git rev-parse --verify HEAD)
for theme in dark light; do
    base="https://raw.githubusercontent.com/raushan2015/raushan2015"
    filename="${theme}_mode.svg"
    attr=src
    [[ $theme == light ]] || attr=srcset
    url="$base/$revision/$filename"
    pattern="$attr=\"($base/(main|[0-9a-f]{40})/)?${theme}_mode[.]svg([?]v=[0-9a-f]+)?\""
    grep -Eq "$pattern" README.md
    sed -Ei "s@$pattern@$attr=\"$url\"@" README.md
done
