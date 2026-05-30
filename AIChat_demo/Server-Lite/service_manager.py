import queue
import threading
import json
import yaml

from services.vad_service import VADService
from services.asr_service import ASRService
from services.chat_service import ChatService
from services.tts_service import TTSService
from services.intent_service import IntentService
from tools.audio_processor import AudioProcessor
from tools.registry import global_registry
from threads.task_manager import TaskManager
from tools.logger import logger


class ServiceManager:
    def __init__(self, config_path="config.yaml"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        asr_key = self.config['asr']['api_key']
        llm_key = self.config['llm'].get('api_key') or asr_key
        tts_key = self.config['tts'].get('api_key') or asr_key

        self.audio_processor = AudioProcessor()
        self.vad_service = VADService()
        self.asr_service = ASRService(api_key=asr_key)
        self.chat_service = ChatService(
            provider=self.config['llm']['provider'],
            model=self.config['llm']['model'],
            api_key=llm_key,
            system_prompt=self.config['llm'].get('system_prompt', '你是桌面机器人Echo，请简短回复。')
        )
        self.tts_service = TTSService(
            provider=self.config['tts']['provider'],
            voice=self.config['tts']['voice'],
            api_key=tts_key
        )
        self.intent_service = IntentService(
            registry=global_registry,
            provider=self.config['llm']['provider'],
            model=self.config['intent'].get('model', self.config['llm']['model']),
            api_key=llm_key
        )

        self.is_vad = False
        self.tts_text_queue = queue.Queue()
        self.audio_queue = queue.Queue()
        self.ws_send_queue = queue.Queue()
        self.stop_event = threading.Event()
        self.task_manager = TaskManager()

        # Register default intents
        global_registry.register_function("continue_chat", "继续聊天", {}, lambda: "继续聊天")
        global_registry.register_function("exit_chat", "结束对话", {}, lambda: "再见")

    def reset_services(self):
        self.is_vad = False
        self.vad_service.reset()
        self.asr_service.reset()
        self.chat_service.clear()

    def tts_on_data(self, data: bytes):
        self.audio_queue.put(data)

    def tts_on_complete(self):
        msg = {"type": "tts", "state": "end"}
        self.ws_send_queue.put(json.dumps(msg))

    def chat_start_task(self, text: str):
        """Process recognized text: intent -> chat -> TTS."""
        import datetime
        now = datetime.datetime.now().strftime("%Y年%m月%d日 %H:%M")
        self.chat_service.messages[0]["content"] = (
            self.config['llm'].get('system_prompt', '你是桌面机器人Echo，请简短回复。')
            + f"\n当前时间：{now}"
        )
        # 1. Intent detection
        function_calls = self.intent_service.detect_intent(text)
        history_list = []

        for fc in function_calls:
            if "function_call" in fc and "name" in fc["function_call"]:
                name = fc["function_call"]["name"]
                logger.info(f"[Intent] {name}")

                if name == "continue_chat":
                    pass
                elif name == "exit_chat":
                    response = {"type": "chat", "dialogue": "end"}
                    self.ws_send_queue.put(json.dumps(response))
                else:
                    self.ws_send_queue.put(json.dumps(fc))
                    history_list.append(
                        [{"role": "user", "content": f"函数调用: {fc}"},
                         {"role": "assistant", "content": "函数调用完成"}]
                    )

        # 2. Setup TTS callbacks
        self.tts_service.set_callbacks(on_data=self.tts_on_data, on_complete=self.tts_on_complete)

        # 3. Stream LLM response -> buffer sentences -> TTS
        sentence_buffer = ''
        sentence_delimiters = {'。', '！', '？', '；', '\n', '.', '!', '?', '，', ','}

        for text_chunk in self.chat_service.generate_response_stream(text, history=history_list):
            if text_chunk and text_chunk != -1:
                sentence_buffer += text_chunk
                # Check if we have a complete sentence
                if any(d in sentence_buffer for d in sentence_delimiters):
                    if len(sentence_buffer) >= 2:
                        self.tts_service.synthesize(sentence_buffer)
                        sentence_buffer = ''

        # Flush remaining text
        if sentence_buffer.strip():
            self.tts_service.synthesize(sentence_buffer)

        # 4. Close TTS
        self.tts_service.close()
