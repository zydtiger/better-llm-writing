"""Local model presets and Hugging Face CLI integration."""
import json
from pathlib import Path
import shutil
import subprocess
from typing import NamedTuple


class Model(NamedTuple):
    repo: str
    file: str
    revision: str
    use: str


DEFAULT_MODEL = "humanizer"
MODELS = {
    "humanizer": Model("ElonCoding/humanizer", "humanizer-12b-Q4_K_M.gguf",
                       "31a4e1a17d01e817eed347c3d4e07bb5f1db694b", "paragraph rewriting (default)"),
    "mistral": Model("bartowski/mistralai_Mistral-Small-24B-Base-2501-GGUF",
                     "mistralai_Mistral-Small-24B-Base-2501-Q8_0.gguf",
                     "9c27a3049cd742cc8bb4cdaa4001a930c5a0431e", "base completion pilot"),
    "ozan": Model("arbazsiddiqui/Ozan-v1-12B-GGUF", "ozan-dpo200-Q8_0.gguf",
                  "1fd4c2f76e4154656513ae5cd06d8f21a0b618ee", "creative prose pilot"),
    "tulu": Model("bartowski/Llama-3.1-Tulu-3-70B-SFT-GGUF", "Llama-3.1-Tulu-3-70B-SFT-Q4_K_M.gguf",
                  "e213c97e218a9989c5d37dede46ff48e7600f28e", "fact-sheet writing comparison"),
    "guanaco": Model("TheBloke/guanaco-65B-GGUF", "Guanaco-65B.Q4_K_M.gguf",
                     "ba33d0280b07e35c09c72a58e4ad0be9a8293e0c", "fact-sheet writing comparison"),
}


def list_models(args):
    if args.json:
        print(json.dumps({key: model._asdict() for key, model in MODELS.items()}, indent=2))
    else:
        for key, model in MODELS.items():
            print(f"{key:10} {model.file:48} {model.use}")


def parse_download_path(stdout):
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    if not lines:
        return None
    return Path(lines[-1])


def download(name):
    model = MODELS[name]
    hf = shutil.which("hf")
    if not hf:
        raise ValueError("Install the Hugging Face CLI with 'uv tool install huggingface-hub', or pass a local GGUF to --model.")
    result = subprocess.run(
        [hf, "download", model.repo, model.file, "--revision", model.revision, "--quiet"],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    path = parse_download_path(result.stdout)
    if path is None or not path.is_file():
        raise ValueError(f"hf did not return a cached GGUF for {name}: {result.stdout.strip()!r}")
    return path


def download_model(args):
    print(download(args.model))
