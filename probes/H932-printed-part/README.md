Replays the Chamfer and Properties inputs from both H932 notes. Findings in H932's Result.

Copy replay.py into scratch and run it from the checkout with python3 scratch/replay.py. Pass the two feedback directories in time order if stored elsewhere. It temporarily adds one section to Properties and restores the file when done. It uses the recorded edge rather than screen pixels for the first pick and repeats the panel clicks at their recorded positions. The camera starts at the last recorded pose. The section prints the actual controls under the pointer for comparison with the screenshots.
