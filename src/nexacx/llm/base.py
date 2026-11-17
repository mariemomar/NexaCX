from abc import ABC , abstractmethod
from pydantic import BaseModel
from typing import Optional , List , Dict , Any, Type


class LLMResponse(BaseModel):
    content: Optional[str]
    tool_calls : Optional[List[Dict[str , Any]]] = None
    promt_tokens : int = 0
    completions_tokens : int = 0
    total_tokens:int = 0
    model:str

class LLMInterface(ABC):
    @abstractmethod
    async def generate(
        self, 
        messages:List[Dict[str , str]],
        system_prompt:Optional[str] = None,
        tools:Optional[List[Dict[str,Any]]] = None,
        response_format:Optional[Type[BaseModel]] = None,
        temperature: float = 0.7,
        timeout:float = 30.0

    )->LLMResponse:
        pass