# better-llm-writing

[![Release](https://img.shields.io/github/v/release/zydtiger/better-llm-writing)](https://github.com/zydtiger/better-llm-writing/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)
[![Nix Flake](https://img.shields.io/badge/nix-flake-5277C3.svg)](flake.nix)

Zero-dependency Python CLI for rewriting English prose locally, one paragraph at a time, using a pinned GGUF checkpoint and `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp).

The CLI starts a temporary loopback `llama-server` with an ephemeral bearer token, rewrites each paragraph while preserving blank-line separators, writes the result atomically, and shuts the server down.

## Prerequisites

Put these two executables on `PATH`:

- **`llama-server`** from a [llama.cpp](https://github.com/ggml-org/llama.cpp) build (CUDA, Metal, Vulkan, or CPU).
- **`hf`** from `huggingface-hub` (only needed when using named presets; skipped when passing a local `.gguf` path).

## Installation

With `uv`:

```sh
uv tool install git+https://github.com/zydtiger/better-llm-writing.git
uv tool install huggingface-hub
```

With Nix flakes:

```sh
nix profile install github:zydtiger/better-llm-writing
```

## Usage

### List model presets

```sh
better-llm-writing models
better-llm-writing models --json
```

| Preset | Model | Notes |
| --- | --- | --- |
| `humanizer` | Humanizer 12B (`Q4_K_M`) | Paragraph rewriting (default) |
| `mistral` | Mistral Small 24B Base (`Q8_0`) | Base completion pilot |
| `ozan` | Ozan v1 12B (`Q8_0`) | Creative prose pilot |
| `tulu` | Tülu 3 70B SFT (`Q4_K_M`) | Fact-sheet writing comparison |
| `guanaco` | Guanaco 65B (`Q4_K_M`) | Fact-sheet writing comparison |

### Download a preset ahead of time

Named presets invoke `hf download` with pinned Hugging Face revisions and reuse your standard `HF_HOME` / `HF_HUB_CACHE`. Prefetch once for offline use (`HF_HUB_OFFLINE=1`):

```sh
better-llm-writing download           # downloads default (humanizer)
better-llm-writing download ozan      # prints the cached GGUF path
```

### Rewrite a draft

Provide a UTF-8 text file with blank lines between paragraphs:

```sh
better-llm-writing humanize draft.txt -o revised.txt
better-llm-writing humanize draft.txt --model ozan --seed 42 -o revised.txt
better-llm-writing humanize draft.txt --model /path/to/model.gguf --gpu-layers 0
```

Common options for `humanize`:

| Flag | Default | Description |
| --- | --- | --- |
| `--model NAME_OR_GGUF` | `humanizer` | Named preset or local `.gguf` file path |
| `-o, --output FILE` | stdout | Write draft to `FILE` (logs go to stdout with `-o`, stderr without) |
| `--seed N` | `719` | Sampling seed (uint32) |
| `--temperature FLOAT` | `0.88` | Sampling temperature |
| `--top-p FLOAT` | `0.97` | Nucleus sampling top-p |
| `--gpu-layers N` | `auto` | Layers to offload (`auto`, `all`, or integer; `0` for CPU) |
| `--threads N` | auto | CPU thread count passed to `llama-server` |
| `--llama-server BIN` | `llama-server` | Executable name on `PATH` or explicit path |

## Development

```sh
uv run python -m unittest discover -s tests -v
prek run --all-files
nix flake check
```

See [SKILL.md](SKILL.md) for sampling practices and source-fidelity review guidance. Licensed under the [MIT License](LICENSE).
