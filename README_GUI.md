# MIDI Quality Control GUI — v0.3

A small Windows GUI around the existing v0.2 analysis scripts. It runs:

1. Audio-evidence QC for MIDI A against the selected audio stem.
2. Audio-evidence QC for MIDI B against the same audio stem.
3. A note-by-note comparison of the two MIDI files and their QC reports.

## Install

1. Extract the ZIP to a normal folder (not inside the ZIP and preferably not a protected Windows folder).
2. Double-click `setup_windows.bat` and let it install the Python dependencies.
3. Double-click `RUN_GUI.bat`.

Python 3.10+ is recommended. The setup uses the Python launcher (`py`).

## Use

- Select one WAV/AIFF/FLAC audio stem.
- Select two different MIDI files.
- Choose an output folder.
- Set the MIDI onset matching tolerance (default 50 ms).
- Choose whether QC MIDI copies should use evidence-derived velocity or preserve the source velocities.
- Click **Run analysis + comparison**.

The GUI supports drag-and-drop onto the file fields when `tkinterdnd2` is installed (included in the setup requirements). Browse buttons remain available as a fallback.

## Output layout

- `transcription_A_QC`: analysis CSV and QC-velocity MIDI copy for A.
- `transcription_B_QC`: analysis CSV and QC-velocity MIDI copy for B.
- `comparison`: comparison summary, detailed CSV, and three-track review MIDI.

Input WAV and MIDI files are never modified. Outputs are written to the selected output folder. Re-running may overwrite output files with the same names, so choose a new output folder if you want to preserve an earlier run.

## Important

QC scores are heuristic audio-evidence rankings, not calibrated probabilities. They do not establish which instrument produced a note and must not be used as automatic keep/delete decisions. Review questionable notes by listening in your DAW.
