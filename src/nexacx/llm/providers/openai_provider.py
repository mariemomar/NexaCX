from src.nexacx.llm import LLMInterface , LLMResponse

from openai import AsyncOpenAI , OpenAIError
from typing import Optional , List , Dict,Any, Type
from pydantic import BaseModel
import time  

class OpenAIProvider(LLMInterface):
    def __init__(self , api_key: str , model_name : str = "gpt-4o"):
        self.client = AsyncOpenAI(api_key=api_key)
        self.model_name = model_name

    async def generate(
            self,
            messages: List[Dict[str , str]],
            system_prompt : Optional[str] = None,
            tools: Optional[List[Dict[str , Any]]] = None,
            response_format: Optional[Type[BaseModel]] = None,
            temperature : float = 0.7,
            timeout : float = 30.0

    ) -> LLMResponse:
        formatted_messages = []
        if system_prompt:
            formatted_messages.append({
                "role" : "system",
                "content": system_prompt
            })
        formatted_messages.extend(messages)

        kwargs : Dict[str , Any]  = {
            "model" : self.model_name , 
            "messages" : formatted_messages , 
            "temperature": temperature
        }

        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        if response_format:
            kwargs["response_format"] =response_format

        try:
            start_time = time.time()
            response = await self.client.chat.completions.create(**kwargs , timeout=timeout)

            message = response.choices[0].message
            usage = response.usage

            extracted_tool_calls = None
            if message.tool_calls:
                extracted_tool_calls = [
                    {
                        "id" : tc.id,
                        "name" : tc.function.name,
                        "arguments" : tc.function.arguments
                    }
                    for tc in message.tool_calls
                ]

            return LLMResponse(
                content = message , 
                tool_calls = extracted_tool_calls , 
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total
            )
        except OpenAIError as e:
            # Map to custom domain exception or handle gracefully
            raise RuntimeError(f"OpenAI Provider Error: {str(e)}")
        except TimeoutError:
            raise TimeoutError("LLM generation request timed out.")






