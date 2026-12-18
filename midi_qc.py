#!/usr/bin/env python3
"""
MIDI Quality Control - first experimental version
Analyses MIDI note events against a corresponding audio stem.

The score is a heuristic evidence score, NOT a calibrated probability that a
note is correct. Always listen before deleting notes.
"""
from __future__ import annotations

import argparse
import csv
import math
import copy
from pathlib import Path

import numpy as np
import pretty_midi
import librosa


def midi_name(pitch: int) -> str:
    return pretty_midi.note_number_to_name(int(pitch))


def db(x: float, floor: float = 1e-12) -> float:
    return 20.0 * math.log10(max(float(x), floor))


def analyse_note(y, sr, note, n_fft, hop, fmin, fmax):
    """Return interpretable spectral/onset measurements for one MIDI note."""
    start = max(0.0, float(note.start))
    end = max(start + 0.025, float(note.end))
    duration = end - start
    freq = 440.0 * (2.0 ** ((int(note.pitch) - 69) / 12.0))

    # Use a short window after onset for attack evidence and a later window
    # for sustained evidence. Very short notes still get a usable window.
    attack_a = start + min(0.015, duration * 0.10)
    attack_b = min(end, start + min(0.110, max(0.045, duration * 0.35)))
    sustain_a = min(end, start + min(0.075, duration * 0.40))
    sustain_b = min(end, max(sustain_a + 0.025, end - 0.015))

    def segment_rms(a, b):
        i0 = max(0, int(a * sr))
        i1 = min(len(y), max(i0 + 1, int(b * sr)))
        seg = y[i0:i1]
        return float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0

    attack_rms = segment_rms(attack_a, attack_b)
    sustain_rms = segment_rms(sustain_a, sustain_b)

    # STFT on a small region around the note; median spectrum reduces
    # sensitivity to one anomalous frame.
    pad = max(0.08, 3 * n_fft / sr)
    a = max(0.0, start - 0.025)
    b = min(len(y) / sr, end + pad)
    i0, i1 = int(a * sr), int(b * sr)
    segment = y[i0:i1]
    if len(segment) < n_fft:
        segment = np.pad(segment, (0, n_fft - len(segment)))

    S = np.abs(librosa.stft(segment, n_fft=n_fft, hop_length=hop,
                            window="hann", center=False))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    frame_times = librosa.frames_to_time(
        np.arange(S.shape[1]), sr=sr, hop_length=hop
    ) + a

    # Focus on frames after the onset, while the MIDI note is active.
    mask = (frame_times >= start + 0.008) & (frame_times <= end)
    if not np.any(mask):
        mask = np.ones(S.shape[1], dtype=bool)
    spec = np.median(S[:, mask], axis=1)

    # Fundamental and harmonics. Ignore harmonics above Nyquist.
    harmonic_levels = []
    harmonic_weights = []
    for h in range(1, 7):
        target = freq * h
        if target >= sr / 2:
            break
        # A narrow band around each harmonic; width scales with frequency.
        width = max(8.0, target * 0.012)
        band = (freqs >= target - width) & (freqs <= target + width)
        if not np.any(band):
            continue
        harmonic_levels.append(float(np.max(spec[band])))
        harmonic_weights.append(1.0 / (h ** 0.7))

    if not harmonic_levels:
        harmonic_levels = [0.0]
        harmonic_weights = [1.0]

    levels = np.asarray(harmonic_levels)
    weights = np.asarray(harmonic_weights)
    weighted_harmonic = float(np.average(levels, weights=weights))
    fundamental = float(levels[0])

    # Compare harmonic bins with nearby non-harmonic bins as a local floor.
    noise_bins = []
    for h in range(1, min(6, len(harmonic_levels)) + 1):
        target = freq * h
        width = max(8.0, target * 0.012)
        for offset in (-3.0, -2.0, 2.0, 3.0):
            centre = target + offset * width
            band = (freqs >= centre - width * 0.35) & (freqs <= centre + width * 0.35)
            if np.any(band):
                noise_bins.append(float(np.max(spec[band])))
    local_floor = float(np.median(noise_bins)) if noise_bins else 1e-12
    harmonic_contrast_db = db(weighted_harmonic) - db(local_floor)

    # Onset evidence: compare short RMS immediately after onset with the
    # preceding region. It is only supporting evidence; legato notes can
    # have weak attacks.
    pre_rms = segment_rms(max(0.0, start - 0.075), max(0.005, start - 0.008))
    onset_ratio_db = db(attack_rms) - db(pre_rms + 1e-10)

    # Conservative heuristic components, each clamped to 0..1.
    contrast_score = np.clip((harmonic_contrast_db - 2.0) / 22.0, 0, 1)
    harmonic_balance = (
        float(np.count_nonzero(levels[1:] > max(fundamental * 0.025, 1e-10)))
        / max(1, len(levels) - 1)
    )
    harmonic_score = np.clip(harmonic_balance, 0, 1)
    onset_score = np.clip((onset_ratio_db + 8.0) / 22.0, 0, 1)

    # The score is evidence ranking, not a probability.
    score = int(round(100 * (
        0.55 * contrast_score +
        0.30 * harmonic_score +
        0.15 * onset_score
    )))
    if score >= 75:
        label = "strong evidence"
    elif score >= 50:
        label = "moderate evidence"
    elif score >= 30:
        label = "weak evidence"
    else:
        label = "very weak evidence"

    return {
        "frequency_hz": freq,
        "audio_attack_rms": attack_rms,
        "audio_sustain_rms": sustain_rms,
        "harmonic_contrast_db": harmonic_contrast_db,
        "harmonics_detected": int(np.count_nonzero(levels[1:] > max(fundamental * 0.025, 1e-10))),
        "harmonics_checked": max(0, len(levels) - 1),
        "onset_change_db": onset_ratio_db,
        "evidence_score": score,
        "assessment": label,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Rank MIDI notes by audio evidence. Does not delete notes."
    )
    parser.add_argument("audio", type=Path, help="Audio stem WAV/AIFF/FLAC")
    parser.add_argument("midi", type=Path, help="Input MIDI file")
    parser.add_argument("--out", type=Path, default=Path("midi_qc_output"),
                        help="Output directory (default: midi_qc_output)")
    parser.add_argument("--sr", type=int, default=22050,
                        help="Analysis sample rate (default: 22050)")
    parser.add_argument("--fft", type=int, default=8192,
                        help="FFT size (default: 8192; higher improves low-note resolution)")
    parser.add_argument("--hop", type=int, default=512,
                        help="STFT hop size (default: 512)")
    parser.add_argument("--velocity-mode", choices=["confidence", "preserve"],
                        default="confidence",
                        help="Set output velocities from evidence score, or preserve originals")
    args = parser.parse_args()

    if not args.audio.exists():
        parser.error(f"Audio file not found: {args.audio}")
    if not args.midi.exists():
        parser.error(f"MIDI file not found: {args.midi}")

    args.out.mkdir(parents=True, exist_ok=True)
    print(f"Loading audio: {args.audio}")
    y, sr = librosa.load(args.audio, sr=args.sr, mono=True)
    print(f"Loading MIDI: {args.midi}")
    pm = pretty_midi.PrettyMIDI(str(args.midi))

    rows = []
    note_refs = []
    total = sum(len(inst.notes) for inst in pm.instruments)
    count = 0

    for track_index, instrument in enumerate(pm.instruments):
        for note_index, note in enumerate(instrument.notes):
            count += 1
            metrics = analyse_note(y, sr, note, args.fft, args.hop, 0, sr / 2)
            row = {
                "track_index": track_index,
                "track_name": instrument.name,
                "note_index": note_index,
                "start_seconds": round(note.start, 4),
                "end_seconds": round(note.end, 4),
                "duration_seconds": round(note.end - note.start, 4),
                "pitch": int(note.pitch),
                "note_name": midi_name(note.pitch),
                "original_velocity": int(note.velocity),
                **{k: round(v, 4) if isinstance(v, float) else v
                   for k, v in metrics.items()},
            }
            rows.append(row)
            note_refs.append((note, metrics["evidence_score"]))
            if count % 250 == 0:
                print(f"Analysed {count}/{total} notes...")

    csv_path = args.out / f"{args.midi.stem}_analysis.csv"
    if rows:
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    # Make a separate annotated MIDI. Pitch, timing and duration remain intact.
    # Deep-copy the complete MIDI so tempo changes, time signatures,
    # key signatures, lyrics, markers and instrument data are retained.
    annotated = copy.deepcopy(pm)
    for instrument in annotated.instruments:
        instrument.name = (instrument.name + " [QC velocity]")[:128]

    if args.velocity_mode == "confidence":
        ref_index = 0
        for instrument in annotated.instruments:
            for note in instrument.notes:
                score = note_refs[ref_index][1]
                # Deliberately keep a nonzero floor; this is a visual aid,
                # not an instruction to mute/delete low-scoring notes.
                note.velocity = int(np.clip(20 + score, 20, 120))
                ref_index += 1

    midi_path = args.out / f"{args.midi.stem}_QC_velocity.mid"
    annotated.write(str(midi_path))

    scores = [r["evidence_score"] for r in rows]
    print("\nDone.")
    print(f"Notes analysed: {len(rows)}")
    if scores:
        print(f"Mean evidence score: {np.mean(scores):.1f}/100")
        print(f"Very weak evidence (<30): {sum(s < 30 for s in scores)}")
        print(f"Weak evidence (30-49): {sum(30 <= s < 50 for s in scores)}")
    print(f"CSV report: {csv_path.resolve()}")
    print(f"Annotated MIDI: {midi_path.resolve()}")
    print("\nIMPORTANT: scores are heuristic. Review notes by listening; do not auto-delete.")


if __name__ == "__main__":
    main()
