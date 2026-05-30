from tools.logger import logger


class AuthHandler:
    def __init__(self, access_token: str, device_id: str = None, protocol_version: int = 2):
        self.access_token = access_token
        self.device_id = device_id
        self.protocol_version = protocol_version

    def authenticate(self, headers: dict) -> bool:
        auth_token = headers.get("Authorization", "").replace("Bearer ", "")
        client_protocol_version = headers.get("Protocol-Version")

        if auth_token != self.access_token:
            logger.error("Authentication failed: Invalid access token")
            return False

        if client_protocol_version != str(self.protocol_version):
            logger.error("Authentication failed: Invalid protocol version")
            return False

        logger.info("Authentication successful")
        return True
