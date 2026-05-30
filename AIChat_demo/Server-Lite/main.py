import asyncio
import yaml
from ws_server import WebSocketServer
from threads.audio_send_thread import AudioSendThread
from service_manager import ServiceManager
from tools.logger import logger


async def main():
    config_path = "config.yaml"

    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    service_manager = ServiceManager(config_path)

    audio_send_thread = AudioSendThread(service_manager)
    audio_send_thread.start()

    server_cfg = config['server']
    server = WebSocketServer(
        host=server_cfg.get('host', '0.0.0.0'),
        port=server_cfg.get('port', 8000),
        access_token=server_cfg.get('token', '123456'),
        service_manager=service_manager
    )

    try:
        await server.start_server()
    except KeyboardInterrupt:
        logger.info("Server shutting down...")
    finally:
        service_manager.stop_event.set()
        audio_send_thread.join(timeout=3)
        logger.info("Server stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
