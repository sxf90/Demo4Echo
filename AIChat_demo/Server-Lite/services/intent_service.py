import json
from typing import Dict, Any, List
from services.chat_service import ChatService
from tools.registry import FunctionRegistry
from tools.logger import logger


class IntentService:
    def __init__(self, registry: FunctionRegistry, provider: str, model: str, api_key: str):
        self.registry = registry
        self.chat = ChatService(provider=provider, model=model, api_key=api_key,
                                system_prompt="")

    def _generate_prompt(self) -> str:
        tools_info = json.dumps(self.registry.get_registered_tools(), ensure_ascii=False, indent=2)
        return (
            "你是一个意图识别助手。分析用户的话，判断意图属于以下哪一类：\n"
            f"工具列表:\n{tools_info}\n\n"
            "规则:\n"
            "- 只返回纯JSON\n"
            "- 多个意图返回JSON数组\n"
            "- 不要重复意图\n"
            "- 无明确意图返回 {\"function_call\": {\"name\": \"continue_chat\"}}\n"
        )

    def detect_intent(self, user_input: str) -> List[Dict[str, Any]]:
        self.chat.clear()
        self.chat.messages[0]["content"] = self._generate_prompt()

        try:
            response = self.chat.generate_response(user_input)
            if isinstance(response, str):
                if response.startswith("```json"):
                    response = response.strip("```json").strip()
                elif response.startswith("```"):
                    response = response.strip("```").strip()
                response = json.loads(response)

            if isinstance(response, dict):
                response = [response]

            for fc in response:
                if "function_call" in fc and "arguments" in fc["function_call"]:
                    args = fc["function_call"]["arguments"]
                    if isinstance(args, str):
                        fc["function_call"]["arguments"] = json.loads(args)

            return response
        except (json.JSONDecodeError, Exception) as e:
            logger.error(f"Intent detection failed: {e}")
            return [{"function_call": {"name": "continue_chat"}}]
