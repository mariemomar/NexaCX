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

        try :
            response = await self.client.chat(
                model=self.model_name,
                message=message_str,
                chat_history=chat_history if chat_history else None,
                preamble=system_prompt,
                temperature=temperature
            )

            # Extract token usage safely if returned by client SDK
            meta = getattr(response, "meta", None)
            billed_units = getattr(meta, "billed_units", None)

            prompt_toks = getattr(billed_units, "input_tokens", 0) or 0
            completion_toks = getattr(billed_units, "output_tokens", 0) or 0

            return LLMResponse(
                content=response.text,
                tool_calls=None, # Map Cohere tools if needed
                prompt_tokens=prompt_toks,
                completion_tokens=completion_toks,
                total_tokens=prompt_toks + completion_toks,
                model=self.model_name
            )
        except Exception as e:
            raise RuntimeError(f"Cohere Provider Error: {str(e)}")

        
