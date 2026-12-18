# MIDI QC

**Analyse, compare and refine audio-to-MIDI transcriptions.**

MIDI QC helps musicians inspect MIDI transcriptions generated from
audio. It analyses how well MIDI notes are supported by the
corresponding audio, compares two transcriptions, and creates files that
make their differences easier to review in a digital audio workstation
(DAW).

It is designed with AI-generated music stems and tools such as Suno,
NeuralNote and BLINK in mind, but is intended to work with audio-to-MIDI
transcriptions in general.

MIDI QC is an analysis and review tool. It does not generate music,
create finished arrangements, or decide automatically which notes are
correct.

## What it does

-   Analyse a MIDI transcription against its corresponding audio stem.
-   Evaluate audio evidence around each note.
-   Compare two MIDI transcriptions against the same audio.
-   Identify notes detected by both transcriptions and notes unique to
    either one.
-   Export analysis data and review-ready MIDI files.
-   Keep the original audio and MIDI files untouched.

## Getting started

### Requirements

-   Windows
-   Python 3.10 or later
-   The Python launcher (`py`)

### Installation

1.  Download or clone the project to a normal folder on your computer.
2.  Run the included setup script.
3.  Once installation has completed, launch the application using the
    included run script.

The setup script creates the required Python environment and installs
the dependencies.

## Using the application

1.  Select the audio stem you want to use as the reference.
2.  Select two MIDI transcriptions to compare.
3.  Choose an output folder.
4.  Set the MIDI onset-matching tolerance. The default is **50 ms**.
5.  Choose whether the generated QC MIDI copies should use
    evidence-derived velocities or preserve the original MIDI
    velocities.
6.  Start the analysis and comparison.

The application supports WAV, AIFF and FLAC audio files. MIDI files are
used as the transcription inputs.

Drag-and-drop is supported when the relevant Windows dependency is
installed. The browse buttons are always available as an alternative.

## Understanding the results

The analysis evaluates the audio around each MIDI note and assigns an
evidence score. These scores help highlight notes that may deserve
closer inspection.

The comparison identifies:

-   **Shared notes:** notes found in both transcriptions at
    approximately the same pitch and onset.
-   **Transcription A only:** notes found in the first transcription but
    not matched in the second.
-   **Transcription B only:** notes found in the second transcription
    but not matched in the first.

A note match requires the same MIDI pitch and an onset within the
selected tolerance. Each note can be matched only once. Note duration is
reported separately and does not determine whether two notes match.

## Output files

The application creates separate results for each transcription, as well
as comparison results.

Depending on the selected options, these include:

-   Analysis data in CSV format.
-   QC-processed MIDI copies.
-   A comparison summary.
-   A detailed, note-by-note comparison.
-   A review MIDI containing three separate tracks:
    -   Notes shared by both transcriptions.
    -   Notes unique to the first transcription.
    -   Notes unique to the second transcription.

Import the review MIDI into your DAW. Solo or mute the tracks to inspect
where the transcriptions agree and where they differ.

Input audio and MIDI files are never modified. Results are written to
the selected output folder. Running another analysis with the same
output names may overwrite previous results, so use a different output
folder when you want to preserve an earlier run.

## Interpreting evidence scores

**Evidence scores are heuristic rankings, not calibrated
probabilities.**

A strong score indicates that the audio contains spectral or onset
evidence around the pitch and time of a MIDI note. It does not prove
that the note is correct, or that it was produced by the instrument you
intended to transcribe.

For example, another instrument may produce similar harmonics, while a
genuine note may receive a relatively weak score.

Use the scores to guide your attention, not as automatic instructions to
keep or delete notes. Listen to questionable passages and make the final
decisions in your DAW.

## Limitations

-   Audio evidence alone cannot reliably identify which instrument
    produced a note.
-   Notes with similar pitches and close onsets can make matching
    ambiguous, particularly when the same pitch is repeated.
-   A shared note means both transcriptions detected a note at
    approximately the same pitch and time; it does not guarantee that
    the note is musically correct.
-   MIDI QC does not replace listening or manual editing.

## Intended workflow

A typical workflow is:

1.  Generate MIDI from an audio stem using one or more transcription
    tools.
2.  Analyse and compare the resulting MIDI files with MIDI QC.
3.  Inspect shared and unique notes in your DAW.
4.  Decide which notes to keep, correct or remove.
5.  Refine the arrangement manually.

MIDI QC is intended to make that process more informed and efficient
while leaving the musical decisions in your hands.

## Licence

MIDI QC is released under the **MIT License**. See the included licence
file for the full terms.
