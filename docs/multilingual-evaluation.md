# Multilingual evaluation

DubForge supports multiple accepted references for
translation and ASR evaluation.

## Dataset

The multilingual.json dataset contains 12 draft
translation cases covering Hindi, Spanish and French.

The examples were newly authored for this repository.
Human review is pending. Confirm distribution rights
and reference quality before publishing a reviewed corpus.

## Schema

Each case retains the existing expected string.

An optional alternatives array contains additional
acceptable reference strings.

## Scoring

- Exact match succeeds when any reference matches.
- ASR WER uses the lowest WER among accepted references.
- Translation WER is not reported.
- Reports include language-specific totals and error rates.
- Existing CLI exit-code behavior is preserved.

## Usage

Run deterministic smoke evaluation:

    dubforge eval

Run multilingual evaluation against the Google provider:

    dubforge eval --provider google --allow-network --dataset src/dubforge/evals/data/multilingual.json

The demo provider returns canned responses and is not
a real multilingual translation engine.

## Limitations

Exact match is not a semantic translation metric.
Correct translations absent from the reference list
may still fail. The dataset is not yet human-reviewed.
