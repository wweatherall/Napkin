#!/bin/bash
# strips.sh <folder motion.sh filled> <out>: a strip of each motion at 0, 40, 80, 140, 200 ms, and GIFs (ImageMagick)
set -e
in="$1"; out="$2"; mkdir -p "$out"; work="$(mktemp -d)"
for n in hover next-board select pull cut; do
  for t in 000 040 080 140 200; do
    magick "$in/$n-$t.png" -crop 900x700+220+180 +repage -resize 480x -gravity NorthWest -fill '#444' -pointsize 16 -annotate +8+8 "$n  $((10#$t)) ms" "$work/$n-$t.png" &
  done; wait
  magick "$work/$n"-*.png +append -quality 88 "$out/$n.jpg"
done
for speed in "motion 2 50" "motion-slow 10 80"; do      # hundredths of a second a 20 ms picture is shown, and the hold
  set -- $speed; args=()
  for n in hover select pull cut; do
    for t in 000 020 040 060 080 100 120 140 160 180 200; do args+=(-delay "$2" "$in/$n-$t.png"); done
    args+=(-delay "$3" "$in/$n-240.png")
  done
  magick "${args[@]}" -crop 900x700+220+180 +repage -resize 600x -colors 96 -layers Optimize -loop 0 "$out/$1.gif"
done
magick "$in/hover-and-selected.png" -quality 88 "$out/hover-and-selected.jpg"
magick "$in/pull-240.png" "$in/pull-let-go.png" -crop 900x500+220+390 +repage +append -quality 88 "$out/pull-let-go.jpg"
