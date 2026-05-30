import asyncio
import websockets
import json
from handle.text_handler import TextHandler
from handle.audio_handler import AudioHandler
from handle.auth_handler import AuthHandler
from tools.logger import logger


class WebSocketServer:
    def __init__(self, host, port, access_token, service_manager):
        self.host = host
        self.port = port
        self.service_manager = service_manager
        self.text_handler = TextHandler(service_manager)
        self.audio_handler = AudioHandler(service_manager)
        self.auth_handler = AuthHandler(access_token)

    async def process_send_queue(self, websocket):
        while True:
            try:
                if not self.service_manager.ws_send_queue.empty():
                    data = self.service_manager.ws_send_queue.get_nowait()
                    await websocket.send(data)
                else:
                    await asyncio.sleep(0.05)
            except Exception as e:
                logger.error(f"Send queue error: {e}")
                break

    async def handle_client(self, websocket, path=None):
        logger.info("Client connected")
        process_task = None
        try:
            process_task = asyncio.create_task(self.process_send_queue(websocket))
            headers = websocket.request.headers

            if not self.auth_handler.authenticate(headers):
                await websocket.send(json.dumps({"type": "auth", "message": "Authentication failed"}))
                await websocket.close(reason="Authentication failed")
                return

            await websocket.send(json.dumps({"type": "auth", "message": "Client authenticated"}))

            async for message in websocket:
                if isinstance(message, bytes):
                    await self.audio_handler.handle_audio_message(message)
                else:
                    data = json.loads(message)
                    await self.text_handler.handle_text_message(data)

        except websockets.exceptions.ConnectionClosed as e:
            logger.warning(f"Connection closed: {e}")
        finally:
            if process_task:
                process_task.cancel()
            self.service_manager.reset_services()
            logger.info("Client disconnected")

    async def start_server(self):
        async with websockets.serve(self.handle_client, self.host, self.port, ping_interval=None, ping_timeout=None):
            logger.info(f"Server-Lite started on {self.host}:{self.port}")
            await asyncio.Future()
