"""Speech recognition on this computer: faster-whisper with PhoWhisper (ADR-0012, point 4).

Used only to know WHEN each word is said. The Director's voice never leaves the machine, and the
recognized text is never shown as subtitles.
"""
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from app.core.config import settings
from app.video.align import HeardWord

Recognizer = Callable[[Path, int], list[HeardWord]]


class SpeechModelMissing(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _model():
    path = Path(settings.speech_model_path)
    if not (path / "model.bin").exists():
        raise SpeechModelMissing(
            f"Chưa có mô hình nhận dạng giọng nói ở {path}. Xem docs/06-content/tieu-chuan-dung-tdc.md."
        )
    from faster_whisper import WhisperModel

    return WhisperModel(str(path), device=settings.speech_device, compute_type="int8")


def _read_wav(path: Path):
    """16 kHz mono 16-bit WAV (made by render.extract_speech_audio) as float samples."""
    import wave

    import numpy as np

    with wave.open(str(path), "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000):
            raise ValueError("Cần tệp tiếng 16 kHz, một kênh.")
        data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def recognize(audio_path: Path, clip: int) -> list[HeardWord]:
    """Words with start and end seconds, from a 16 kHz mono WAV."""
    segments, _info = _model().transcribe(
        _read_wav(audio_path),
        language="vi",
        word_timestamps=True,
        vad_filter=True,  # skip non-speech, where the model would invent words
        vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 200},
        beam_size=5,
        condition_on_previous_text=False,
    )
    words: list[HeardWord] = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if text:
                words.append(HeardWord(text=text, clip=clip, start=float(w.start), end=float(w.end)))
    return words
