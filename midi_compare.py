#!/usr/bin/env python3
"""Compare two MIDI transcriptions and their MIDI-QC CSV reports.

Matches notes one-to-one by pitch and onset within a configurable tolerance.
Writes detailed CSV, summary text, and a review MIDI with shared/unique notes
on separate tracks. No source MIDI or QC report is modified.
"""
from __future__ import annotations
import argparse, csv, copy
from collections import defaultdict, Counter
from pathlib import Path
import pretty_midi


def load_scores(path: Path | None):
    scores = {}
    if path is None:
        return scores
    with path.open('r', newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            try:
                key = (int(row['track_index']), int(row['note_index']))
                scores[key] = {
                    'score': int(float(row['evidence_score'])),
                    'assessment': row.get('assessment', '')
                }
            except (KeyError, ValueError):
                continue
    return scores


def extract(pm, scores, label):
    notes = []
    for ti, inst in enumerate(pm.instruments):
        # QC script enumerates notes in the same instrument.notes order.
        for ni, n in enumerate(inst.notes):
            q = scores.get((ti, ni), {})
            notes.append({
                'side': label, 'track_index': ti, 'track_name': inst.name,
                'note_index': ni, 'pitch': int(n.pitch),
                'note_name': pretty_midi.note_number_to_name(int(n.pitch)),
                'start': float(n.start), 'end': float(n.end),
                'duration': float(n.end - n.start), 'velocity': int(n.velocity),
                'score': q.get('score'), 'assessment': q.get('assessment', ''),
                'instrument_obj': inst, 'note_obj': n,
            })
    return notes


def match_notes(a_notes, b_notes, tolerance):
    """Greedy globally-shortest onset pairing per pitch; each note used once."""
    ag, bg = defaultdict(list), defaultdict(list)
    for x in a_notes: ag[x['pitch']].append(x)
    for x in b_notes: bg[x['pitch']].append(x)
    matches, used_a, used_b = [], set(), set()
    for pitch in sorted(set(ag) | set(bg)):
        aa, bb = ag[pitch], bg[pitch]
        candidates = []
        for i, x in enumerate(aa):
            for j, y in enumerate(bb):
                delta = abs(x['start'] - y['start'])
                if delta <= tolerance:
                    candidates.append((delta, i, j))
        candidates.sort()
        local_a, local_b = set(), set()
        for delta, i, j in candidates:
            if i in local_a or j in local_b:
                continue
            local_a.add(i); local_b.add(j)
            x, y = aa[i], bb[j]
            matches.append((x, y, delta))
            used_a.add(id(x)); used_b.add(id(y))
    only_a = [x for x in a_notes if id(x) not in used_a]
    only_b = [x for x in b_notes if id(x) not in used_b]
    return matches, only_a, only_b


def fmt(v):
    return '' if v is None else f'{v:.4f}'


def main():
    p = argparse.ArgumentParser(description='Compare two MIDI transcriptions and QC scores.')
    p.add_argument('reference_midi', type=Path, help='Reference MIDI, e.g. Test 04')
    p.add_argument('new_midi', type=Path, help='New candidate MIDI')
    p.add_argument('--reference-csv', type=Path, help='QC CSV for reference MIDI')
    p.add_argument('--new-csv', type=Path, help='QC CSV for new MIDI')
    p.add_argument('--tolerance-ms', type=float, default=50.0,
                   help='Maximum onset difference for a match (default 50 ms)')
    p.add_argument('--out', type=Path, default=Path('midi_comparison'), help='Output folder')
    args = p.parse_args()
    for f in (args.reference_midi, args.new_midi, args.reference_csv, args.new_csv):
        if f is not None and not f.exists(): p.error(f'File not found: {f}')
    tol = max(0.0, args.tolerance_ms / 1000.0)
    args.out.mkdir(parents=True, exist_ok=True)

    ref_pm = pretty_midi.PrettyMIDI(str(args.reference_midi))
    new_pm = pretty_midi.PrettyMIDI(str(args.new_midi))
    ref = extract(ref_pm, load_scores(args.reference_csv), 'Test04')
    new = extract(new_pm, load_scores(args.new_csv), 'New')
    matches, only_ref, only_new = match_notes(ref, new, tol)

    rows = []
    for x, y, delta in matches:
        rows.append({
            'category': 'shared', 'pitch': x['pitch'], 'note_name': x['note_name'],
            'reference_start_s': fmt(x['start']), 'new_start_s': fmt(y['start']),
            'onset_delta_ms': round((y['start'] - x['start']) * 1000, 2),
            'reference_duration_s': fmt(x['duration']), 'new_duration_s': fmt(y['duration']),
            'duration_delta_ms': round((y['duration'] - x['duration']) * 1000, 2),
            'reference_score': x['score'], 'new_score': y['score'],
            'reference_assessment': x['assessment'], 'new_assessment': y['assessment'],
            'reference_track': x['track_name'], 'new_track': y['track_name'],
            'reference_note_index': x['note_index'], 'new_note_index': y['note_index'],
        })
    for category, seq in [('reference_only', only_ref), ('new_only', only_new)]:
        for x in seq:
            rows.append({
                'category': category, 'pitch': x['pitch'], 'note_name': x['note_name'],
                'reference_start_s': fmt(x['start']) if category == 'reference_only' else '',
                'new_start_s': fmt(x['start']) if category == 'new_only' else '',
                'onset_delta_ms': '',
                'reference_duration_s': fmt(x['duration']) if category == 'reference_only' else '',
                'new_duration_s': fmt(x['duration']) if category == 'new_only' else '',
                'duration_delta_ms': '',
                'reference_score': x['score'] if category == 'reference_only' else '',
                'new_score': x['score'] if category == 'new_only' else '',
                'reference_assessment': x['assessment'] if category == 'reference_only' else '',
                'new_assessment': x['assessment'] if category == 'new_only' else '',
                'reference_track': x['track_name'] if category == 'reference_only' else '',
                'new_track': x['track_name'] if category == 'new_only' else '',
                'reference_note_index': x['note_index'] if category == 'reference_only' else '',
                'new_note_index': x['note_index'] if category == 'new_only' else '',
            })
    rows.sort(key=lambda r: (min(float(r['reference_start_s'] or 1e9), float(r['new_start_s'] or 1e9)), r['pitch'], r['category']))
    csv_path = args.out / 'note_comparison.csv'
    fields = ['category','pitch','note_name','reference_start_s','new_start_s','onset_delta_ms',
              'reference_duration_s','new_duration_s','duration_delta_ms','reference_score','new_score',
              'reference_assessment','new_assessment','reference_track','new_track',
              'reference_note_index','new_note_index']
    with csv_path.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

    # Build a single review MIDI with the same tempo/time/key metadata as reference.
    # Deep-copy the reference container so its tempo map and metadata survive,
    # then replace only the instrument list with the comparison tracks.
    review = copy.deepcopy(ref_pm)
    review.instruments = []

    def add_review_track(name, items):
        inst = pretty_midi.Instrument(program=0, name=name)
        for x in items:
            n = x['note_obj']
            inst.notes.append(pretty_midi.Note(velocity=n.velocity, pitch=n.pitch, start=n.start, end=n.end))
        inst.notes.sort(key=lambda n: (n.start, n.pitch))
        review.instruments.append(inst)

    shared_ref = [x for x, y, d in matches]
    add_review_track('SHARED - both transcriptions', shared_ref)
    add_review_track('TEST 04 ONLY - review', only_ref)
    add_review_track('NEW ONLY - review', only_new)
    review_path = args.out / 'transcription_differences_review.mid'
    review.write(str(review_path))

    def avg_score(seq):
        vals = [x['score'] for x in seq if x['score'] is not None]
        return round(sum(vals)/len(vals), 1) if vals else None
    summary = [
        'MIDI TRANSCRIPTION COMPARISON',
        f'Reference: {args.reference_midi.name}', f'New: {args.new_midi.name}',
        f'Onset match tolerance: {args.tolerance_ms:.1f} ms', '',
        f'Reference notes: {len(ref)}', f'New notes: {len(new)}',
        f'Shared matched notes: {len(matches)}', f'Reference-only notes: {len(only_ref)}',
        f'New-only notes: {len(only_new)}',
        f'Reference shared-note mean QC score: {avg_score(shared_ref)}',
        f'New shared-note mean QC score: {avg_score([y for x,y,d in matches])}',
        f'Reference-only mean QC score: {avg_score(only_ref)}',
        f'New-only mean QC score: {avg_score(only_new)}', '',
        'Interpretation: “shared” means same pitch and onset within tolerance; durations may differ.',
        'Scores are heuristic audio-evidence rankings, not probabilities or keep/delete decisions.',
        'The review MIDI has three tracks: shared, Test 04 only, and New only.',
        'No source MIDI or QC CSV was modified.'
    ]
    summary_path = args.out / 'comparison_summary.txt'
    summary_path.write_text('\n'.join(summary), encoding='utf-8')
    print('\n'.join(summary))
    print(f'\nDetailed CSV: {csv_path.resolve()}')
    print(f'Review MIDI: {review_path.resolve()}')

if __name__ == '__main__': main()
