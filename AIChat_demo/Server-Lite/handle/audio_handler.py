import numpy as np
import json
from tools.logger import logger


class AudioHandler:
    def __init__(self, service_manager):
        self.service_manager = service_manager
        self._frame_count = 0

    async def handle_audio_message(self, msg):
        bin_protocol = self.service_manager.audio_processor.unpack_bin_frame(msg)
        if bin_protocol and self.service_manager.is_vad is False:
            protocol_version, type_id, payload = bin_protocol
            if type_id == 0:
                pcm_data = self.service_manager.audio_processor.decode_audio(payload)
                audio_array = np.frombuffer(pcm_data, dtype=np.int16)

                # Debug: log audio stats every 25 frames (~1 second)
                self._frame_count += 1
                if self._frame_count % 25 == 1:
                    rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
                    logger.info(f"Audio frame: len={len(audio_array)}, rms={rms:.1f}, max={np.max(np.abs(audio_array))}")

                vad_result = self.service_manager.vad_service.process_audio_frame(audio_array)

                if vad_result == 0:
                    self.service_manager.asr_service.add_audio_buffer(pcm_data)
                elif vad_result == 1 or vad_result == 3:
                    self.service_manager.is_vad = True
                    self.service_manager.asr_service.add_audio_buffer(pcm_data)
                    logger.info(f"ASR: starting recognition, buffer size={len(self.service_manager.asr_service.audio_buffer)}")
                    asr_text = self.service_manager.asr_service.generate_text()
                    logger.info(f"ASR: result = '{asr_text}'")
                    if asr_text:
                        self.service_manager.task_manager.submit_task(
                            self.service_manager.chat_start_task, asr_text
                        )
                        res = {"type": "asr", "text": asr_text}
                        logger.info(f"ASR: {asr_text}")
                        self.service_manager.ws_send_queue.put(json.dumps(res))
                    else:
                        res = {"type": "vad", "state": "no_speech"}
                        self.service_manager.ws_send_queue.put(json.dumps(res))
                elif vad_result == 2:
                    self.service_manager.is_vad = True
                    res = {"type": "vad", "state": "no_speech"}
                    logger.info("VAD: no speech")
                    self.service_manager.ws_send_queue.put(json.dumps(res))
