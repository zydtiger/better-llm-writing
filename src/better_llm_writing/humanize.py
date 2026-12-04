"""Rewrite a UTF-8 prose draft with a local GGUF and llama-server."""
from contextlib import contextmanager
import json
import math
import shutil
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import ProxyHandler, Request, build_opener

from .models import DEFAULT_MODEL, MODELS, download

PROMPT_FORMAT = {
    "sep": "\n\n### Rewritten:\n\n",
    "instr": """Rewrite the text below so it reads like a person wrote it, not a language model.

Reorganize it as you see fit. Vary sentence length on purpose. Cut hedging,
throat-clearing, and any sentence that only announces what comes next.
Prefer the concrete word over the abstract one. It is fine to sound uneven.

Every fact, number, unit, date, name and quotation must survive unchanged.""",
}
CONTEXT = 4096
LIMIT = 1600


def parse_gpu_layers(value):
    text = str(value).strip().lower()
    if text in {"auto", "all"}:
        return text
    try:
        layers = int(text)
    except ValueError as error:
        raise ValueError("GPU layers must be 'auto', 'all', or a nonnegative integer.") from error
    if layers < 0:
        raise ValueError("GPU layers must be 'auto', 'all', or a nonnegative integer.")
    return str(layers)


def build_server_command(protocol, port, token):
    command = [
        protocol["binary"],
        "-m",
        protocol["gguf"],
        "-ngl",
        str(protocol["gpu_layers"]),
        "-np",
        "1",
        "-c",
        str(protocol["context"]),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--api-key",
        token,
        "--no-warmup",
    ]
    if protocol.get("threads") is not None:
        command.extend(["-t", str(protocol["threads"])])
    return command


def humanize(args):
    source = args.input.read_text(encoding="utf-8")
    if not source.strip():
        raise ValueError("The input is empty.")
    if not (math.isfinite(args.temperature) and args.temperature > 0 and 0 < args.top_p <= 1 and 0 <= args.seed <= 2**32 - 1):
        raise ValueError("Expected positive temperature, top-p in (0, 1], and a nonnegative uint32 seed.")
    binary = shutil.which(str(Path(args.llama_server).expanduser()) if "/" in args.llama_server else args.llama_server)
    if not binary:
        raise FileNotFoundError(f"Cannot execute {args.llama_server}")
    gpu_layers = parse_gpu_layers(args.gpu_layers)
    threads = getattr(args, "threads", None)
    if threads is not None and threads < 1:
        raise ValueError("Threads must be a positive integer.")
    preset = args.model if args.model in MODELS else DEFAULT_MODEL
    if args.model in MODELS:
        model = download(preset)
    else:
        model = Path(args.model).expanduser()
        if not model.is_file():
            raise ValueError(f"Unknown model or missing GGUF: {args.model}. Run 'better-llm-writing models' for choices.")
        preset = next((key for key, entry in MODELS.items() if model.name == entry.file), DEFAULT_MODEL)
    output = args.output.expanduser().absolute() if args.output else None
    if output is not None:
        if output.exists() and (not output.is_file() or output.samefile(args.input) or output.samefile(model) or output.samefile(binary)):
            raise ValueError(f"Expected a separate output file: {output}")
        if not output.parent.is_dir():
            raise FileNotFoundError(output.parent)
    settings = dict(temperature=args.temperature, top_p=args.top_p, seed=args.seed,
                    top_k=0, min_p=0, repeat_penalty=1.0, n_predict=LIMIT)
    protocol = dict(gguf=str(model), binary=str(Path(binary).resolve()),
                    context=CONTEXT, gpu_layers=gpu_layers, threads=threads,
                    sampling=settings, preset=preset)
    log = sys.stderr if output is None else sys.stdout
    draft = rewrite(source, protocol, log)
    if output is None:
        sys.stdout.write(draft)
        return
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(draft.encode("utf-8"))
            tmp.close()
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)


@contextmanager
def backend(protocol, log):
    token = secrets.token_hex(20)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    client = build_opener(ProxyHandler({}))

    def request(route, body=None, timeout=1500):
        data = None if body is None else json.dumps(body).encode()
        req = Request(base + route, data, {"Content-Type": "application/json",
                                           "Authorization": "Bearer " + token})
        with client.open(req, timeout=timeout) as response:
            return json.load(response)

    command = build_server_command(protocol, port, token)
    server = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 180
        while server.poll() is None:
            try:
                request("/health", timeout=2)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Model startup timed out; see server diagnostics")
                time.sleep(1)
        if server.poll() is not None:
            raise RuntimeError("Model server exited; see server diagnostics")
        yield request
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def rewrite(source, protocol, log):
    preset = protocol["preset"]
    pieces = re.split(r"(\n[ \t]*\n(?:[ \t]*\n)*)", source)
    with backend(protocol, log) as request:
        for idx in range(0, len(pieces), 2):
            part = pieces[idx]
            if not part.strip():
                continue
            instruction = PROMPT_FORMAT["instr"] + "\n\n" + part.strip()
            sampling = protocol["sampling"].copy()
            if preset == "ozan":
                messages = [{"role": "user", "content": instruction}]
                prompt = request("/apply-template", {"messages": messages})["prompt"]
            elif preset == "tulu":
                prompt = "<|user|>\n" + instruction + "\n<|assistant|>\n"
                sampling["stop"] = ["<|user|>"]
            elif preset == "guanaco":
                prompt = "### Human: " + instruction + "\n### Assistant:"
                sampling["stop"] = ["### Human:"]
            else:
                prompt = instruction + PROMPT_FORMAT["sep"]
            length = len(request("/tokenize", {"content": prompt, "add_special": True})["tokens"])
            if length + protocol["sampling"]["n_predict"] > protocol["context"]:
                raise ValueError(f"Paragraph {idx // 2 + 1} exceeds the context budget. Split it at a sentence boundary and resubmit.")
            result = request("/completion", dict(sampling, prompt=prompt))
            value = result["content"].strip()
            if not value or result.get("truncated") or result.get("stop_type") == "limit" or result.get("stopped_limit"):
                raise ValueError(f"Incomplete generation for paragraph {idx // 2 + 1}. Split it and resubmit.")
            pieces[idx] = value
    return "".join(pieces) + "\n"
