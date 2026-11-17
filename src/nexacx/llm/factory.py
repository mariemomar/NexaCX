import os
from src.nexacx.llm.base import LLMInterface
from src.nexacx.config import settings
from src.nexacx.llm.providers import OpenAIProvider
from src.nexacx.llm.providers import CohereProvider
from typing import Optional

class LLMFactory:
    @staticmethod
    def get_provider(provider_name: Optional[str] = None) -> LLMInterface:
        name = (provider_name or os.getenv("LLM_PROVIDER", "openai")).lower()
        
        if name == "openai":
            api_key = settings.OPENAI_API_KEY
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is not set.")
            model = settings.OPENAI_MODEL
            return OpenAIProvider(api_key=api_key, model_name=model)
            
        elif name == "cohere":
            api_key = settings.COHERE_API_KEY
            if not api_key:
                raise ValueError("COHERE_API_KEY environment variable is not set.")
            model = settings.COHERE_MODEL
            return CohereProvider(api_key=api_key, model_name=model)
            
        else:
            raise ValueError(f"Unsupported LLM provider: {name}")