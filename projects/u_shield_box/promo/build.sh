#!/bin/sh
# Build a standalone LightPage directory after Blender and Bambu Studio exports.
set -eu
script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
project=$(dirname "$script_dir")
dist="$project/output/promo"
blender=${BLENDER_BIN:-/Applications/Blender.app/Contents/MacOS/Blender}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$dist/assets"
"$blender" -b --factory-startup "$project/output/u_shield_box.blend" \
    -t 4 --python-exit-code 1 --python "$script_dir/export_assets.py"
npm install --silent --no-audit --no-fund --prefix "$tmp" three@0.169.0 fflate@0.8.2 esbuild@0.25.12
cp "$script_dir/viewer.js" "$tmp/viewer.js"
"$tmp/node_modules/.bin/esbuild" "$tmp/viewer.js" --bundle --format=esm --minify \
    --legal-comments=eof --outfile="$dist/assets/viewer.js"
for file in index.html style.css Agent.md favicon.png; do
    cp "$script_dir/$file" "$dist/$file"
done
printf '%s\n' "$dist"
