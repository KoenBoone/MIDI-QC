# MIDI Quality Control — experimental v0.2

This package contains two tools:

- `midi_qc.py` — ranks MIDI notes by audio evidence against a corresponding stem.
- `midi_compare.py` — compares two transcriptions and their QC reports.

Scores are heuristic evidence rankings, NOT calibrated probabilities. Do not
use them to automatically delete notes. Listen to questionable passages.

## Install (Windows)

```bat
py -m venv .venv
.venv\Scripts\activate
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

## 1. Analyse a MIDI against audio

```bat
py midi_qc.py "5 Keyboard.wav" "piano_test04_suspicious_chord_notes.mid"
```

Outputs an analysis CSV and a separate QC-velocity MIDI copy.

## 2. Compare two transcriptions

First run `midi_qc.py` on both MIDI files against the same audio stem. Then:

```bat
py midi_compare.py "piano_test04_suspicious_chord_notes.mid" "piano2-redone-132bpm.MID" --reference-csv "piano_test04_suspicious_chord_notes_analysis.csv" --new-csv "piano2-redone-132bpm_analysis.csv" --out comparison_results
```

The default match tolerance is 50 ms. A match requires the same pitch and an
onset within that tolerance. Each note can be matched only once. Duration is
reported separately and does not prevent a match. Adjust with `--tolerance-ms`.

Comparison outputs:

- `comparison_summary.txt` — counts and mean QC scores for shared/unique notes.
- `note_comparison.csv` — detailed note-by-note comparison and evidence scores.
- `transcription_differences_review.mid` — three tracks: shared notes, Test 04
  only, and new-only notes. Solo/mute tracks in Reaper to inspect differences.

The comparison tool does not modify input MIDI or QC reports. Its matching is
based on pitch and onset only; repeated same-pitch notes close together can be
ambiguous. Review borderline matches in the DAW.

## Interpretation

A shared note has been detected by both transcriptions at approximately the
same time. Unique notes were detected by only one. A strong QC score means the
audio has spectral/onset evidence around that pitch and time; it does not prove
the note belongs to piano. Another instrument can produce similar harmonics,
and a real piano note can score poorly.
