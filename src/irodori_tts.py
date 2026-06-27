"""Client for the local Irodori-TTS HTTP server (tools/irodori-tts/server.py).

Mirrors the Aivis / Kokoro / Qwen3-TTS client API for parallel substitution.
Used for Japanese narration when a project sets `voice.engine: irodori`.

Irodori-TTS is a VoiceDesign (caption-driven) model: there is no preset speaker
ID — the *caption* describes the voice (e.g. a calm adult male). Emotion and
non-verbal expression can also be steered with emoji embedded in `text`.

Server lifecycle:
  start:  tools/irodori-tts/start.sh   (port 10104, runs in the Irodori venv)
  health: GET http://127.0.0.1:10104/health
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import httpx

DEFAULT_ENDPOINT = os.environ.get("IRODORI_TTS_ENDPOINT", "http://127.0.0.1:10104")
DEFAULT_CAPTION = os.environ.get("IRODORI_TTS_CAPTION") or None


class IrodoriTTSError(RuntimeError):
    pass


class IrodoriTTSClient:
    def __init__(self, endpoint: str | None = None, timeout: float = 600.0):
        self.endpoint = (endpoint or DEFAULT_ENDPOINT).rstrip("/")
        self._client = httpx.Client(timeout=timeout)

    def health(self) -> dict:
        r = self._client.get(f"{self.endpoint}/health")
        r.raise_for_status()
        return r.json()

    def synthesize(
        self,
        text: str,
        out_path: Path,
        *,
        caption: str | None = None,
        speed: float = 1.0,
        ref_wav: str | None = None,
        gap_sec: float = 0.0,
        num_steps: int | None = None,
        seed: int | None = None,
    ) -> Path:
        """Synthesize one utterance. WAV stays raw; .mp3 is transcoded via ffmpeg.

        When ``ref_wav`` (a path on the server host) is given, the speaker timbre
        is cloned from that anchor clip so it stays constant across segments.
        ``gap_sec`` appends that many seconds of trailing silence to the .mp3 so
        consecutive narration segments breathe (a pause between lines).
        """
        body: dict = {"text": text, "speed": speed}
        if caption is not None:
            body["caption"] = caption
        if ref_wav is not None:
            body["ref_wav"] = ref_wav
        if num_steps is not None:
            body["num_steps"] = num_steps
        if seed is not None:
            body["seed"] = seed
        r = self._client.post(f"{self.endpoint}/synthesize", json=body)
        if r.status_code != 200:
            raise IrodoriTTSError(f"{r.status_code}: {r.text[:400]}")
        wav_bytes = r.content

        out_path.parent.mkdir(parents=True, exist_ok=True)
        if out_path.suffix.lower() == ".wav":
            out_path.write_bytes(wav_bytes)
            return out_path

        tmp_wav = out_path.with_suffix(".tmp.wav")
        tmp_wav.write_bytes(wav_bytes)
        cmd = ["ffmpeg", "-y", "-i", str(tmp_wav)]
        if gap_sec and gap_sec > 0:
            # Append trailing silence so the next narration line doesn't begin
            # the instant this one ends (gives the video a natural pause/間).
            cmd += ["-af", f"apad=pad_dur={gap_sec}"]
        cmd += ["-c:a", "libmp3lame", "-b:a", "192k", str(out_path)]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
        finally:
            tmp_wav.unlink(missing_ok=True)
        return out_path

    def close(self) -> None:
        self._client.close()


_DEFAULT: IrodoriTTSClient | None = None


def default_client() -> IrodoriTTSClient:
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = IrodoriTTSClient()
    return _DEFAULT


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--text", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--caption", default=None)
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--ref-wav", default=None, help="Anchor clip path (server host) to clone timbre from.")
    p.add_argument("--seed", type=int, default=None)
    args = p.parse_args()

    c = default_client()
    print(f"server: {c.health()}")
    out = c.synthesize(args.text, args.out, caption=args.caption, speed=args.speed,
                       ref_wav=args.ref_wav, seed=args.seed)
    print(f"wrote: {out}")
