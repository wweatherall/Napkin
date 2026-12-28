Checks which centre line Revolve takes at a corner. Findings in these pictures and the H850 response.

Run from the checkout on 66060093 for before.png, then on H850 for after.png and chosen.png.
Use a fresh drive window each time with the default camera, layout and settings.

    D=probes/builds/drive/drive.py
    python3 "$D" start 1100x760
    python3 "$D" do "click 497 529" "click 563 397" "click 453 24" "move 521 441"
    python3 "$D" do "click 521 441" "click 497 529" "move 566 390"

Compare picture 0002. The rectangle's corner used to take a whole edge and put up a solid
with “New board”. The line now follows the pointer and the tip asks for its other end.
On H850 continue with the following steps to choose the side, see picture 0004 and confirm.

    python3 "$D" do "click 566 390" "move 480 453"
    python3 "$D" do "click 480 453" "move 755 469"
    python3 "$D" do "key Enter"

Finish each run with `python3 "$D" stop`.
