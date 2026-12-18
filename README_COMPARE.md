# MIDI transcription comparison

Run this after analysing both MIDI files with `midi_qc.py`.

```bat
py midi_compare.py "piano_test04_suspicious_chord_notes.mid" "piano2-redone-132bpm.MID" --reference-csv "piano_test04_suspicious_chord_notes_analysis.csv" --new-csv "piano2-redone-132bpm_analysis.csv" --out comparison_results
```

The default match tolerance is 50 ms. A match requires the same MIDI pitch and
an onset within that tolerance. Each note can be matched only once. Duration
is compared separately and does not prevent a match.

Outputs:

- `comparison_summary.txt`: counts and average QC scores for shared/unique notes.
- `note_comparison.csv`: every shared and unique note, timing, duration and QC scores.
- `transcription_differences_review.mid`: three tracks: shared notes, Test 04-only
  notes, and new-only notes. Use solo/mute in Reaper to inspect the differences.

The tool never edits the input files. QC scores are heuristic evidence rankings,
not probabilities or automatic keep/delete instructions. Matching is based on
pitch and onset only; repeated same-pitch notes close together can still be
ambiguous, so inspect borderline matches in the DAW.
