# H509: what Export > Render takes and how it looks, on the scenario bookcase

Findings (M1, 1920 x 1200, Cycles on the GPU): 64 samples with the denoiser takes 25-27 s, 128 takes 30 s, 48 takes 19 s;
8 s of CPU. The window's longest frame while Blender ran was 41 ms. `bookcase.jpg` is the render, `bookcase_window.jpg`
the window it was asked from: the corners land in the same places. Blender's first render ever on a Mac compiles its GPU
kernels, which Blender says may take a few minutes.

```sh
OUT=$PWD/scratch/render python3 tools/job.py run -- python3 tools/freecad_probe.py probes/H509-render/build_bookcase.py
# Blender alone, any view (--yaw --pitch --dist --target --size --samples --name):
OUT=$PWD/scratch/render python3 tools/job.py run -- python3 probes/H509-render/render_bookcase.py
# the real window, worker and Blender; the second render replaces the first:
python3 tools/job.py run -- /Applications/Godot.app/Contents/MacOS/Godot --path viewport --resolution 1280x800 \
  --script ../probes/H509-render/window.gd -- --test --out=$PWD/scratch/render
```
