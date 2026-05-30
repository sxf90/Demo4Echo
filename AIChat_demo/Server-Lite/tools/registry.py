from typing import Dict, Any, List, Callable, Optional
from pydantic import BaseModel, create_model, ValidationError


class FunctionRegistry:
    def __init__(self):
        self.registered_functions = {}
        self.real_functions = {}

    def register_function(self, function_name: str, description: str, parameters: Dict[str, str], impl: Callable = None):
        if not isinstance(parameters, dict):
            raise ValueError("参数结构必须是字典")

        params_model = create_model(
            function_name + 'Params',
            **{k: (Optional[str], None) for k in parameters.keys()}
        )

        self.registered_functions[function_name] = {
            'description': description,
            'arguments': parameters,
            'params_model': params_model
        }
        if impl:
            self.real_functions[function_name] = impl

    def get_registered_tools(self) -> List[Dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": info["description"],
                    "arguments": {k: v for k, v in info["arguments"].items()}
                }
            }
            for name, info in self.registered_functions.items()
        ]

    def execute_function(self, function_call: Dict[str, Any]) -> Any:
        func_name = function_call["function_call"]['name']
        args = function_call["function_call"].get('arguments', {})
        if func_name not in self.real_functions:
            raise ValueError(f"未找到实际函数实现: {func_name}")
        params_model = self.registered_functions[func_name]['params_model']
        str_args = {k: str(v) for k, v in args.items()}
        try:
            validated_args = params_model(**str_args)
        except ValidationError as e:
            raise ValueError(f"参数校验失败: {e}")
        return self.real_functions[func_name](**validated_args.dict())


global_registry = FunctionRegistry()
