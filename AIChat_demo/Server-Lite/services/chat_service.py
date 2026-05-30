import dashscope
from openai import OpenAI
from tools.logger import logger


class ChatService:
    def __init__(self, provider: str, model: str, api_key: str, system_prompt: str):
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.system_prompt = system_prompt
        self.messages = [{"role": "system", "content": system_prompt}]

        if provider == "deepseek":
            self.client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
        elif provider == "dashscope":
            dashscope.api_key = api_key
            self.client = None

    def clear(self):
        self.messages = [{"role": "system", "content": self.system_prompt}]

    def generate_response_stream(self, user_input: str, history=None):
        """Stream LLM response. Yields text chunks."""
        if history:
            for h in history:
                if isinstance(h, list):
                    for msg in h:
                        self.messages.append(msg)
                elif isinstance(h, dict):
                    self.messages.append(h)

        self.messages.append({"role": "user", "content": user_input})

        try:
            if self.provider == "deepseek":
                yield from self._stream_openai_compatible()
            elif self.provider == "dashscope":
                yield from self._stream_dashscope()
        except Exception as e:
            logger.error(f"LLM error: {e}")
            yield "抱歉，我暂时无法回复。"

    def _stream_openai_compatible(self):
        full_text = ''
        response = self.client.chat.completions.create(
            model=self.model,
            messages=self.messages,
            stream=True
        )
        for chunk in response:
            if chunk.choices[0].delta.content:
                text = chunk.choices[0].delta.content
                full_text += text
                yield text
        self.messages.append({"role": "assistant", "content": full_text})

    def _stream_dashscope(self):
        full_text = ''
        responses = dashscope.Generation.call(
            api_key=self.api_key,
            model=self.model,
            messages=self.messages,
            result_format='message',
            stream=True,
            incremental_output=True
        )
        for response in responses:
            if response["status_code"] == 200:
                for choice in response["output"]["choices"]:
                    text = choice["message"]["content"]
                    full_text += text
                    yield text
            else:
                logger.error(f"DashScope LLM error: {response['status_code']}")
                break
        self.messages.append({"role": "assistant", "content": full_text})

    def generate_response(self, user_input: str) -> str:
        """Non-streaming response for intent detection."""
        self.messages.append({"role": "user", "content": user_input})
        try:
            if self.provider == "deepseek":
                resp = self.client.chat.completions.create(
                    model=self.model, messages=self.messages, stream=False
                )
                content = resp.choices[0].message.content
            elif self.provider == "dashscope":
                resp = dashscope.Generation.call(
                    api_key=self.api_key, model=self.model,
                    messages=self.messages, result_format='message',
                    stream=False, incremental_output=False
                )
                if resp["status_code"] == 200:
                    content = resp["output"]["choices"][0]["message"]["content"]
                else:
                    content = "抱歉，我暂时无法回复。"
            self.messages.append({"role": "assistant", "content": content})
            return content
        except Exception as e:
            logger.error(f"LLM error: {e}")
            return "抱歉，我暂时无法回复。"
