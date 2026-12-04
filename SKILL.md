---
name: better-llm-writing
description: Restyle English prose with a local GGUF rewriter and review the candidate for source fidelity.
---

# Humanize a draft

Prepare a UTF-8 text file with blank lines between paragraphs. For a formatted manuscript, retain headings, tables, bibliography, and markup for reassembly. Keep an editable original. Install the prerequisites in [README.md](README.md).

```sh
better-llm-writing humanize draft.txt -o revised.txt
```

The command runs synchronously. The completed draft goes to the file specified by `-o/--output`, or to stdout when omitted. With `-o`, server logs stream to stdout; without `-o`, server logs stream to stderr. If a paragraph exceeds the context (4096 tokens) or generation (1600 tokens) limit, split it at a sentence boundary before retrying.

## Model choice

Use `humanizer` for paragraph rewriting by default. Select another preset with `--model NAME`. Named presets automatically fetch their pinned GGUF through `hf download` on `PATH`. Use `better-llm-writing models --json` to inspect IDs and revisions, or `better-llm-writing download NAME` to prefetch and print the cached path.

| Preset | Weights | Prior use |
| --- | --- | --- |
| `humanizer` | Humanizer 12B Q4_K_M | Paragraph rewriting (default). Two of three seeded drafts in one controlled batch passed source-fidelity review; one drifted. |
| `mistral` | Mistral Small Base 24B Q8_0 | Raw completion and constrained phrasing pilots. Open-ended samples introduced unsupported details. |
| `ozan` | Ozan v1 12B Q8_0 | Chat-based creative writing. Samples favored scenes and anecdotes. |
| `tulu` | Tülu 3 70B SFT Q4_K_M | Fact-sheet writing with three seeds and Tülu role markers. |
| `guanaco` | Guanaco 65B Q4_K_M | Fact-sheet writing with three seeds and Guanaco role markers. |

Defaults are `--temperature 0.88`, `--top-p 0.97`, `--seed 719`, and `--gpu-layers auto`. To compare draws, keep the input, GGUF, and settings fixed and vary `--seed`.

## Source-fidelity review

Give an independent reviewer only the original and the candidate. Compare each section for omitted or added claims, numbers, units, timing, uncertainty, citations, and direct quotations. Correct drift against the original and recheck changed sections. Return the approved wording in the requested format. When a detector score is requested, measure the exact final text and report it separately from the review verdict.
