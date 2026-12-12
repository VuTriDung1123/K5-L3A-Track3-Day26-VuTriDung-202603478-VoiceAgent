"""Provider STT/TTS miễn phí không cần API key để dùng kèm OpenRouter LLM.

- ``GoogleWebSTTService``: nhận dạng giọng nói tiếng Việt qua SpeechRecognition (Google Web Speech).
- ``GTTSService``: tổng hợp giọng nói tiếng Việt qua gTTS + giải mã MP3 -> PCM bằng PyAV.
"""

from __future__ import annotations

import asyncio
import io
from collections.abc import AsyncGenerator

from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame, TTSAudioRawFrame
from pipecat.services.settings import STTSettings, TTSSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.services.tts_service import TTSService
from pipecat.utils.time import time_now_iso8601

STT_LOCALE_MAP = {
    "vi": "vi-VN",
    "en": "en-US",
}


class GoogleWebSTTService(SegmentedSTTService):
    """Segmented STT sử dụng Google Web Speech API (miễn phí, không cần API key)."""

    def __init__(self, *, language: str = "vi", sample_rate: int | None = None, **kwargs):
        super().__init__(
            sample_rate=sample_rate,
            ttfs_p99_latency=0.9,
            settings=STTSettings(model="web-speech", language=language),
            **kwargs,
        )
        self._locale = STT_LOCALE_MAP.get(language, language)

    def _recognize_sync(self, wav_bytes: bytes) -> str:
        import speech_recognition as sr

        recognizer = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio_data = recognizer.record(source)
        try:
            return recognizer.recognize_google(audio_data, language=self._locale).strip()
        except sr.UnknownValueError:
            return ""

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        try:
            await self.start_processing_metrics()
            text = await asyncio.to_thread(self._recognize_sync, audio)
            await self.stop_processing_metrics()
            if text:
                logger.debug("GoogleWebSTT: [{}]", text)
                yield TranscriptionFrame(text, self._user_id, time_now_iso8601())
            else:
                logger.debug("GoogleWebSTT: không nghe rõ đoạn âm thanh")
        except Exception as exc:
            logger.error("GoogleWebSTT error: {}", exc)
            yield ErrorFrame(error=f"GoogleWebSTT error: {exc}")


class GTTSService(TTSService):
    """TTS tiếng Việt miễn phí dùng gTTS và giải mã MP3 -> PCM 16-bit mono bằng PyAV."""

    def __init__(
        self,
        *,
        language: str = "vi",
        slow: bool = False,
        sample_rate: int = 24000,
        **kwargs,
    ):
        super().__init__(
            sample_rate=sample_rate,
            push_start_frame=True,
            push_stop_frames=True,
            settings=TTSSettings(model="gtts", voice=language, language=language),
            **kwargs,
        )
        self._language = language
        self._slow = slow

    def _synthesize_pcm_sync(self, text: str, target_rate: int) -> bytes:
        import av
        from gtts import gTTS

        buf = io.BytesIO()
        gTTS(text=text, lang=self._language, slow=self._slow).write_to_fp(buf)
        buf.seek(0)
        container = av.open(buf)
        resampler = av.AudioResampler(format="s16", layout="mono", rate=target_rate)
        pcm = bytearray()
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                pcm.extend(bytes(resampled.planes[0]))
        return bytes(pcm)

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        clean = (text or "").strip()
        if not clean:
            return
        try:
            await self.start_ttfb_metrics()
            await self.start_tts_usage_metrics(clean)
            rate = self.sample_rate or 24000
            pcm = await asyncio.to_thread(self._synthesize_pcm_sync, clean, rate)
            await self.stop_ttfb_metrics()
            chunk_size = max(self.chunk_size, 1024)
            # Đảm bảo cắt chẵn theo mẫu 16-bit (2 byte/mẫu).
            if chunk_size % 2:
                chunk_size += 1
            for offset in range(0, len(pcm), chunk_size):
                chunk = pcm[offset : offset + chunk_size]
                if chunk:
                    yield TTSAudioRawFrame(chunk, rate, 1, context_id=context_id)
        except Exception as exc:
            logger.error("GTTSService error: {}", exc)
            yield ErrorFrame(error=f"GTTSService error: {exc}")
