import asyncio
import io
import subprocess
import edge_tts
from tools.logger import logger

# Optional: CosyVoice via DashScope
try:
    from dashscope.audio.tts_v2 import SpeechSynthesizer, AudioFormat, ResultCallback
    HAS_COSYVOICE = True
except ImportError:
    HAS_COSYVOICE = False


class TTSService:
    def __init__(self, provider: str, voice: str, api_key: str = ""):
        self.provider = provider
        self.voice = voice
        self.api_key = api_key
        self._on_data = None
        self._on_complete = None
        self._synthesizer = None

    def set_callbacks(self, on_data=None, on_complete=None):
        self._on_data = on_data
        self._on_complete = on_complete

        if self.provider == "cosyvoice" and HAS_COSYVOICE:
            self._setup_cosyvoice()

    def synthesize(self, text: str):
        """Synthesize text to PCM audio. Calls on_data with PCM chunks."""
        if self.provider == "edge-tts":
            self._synthesize_edge_tts(text)
        elif self.provider == "cosyvoice":
            self._synthesize_cosyvoice(text)

    def close(self):
        if self.provider == "cosyvoice" and self._synthesizer:
            try:
                self._synthesizer.streaming_complete()
            except Exception:
                pass
        if self._on_complete:
            self._on_complete()

    def _synthesize_edge_tts(self, text: str):
        """Use edge-tts to synthesize text, convert mp3 to PCM-16kHz."""
        loop = asyncio.new_event_loop()
        try:
            audio_data = loop.run_until_complete(self._edge_tts_generate(text))
            if audio_data and self._on_data:
                pcm_data = self._mp3_to_pcm(audio_data)
                # Send in chunks to avoid large single writes
                chunk_size = 16000 * 2  # 1 second of PCM at a time
                for i in range(0, len(pcm_data), chunk_size):
                    self._on_data(pcm_data[i:i + chunk_size])
        except Exception as e:
            logger.error(f"Edge TTS error: {e}")
        finally:
            loop.close()

    async def _edge_tts_generate(self, text: str) -> bytes:
        """Generate audio bytes from edge-tts."""
        communicate = edge_tts.Communicate(text, self.voice)
        audio_bytes = b''
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]
        return audio_bytes

    def _mp3_to_pcm(self, mp3_data: bytes) -> bytes:
        """Convert mp3 bytes to PCM 16kHz mono 16-bit using ffmpeg."""
        try:
            process = subprocess.run(
                ['ffmpeg', '-i', 'pipe:0', '-f', 's16le', '-ar', '16000', '-ac', '1', 'pipe:1'],
                input=mp3_data, capture_output=True, timeout=30
            )
            if process.returncode == 0:
                return process.stdout
            else:
                logger.error(f"ffmpeg error: {process.stderr.decode()[:200]}")
                return b''
        except Exception as e:
            logger.error(f"mp3 to pcm conversion failed: {e}")
            return b''

    def _setup_cosyvoice(self):
        if not HAS_COSYVOICE:
            logger.error("CosyVoice not available, dashscope.audio.tts_v2 not installed")
            return

        import dashscope
        dashscope.api_key = self.api_key

        callback = self._CosyVoiceCallback(self._on_data, self._on_complete)
        self._synthesizer = SpeechSynthesizer(
            model="cosyvoice-v1",
            voice=self.voice if self.voice != "zh-CN-XiaoxiaoNeural" else "longxiaochun",
            format=AudioFormat.PCM_16000HZ_MONO_16BIT,
            callback=callback
        )
        try:
            self._synthesizer.streaming_call('')
        except Exception:
            pass

    def _synthesize_cosyvoice(self, text: str):
        if self._synthesizer and text:
            try:
                self._synthesizer.streaming_call(text)
            except Exception as e:
                logger.error(f"CosyVoice TTS error: {e}")

    class _CosyVoiceCallback(ResultCallback if HAS_COSYVOICE else object):
        def __init__(self, on_data=None, on_complete=None):
            self._on_data = on_data
            self._on_complete = on_complete

        def on_open(self):
            pass

        def on_complete(self):
            if self._on_complete:
                self._on_complete()

        def on_error(self, message):
            logger.error(f"CosyVoice error: {message}")

        def on_close(self):
            pass

        def on_data(self, data: bytes):
            if self._on_data:
                self._on_data(data)
