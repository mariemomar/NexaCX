from src.nexacx.llm import LLMInterface , LLMResponse

import cohere
from typing import Optional , List , Dict , Any , Type
from pydantic import BaseModel

class CohereProvider(LLMInterface):
    def __init__(self , api_key:str , model_name:str):
        self.client = cohere.AsyncClient(api_key = api_key)
        self.model_name = model_name

    async def generate(
            self, 
            messages : List[Dict[str , str]],
            system_prompt : Optional[str] = None,
            tools: Optional[List[Dict[str , Any]]] = None , 
            response_format : Optional[Type[BaseModel]] = None ,
            temperature : float = 0.7 , 
            timeout : float = 30.0
    ) -> LLMResponse :

        # check if there tools, system prompt , respone_format

        chat_history = []
        message_str = messages[-1]["content"] if messages else ""

        for msg in messages[:-1]:
            role = "USER" if msg["role"] == "user" else "CHATBOT"
            chat_history.append({"role": role, "message": msg["content"]})

        chat_kwargs = {
            "model" : self.model_name,
            "message" : message_str,
            "chat_history" : chat_history if chat_history else None,
            "preamble" : system_prompt,
            "temperature" : temperature,
        }
        if tools:
            chat_kwargs["tools"] = self._convert_tools(tools)


        try :
            response = await self.client.chat(**chat_kwargs)
            # print("========== COHERE DEBUG ==========")
            # print("Model:", self.model_name)
            # print("Response text:", response.text)
            # print("Tool calls:", response.tool_calls)
            # print("Finish reason:", response.finish_reason)
            # print("Chat history:", response.chat_history)
            # print("==================================")

            # Extract token usage safely if returned by client SDK
            meta = getattr(response, "meta", None)
            billed_units = getattr(meta, "billed_units", None)

            prompt_toks = getattr(billed_units, "input_tokens", 0) or 0
            completion_toks = getattr(billed_units, "output_tokens", 0) or 0

            raw_tool_calls = getattr(response, "tool_calls", None) or []

            normalized_tool_calls = []

            for index, call in enumerate(raw_tool_calls):
                normalized_tool_calls.append({
                    "id": f"cohere_{index}",
                    "name": call.name,
                    "arguments": call.parameters
                })
            print("tool name from cohere provider--->" , normalized_tool_calls)

            return LLMResponse(
                content=response.text or "",
                tool_calls=normalized_tool_calls or None,
                prompt_tokens=prompt_toks,
                completion_tokens=completion_toks,
                total_tokens=prompt_toks + completion_toks,
                model=self.model_name
            )
        except Exception as e:
            raise RuntimeError(f"Cohere Provider Error: {str(e)}")

    def _convert_tools(self, tools):
        cohere_tools = []

        for tool in tools:
            function = tool["function"]

            properties = function["parameters"].get("properties", {})
            required_fields = function["parameters"].get("required", [])

            parameter_definitions = {}

            for param_name, param_info in properties.items():
                json_type = param_info.get("type", "string")

                type_mapping = {
                    "string": "str",
                    "integer": "int",
                    "number": "float",
                    "boolean": "bool"
                }

                parameter_definitions[param_name] = {
                    "type": type_mapping.get(json_type, "str"),
                    "description": param_info.get("description", ""),
                    "required": param_name in required_fields
                }

            cohere_tools.append({
                "name": function["name"],
                "description": function.get("description", ""),
                "parameter_definitions": parameter_definitions
            })

        return cohere_tools

            
