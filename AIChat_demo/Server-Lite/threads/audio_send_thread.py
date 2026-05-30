import threading
import queue
from tools.logger import logger


class AudioSendThread(threading.Thread):
    def __init__(self, service_manager):
        super().__init__(daemon=True)
        self.service_manager = service_manager

    def run(self):
        remain_data = b''
        while not self.service_manager.stop_event.is_set():
            try:
                audio_data = self.service_manager.audio_queue.get(timeout=1)
                if isinstance(audio_data, bytes):
                    samples_per_frame = int(self.service_manager.audio_processor.frame_duration_ms * self.service_manager.audio_processor.sample_rate / 1000) * 2
                    audio_data = remain_data + audio_data
                    remain_data = b''
                    for i in range(0, len(audio_data), samples_per_frame):
                        frame_slice = audio_data[i:i + samples_per_frame]
                        if len(frame_slice) == samples_per_frame:
                            opus_data = self.service_manager.audio_processor.encode_audio(frame_slice)
                            if opus_data:
                                bin_data = self.service_manager.audio_processor.pack_bin_frame(
                                    type=0, version=2, payload=opus_data
                                )
                                self.service_manager.ws_send_queue.put(bin_data)
                        else:
                            remain_data = frame_slice
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"AudioSendThread error: {e}")
