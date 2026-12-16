#!/bin/bash
# Use an unused bundle ID: cfprefsd can return the real Godot preference even with HOME redirected.
set -eu
mkdir -p scratch
dir=$(mktemp -d "$PWD/scratch/restore.XXXXXX")
app="$dir/Godot.app"
id="org.napkin.restore.$(uuidgen)"
cp -cR /Applications/Godot.app "$app"
plutil -replace CFBundleIdentifier -string "$id" "$app/Contents/Info.plist"
codesign --force -s - "$app"
export HOME="$dir" CFFIXED_USER_HOME="$dir"
for mode in before after; do
  export TMPDIR="$dir/$mode"
  mkdir "$TMPDIR"
  runner=$(sed 's|^GD=.*|GD="$HOME/Godot.app/Contents/MacOS/Godot"|' tools/quicktest.sh)
  if [ "$mode" = before ]; then runner=${runner// -ApplePersistenceIgnoreState YES/}; fi
  # $0 keeps quicktest's project-root lookup. Run after the regular parse check.
  bash -c "$runner" tools/quicktest.sh --section registry --viewport-only
  echo "$mode ($id)"
  grep -h 'ApplePersistenceIgnoreState' "$TMPDIR"/napkin-quick.*/vp1.log || true
  if defaults read "$id" ApplePersistenceIgnoreState 2>/dev/null; then
    echo "unexpected persisted preference" >&2
    exit 1
  fi
done
