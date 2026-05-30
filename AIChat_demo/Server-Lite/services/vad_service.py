import numpy as np
from tools.logger import logger


class VADService:
    """Energy-based VAD. No native dependencies required."""

    def __init__(self, sample_rate=16000, frame_duration_ms=40,
                 max_buffer_ms=15000, no_speech_timeout_ms=3000,
                 post_speech_buffer_ms=500, energy_threshold=100):
        self.sample_rate = sample_rate
        self.frame_duration_ms = frame_duration_ms
        self.max_buffer_ms = max_buffer_ms
        self.no_speech_timeout_ms = no_speech_timeout_ms
        self.post_speech_buffer_ms = post_speech_buffer_ms
        self.energy_threshold = energy_threshold
        self.reset()

    def reset(self):
        self.audio_buffer = np.array([], dtype=np.int16)
        self.total_audio_ms = 0
        self.last_speech_ms = -1
        self.speech_started = False
        self.is_speaking = False

    def process_audio_frame(self, audio_frame: np.ndarray) -> int:
        """
        Returns:
            0 - normal, continue
            1 - speech ended
            2 - no speech detected (timeout)
            3 - buffer full
        """
        self.audio_buffer = np.concatenate((self.audio_buffer, audio_frame))
        self.total_audio_ms = len(self.audio_buffer) * 1000 // self.sample_rate

        if self.total_audio_ms > self.max_buffer_ms:
            logger.info("VAD: buffer full (%d ms)", self.total_audio_ms)
            return 3

        # Energy detection
        rms = np.sqrt(np.mean(audio_frame.astype(np.float32) ** 2))
        is_speech = rms > self.energy_threshold

        if is_speech and not self.speech_started:
            logger.info("VAD: speech detected, energy=%.1f (threshold=%d)", rms, self.energy_threshold)

        if is_speech:
            self.is_speaking = True
            self.speech_started = True
            self.last_speech_ms = self.total_audio_ms
        else:
            self.is_speaking = False

        # No speech ever detected and timeout
        if not self.speech_started and self.total_audio_ms > self.no_speech_timeout_ms:
            logger.info("VAD: no speech for %d ms", self.total_audio_ms)
            return 2

        # Speech ended (silence after speech)
        if self.speech_started and not self.is_speaking and self.last_speech_ms > 0:
            silence_duration = self.total_audio_ms - self.last_speech_ms
            if silence_duration > self.post_speech_buffer_ms:
                if self.last_speech_ms > 500:
                    logger.info("VAD: speech ended at %d ms", self.last_speech_ms)
                    return 1
                else:
                    self.reset()

        return 0