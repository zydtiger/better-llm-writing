"""Command-line interface for local writing tools."""
import argparse
import subprocess
from pathlib import Path

from .humanize import humanize
from .models import DEFAULT_MODEL, MODELS, download_model, list_models


def build_parser():
    root = argparse.ArgumentParser(prog="better-llm-writing", description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)

    models = commands.add_parser("models", help="list tested local model presets")
    models.add_argument("--json", action="store_true", help="print machine-readable model metadata")
    models.set_defaults(handler=list_models)

    fetch = commands.add_parser("download", help="cache a preset with the Hugging Face CLI")
    fetch.add_argument("model", nargs="?", default=DEFAULT_MODEL, choices=MODELS)
    fetch.set_defaults(handler=download_model)

    parser = commands.add_parser("humanize", help="rewrite prose with a local GGUF")
    parser.add_argument("input", type=Path, help="UTF-8 prose with blank lines between paragraphs")
    parser.add_argument("--seed", type=int, default=719, help="sampling seed (default: 719)")
    parser.add_argument("--temperature", type=float, default=0.88, help="sampling temperature (default: 0.88)")
    parser.add_argument("--top-p", type=float, default=0.97, help="nucleus sampling top-p (default: 0.97)")
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        metavar="NAME_OR_GGUF",
        help="preset from models (default: humanizer) or a local GGUF path",
    )
    parser.add_argument(
        "--llama-server",
        default="llama-server",
        help="executable name on PATH or explicit path (default: llama-server)",
    )
    parser.add_argument(
        "--gpu-layers",
        default="auto",
        help="layers to offload to GPU: 'auto', 'all', or a nonnegative integer (0 for CPU; default: auto)",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=None,
        help="CPU threads for llama-server (default: llama-server auto-detect)",
    )
    parser.add_argument("-o", "--output", type=Path, metavar="FILE", help="write the draft to FILE (default: stdout)")
    parser.set_defaults(handler=humanize)
    return root


def main(argv=None):
    root = build_parser()
    args = root.parse_args(argv)
    try:
        args.handler(args)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        root.exit(1, f"{root.prog}: {error}\n")
