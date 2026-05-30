from tools.logger import logger
from tools.registry import global_registry


class TextHandler:
    def __init__(self, service_manager):
        self.service_manager = service_manager

    async def handle_text_message(self, data: dict):
        msg_type = data.get('type')

        if msg_type == 'hello':
            audio_params = data.get('audio_params', {})
            logger.info(f"Hello message: {audio_params}")

        elif msg_type == 'functions_register':
            functions = data.get('functions', [])
            if isinstance(functions, list):
                self._register_functions(functions)

        elif msg_type == 'state':
            state = data.get('state')
            if state == 'idle':
                self.service_manager.reset_services()
                logger.info("Client idle, services reset")
            elif state == 'listening':
                self.service_manager.is_vad = False
                self.service_manager.vad_service.reset()
                self.service_manager.asr_service.reset()
                logger.info("Client listening")
            elif state == 'thinking':
                logger.info("Client thinking")
            elif state == 'speaking':
                logger.info("Client speaking")

    def _register_functions(self, functions: list):
        for func in functions:
            try:
                name = func.get('name')
                description = func.get('description', '')
                arguments = func.get('arguments', {})
                if name and isinstance(arguments, dict):
                    global_registry.register_function(name, description, arguments)
                    logger.info(f"Registered function: {name}")
            except Exception as e:
                logger.error(f"Function registration error: {e}")
