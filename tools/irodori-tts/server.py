#!/usr/bin/env python3
"""Irodori-TTS HTTP server (port 10104, Japanese).

A thin persistent wrapper around irodori_tts.InferenceRuntime so the model is
loaded once and reused across requests (the CLI infer.py reloads weights every
call, which is far too slow for per-segment narration synthesis).

Run this with the Irodori-TTS project's virtualenv, which has torch + the
irodori_tts package installed:

    IRODORI_REPO=/Users/apple/dev/claude-code/Irodori-TTS \
    "$IRODORI_REPO/.venv/bin/python" tools/irodori-tts/server.py

Endpoints (mirrors tools/kokoro-tts and tools/qwen-tts conventions):
  GET  /health      -> {"status": "ok", "device": ...}
  POST /synthesize  -> audio/wav
      body: {
        "text":     str,            # narration text (may contain emoji for emotion)
        "caption":  str | null,     # VoiceDesign style/voice description
        "speed":    float = 1.0,    # >1 faster (mapped to duration_scale = 1/speed)
        "num_steps": int = 32,      # RF sampling steps
        "seed":     int | null      # fix for reproducibility
      }

Voice selection is caption-driven (VoiceDesign, --no-ref). There is no preset
"speaker"; the caption IS the voice. Defaults target a calm adult male narrator.
"""
from __future__ import annotations

import io
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import soundfile as sf
import torch

from irodori_tts.inference_runtime import (
    InferenceRuntime,
    RuntimeKey,
    SamplingRequest,
    default_runtime_device,
)

# ----- configuration (env-overridable) -----
HF_CHECKPOINT = os.environ.get(
    "IRODORI_CHECKPOINT", "Aratako/Irodori-TTS-600M-v3-VoiceDesign"
)
CODEC_REPO = os.environ.get("IRODORI_CODEC_REPO", "Aratako/Semantic-DACVAE-Japanese-32dim")
MODEL_DEVICE = os.environ.get("IRODORI_MODEL_DEVICE", default_runtime_device())
CODEC_DEVICE = os.environ.get("IRODORI_CODEC_DEVICE", MODEL_DEVICE)
HOST = os.environ.get("IRODORI_HOST", "127.0.0.1")
PORT = int(os.environ.get("IRODORI_PORT", "10104"))
# Calm adult male narrator — overridable per-request via "caption".
DEFAULT_CAPTION = os.environ.get(
    "IRODORI_DEFAULT_CAPTION",
    "落ち着いた大人の男性。深く響く落ち着いた声で、丁寧に語りかけるように話す。",
)
DEFAULT_NUM_STEPS = int(os.environ.get("IRODORI_NUM_STEPS", "32"))

_runtime: InferenceRuntime | None = None
# RF diffusion sampling is not thread-safe across a single model instance; serialize.
_lock = threading.Lock()


def _get_runtime() -> InferenceRuntime:
    global _runtime
    if _runtime is None:
        print(
            f"[irodori] loading {HF_CHECKPOINT} (model={MODEL_DEVICE}, codec={CODEC_DEVICE}) ...",
            flush=True,
        )
        from huggingface_hub import hf_hub_download

        ckpt = hf_hub_download(repo_id=HF_CHECKPOINT, filename="model.safetensors")
        _runtime = InferenceRuntime.from_key(
            RuntimeKey(
                checkpoint=ckpt,
                model_device=MODEL_DEVICE,
                codec_repo=CODEC_REPO,
                codec_device=CODEC_DEVICE,
            )
        )
        print("[irodori] runtime ready.", flush=True)
    return _runtime


def _wav_bytes(audio: torch.Tensor, sample_rate: int) -> bytes:
    audio_cpu = audio.detach().to("cpu", dtype=torch.float32)
    arr = audio_cpu.numpy()
    # soundfile expects (frames,) mono or (frames, channels); model gives (channels, frames).
    if arr.ndim == 2:
        arr = arr.T if arr.shape[0] < arr.shape[1] else arr
        if arr.shape[1] == 1:
            arr = arr[:, 0]
    arr = np.ascontiguousarray(arr)
    buf = io.BytesIO()
    sf.write(buf, arr, sample_rate, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _synthesize(payload: dict) -> tuple[bytes, int]:
    text = str(payload.get("text", "")).strip()
    if not text:
        raise ValueError("'text' is required")
    caption = payload.get("caption")
    caption = DEFAULT_CAPTION if caption is None else str(caption)
    speed = float(payload.get("speed", 1.0) or 1.0)
    # Faster speech => shorter predicted duration. Clamp to a sane band.
    duration_scale = max(0.5, min(2.0, 1.0 / speed)) if speed > 0 else 1.0
    num_steps = int(payload.get("num_steps", DEFAULT_NUM_STEPS))
    seed = payload.get("seed")
    seed = None if seed is None else int(seed)

    # Optional reference audio (zero-shot voice cloning). When provided, the
    # speaker identity is pinned to this anchor clip so the timbre stays
    # constant across every segment of a video; the caption still steers style
    # and emoji in `text` still steer emotion (3-branch conditioning).
    ref_wav = payload.get("ref_wav")
    if ref_wav is not None:
        ref_wav = str(ref_wav)
        if not os.path.isfile(ref_wav):
            raise FileNotFoundError(f"ref_wav not found: {ref_wav}")

    runtime = _get_runtime()
    with _lock:
        result = runtime.synthesize(
            SamplingRequest(
                text=text,
                caption=caption,
                ref_wav=ref_wav,
                no_ref=ref_wav is None,
                duration_scale=duration_scale,
                num_steps=num_steps,
                seed=seed,
            ),
            log_fn=None,
        )
    return _wav_bytes(result.audio, result.sample_rate), result.sample_rate


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # quieter logs
        pass

    def _send_json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/") == "/health":
            self._send_json(200, {"status": "ok", "device": MODEL_DEVICE, "model": HF_CHECKPOINT})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path.rstrip("/") != "/synthesize":
            self._send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            wav, _sr = _synthesize(payload)
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": f"{type(exc).__name__}: {exc}"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(wav)))
        self.end_headers()
        self.wfile.write(wav)


def main() -> None:
    # Warm the model on startup so the first request is fast.
    _get_runtime()
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[irodori] serving on http://{HOST}:{PORT}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    sys.exit(main())
