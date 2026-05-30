import numpy as np
import struct
import dashscope
from http import HTTPStatus
from dashscope import MultiModalConversation
from tools.logger import logger


class ASRService:
    def __init__(self, api_key: str):
        self.api_key = api_key
        dashscope.api_key = api_key
        self.audio_buffer = np.array([], dtype=np.int16)

    def reset(self):
        self.audio_buffer = np.array([], dtype=np.int16)

    def add_audio_buffer(self, pcm_data: bytes):
        audio_array = np.frombuffer(pcm_data, dtype=np.int16)
        self.audio_buffer = np.append(self.audio_buffer, audio_array)

    def generate_text(self) -> str:
        """Use Qwen-Audio for speech recognition."""
        if len(self.audio_buffer) == 0:
            return None

        import tempfile
        import os

        try:
            pcm_bytes = self.audio_buffer.astype(np.int16).tobytes()
            wav_data = self._pcm_to_wav(pcm_bytes)
            self.reset()

            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                f.write(wav_data)
                temp_path = f.name

            try:
                messages = [
                    {
                        "role": "user",
                        "content": [
                            {"audio": f"file://{temp_path}"},
                            {"text": "请直接输出这段语音的内容，不要加任何前缀、引号或说明。"}
                        ]
                    }
                ]

                response = MultiModalConversation.call(
                    model='qwen-audio-turbo',
                    messages=messages
                )

                if response.status_code == HTTPStatus.OK:
                    content = response.output.choices[0].message.content
                    if isinstance(content, list):
                        text = content[0].get('text', '') if content else ''
                    elif isinstance(content, str):
                        text = content
                    else:
                        text = str(content)

                    text = text.strip()
                    if text:
                        logger.info(f"ASR result: {text}")
                        return text
                    return None
                else:
                    logger.error(f"ASR error: {response.status_code} {response.message}")
                    return None
            finally:
                os.unlink(temp_path)

        except Exception as e:
            logger.error(f"ASR exception: {e}")
            self.reset()
            return None

    def _pcm_to_wav(self, pcm_data: bytes, sample_rate=16000, channels=1, bits_per_sample=16) -> bytes:
        data_size = len(pcm_data)
        header = struct.pack(
            '<4sI4s4sIHHIIHH4sI',
            b'RIFF',
            36 + data_size,
            b'WAVE',
            b'fmt ',
            16,
            1,
            channels,
            sample_rate,
            sample_rate * channels * bits_per_sample // 8,
            channels * bits_per_sample // 8,
            bits_per_sample,
            b'data',
            data_size
        )
        return header + pcm_data
