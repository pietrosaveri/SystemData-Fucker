"""AI model files outside Ollama — Hugging Face, LM Studio, Whisper, CLIP, Torch hub…

Model downloads are the fastest-growing "invisible" storage on developer
Macs: every Python library that uses a model silently downloads it into a
hidden cache, usually several GB at a time, and never removes it.
"""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner.runner import du_many, expand, fmt_age, last_activity, list_children, pretty, shell_quote_path

_HF_TOKEN_FILES = {"token", "stored_tokens"}


def _hf_hub_dir() -> str:
    if os.environ.get("HF_HUB_CACHE"):
        return expand(os.environ["HF_HUB_CACHE"])
    if os.environ.get("HUGGINGFACE_HUB_CACHE"):
        return expand(os.environ["HUGGINGFACE_HUB_CACHE"])
    hf_home = os.environ.get("HF_HOME") or os.path.join(
        os.environ.get("XDG_CACHE_HOME", "~/.cache"), "huggingface")
    return expand(os.path.join(hf_home, "hub"))


def _scan_huggingface() -> list[Domain]:
    hub = _hf_hub_dir()
    repos = [p for p in list_children(hub) if os.path.basename(p).split("--")[0] in ("models", "datasets", "spaces")]
    hf_root = os.path.dirname(hub)
    extra = [p for p in list_children(hf_root) if os.path.basename(p) in ("xet", "datasets", "assets", "modules")]
    sizes = du_many(repos + extra)

    entries: list[Entry] = []
    for p in repos:
        kind, _, rest = os.path.basename(p).partition("--")
        ts = last_activity(os.path.join(p, "snapshots")) or last_activity(p)
        entries.append(Entry(
            path=pretty(p),
            label=rest.replace("--", "/"),
            bytes=sizes.get(p, 0),
            details=f"{kind[:-1]} · last updated {fmt_age(ts)}",
        ))
    for p in extra:
        if sizes.get(p, 0):
            entries.append(Entry(path=pretty(p), label=f"{os.path.basename(p)} (download cache)",
                                 bytes=sizes[p], details=f"last updated {fmt_age(last_activity(p))}"))
    entries = [e for e in entries if e.bytes > 0]
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="ai.huggingface",
        name="Hugging Face Models",
        category="ai_models",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=(f"{len(repos)} model/dataset repos downloaded by transformers, diffusers, "
                     "sentence-transformers, faster-whisper, docling and other Python libraries."),
        entries=entries,
        cleanup_command="hf cache delete   # interactive picker (older installs: huggingface-cli delete-cache)",
        cleanup_impact=("Deleted models are downloaded again (often several GB) the next time a project uses them. "
                        "Delete individual models — never the whole huggingface folder: it also holds your login token."),
    )]


def _scan_lmstudio() -> list[Domain]:
    roots = []
    pointer = expand("~/.lmstudio-home-pointer")
    if os.path.isfile(pointer):
        try:
            home = open(pointer, encoding="utf-8").read().strip()
            if home:
                roots.append(os.path.join(expand(home), "models"))
        except OSError:
            pass
    roots += [expand("~/.lmstudio/models"), expand("~/.cache/lm-studio/models")]
    model_dirs: list[str] = []
    for root in dict.fromkeys(roots):
        for publisher in list_children(root):
            if os.path.isdir(publisher):
                model_dirs.extend(m for m in list_children(publisher) if os.path.isdir(m))
    if not model_dirs:
        return []
    sizes = du_many(model_dirs)
    entries = [
        Entry(path=pretty(m), label=f"{os.path.basename(os.path.dirname(m))}/{os.path.basename(m)}",
              bytes=sizes.get(m, 0), details=f"downloaded {fmt_age(last_activity(m))}")
        for m in model_dirs if sizes.get(m, 0) > 0
    ]
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="ai.lmstudio",
        name="LM Studio Models",
        category="ai_models",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.SAFE_TO_DELETE,
        description=f"{len(entries)} local LLM(s) downloaded through LM Studio.",
        entries=entries,
        cleanup_command="lms ls   # then delete unused models from LM Studio → My Models",
        cleanup_impact="Deleted models must be downloaded again from LM Studio (usually 2–30 GB each).",
    )]


# (path, label, owner/what it is)
_MODEL_DIRS = [
    ("~/.cache/whisper", "OpenAI Whisper", "speech-to-text models (openai-whisper)"),
    ("~/.cache/clip", "OpenAI CLIP", "image/text embedding models"),
    ("~/.cache/torch", "PyTorch Hub", "torch.hub / torchvision / sentence-transformers weights"),
    ("~/.cache/chroma", "ChromaDB", "default embedding model"),
    ("~/.cache/lm-studio", "LM Studio (old location)", "models from older LM Studio versions"),
    ("~/.cache/gpt4all", "GPT4All", "local LLMs"),
    ("~/.cache/llama.cpp", "llama.cpp", "GGUF downloads"),
    ("~/Library/Caches/llama.cpp", "llama.cpp", "GGUF downloads"),
    ("~/.cache/mlx", "MLX", "Apple MLX models"),
    ("~/.cache/outlines", "Outlines", "structured-generation cache"),
    ("~/.cache/paddle", "PaddlePaddle", "models/datasets"),
    ("~/.cache/kagglehub", "KaggleHub", "datasets and models"),
    ("~/.cache/modelscope", "ModelScope", "models"),
    ("~/.cache/gdown", "gdown", "Google Drive downloads"),
    ("~/.insightface", "InsightFace", "face recognition / face-swap models"),
    ("~/.ifnude", "ifnude", "NSFW detector model"),
    ("~/.u2net", "rembg (u2net)", "background-removal models"),
    ("~/.paddleocr", "PaddleOCR", "OCR models"),
    ("~/.EasyOCR", "EasyOCR", "OCR models"),
    ("~/.deepface", "DeepFace", "face analysis models"),
    ("~/.keras", "Keras", "pretrained models/datasets"),
    ("~/.mne", "MNE", "EEG/MEG datasets"),
    ("~/nltk_data", "NLTK", "corpora and tokenizer data"),
    ("~/scikit_learn_data", "scikit-learn", "downloaded datasets"),
    ("~/.diffusionbee", "DiffusionBee", "Stable Diffusion models"),
    ("~/Library/Application Support/nomic.ai/GPT4All", "GPT4All", "local LLMs"),
    ("~/Library/Application Support/Jan", "Jan", "local LLMs"),
    ("~/jan", "Jan", "local LLMs"),
    ("~/Library/Application Support/ComfyUI", "ComfyUI", "image-generation models"),
]


def _scan_other_models() -> list[Domain]:
    present = [(expand(p), label, what) for p, label, what in _MODEL_DIRS if os.path.isdir(expand(p))]
    sizes = du_many([p for p, _, _ in present])
    entries = []
    for p, label, what in present:
        size = sizes.get(p, 0)
        if size < 1024 * 1024:
            continue
        entries.append(Entry(path=pretty(p), label=label, bytes=size,
                             details=f"{what} · last updated {fmt_age(last_activity(p))}"))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="ai.other_models",
        name="Other AI Model Downloads",
        category="ai_models",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description="Model weights and datasets that Python AI libraries download on first use and never clean up.",
        entries=entries,
        cleanup_command="\n".join(f"rm -rf {shell_quote_path(e.path)}" for e in entries),
        cleanup_impact=("Each library downloads its model again the next time it runs. Check the last-updated "
                        "date: models untouched for months usually belong to finished experiments."),
    )]


def scan() -> list[Domain]:
    return _scan_huggingface() + _scan_lmstudio() + _scan_other_models()
