import json
from typing import Any
from src.nexacx.workflows.intent import IntentClassificationResult
from src.nexacx.llm.factory import LLMFactory
from src.nexacx.config import settings
import re

class StructuredIntentClassifier:
    """
    Wraps an async LLM client so `classify_intent_node` can call
    `await classifier.ainvoke(prompt)` and receive an `IntentClassificationResult`.
    """

    def __init__(self):
        self.llm_client = LLMFactory.get_provider(settings.LLM_PROVIDER)
        self._schema = IntentClassificationResult.model_json_schema()

    async def ainvoke(self, prompt: str) -> IntentClassificationResult:
        # Adapt this call to match your exact client's chat/completion signature
        response = await self.llm_client.generate(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a strict intent and entity classifier for a customer support system. "
                        "Return ONLY valid JSON matching the requested schema."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "IntentClassificationResult",
                    "schema": self._schema,
                },
            },
            temperature=0,
        )

        raw_text = self._extract_raw_text(response)
        json_str = self._strip_json_fences(raw_text)
        print("parsed json string from classifier:", json_str)
        data = json.loads(json_str)
        print("json data from classifier")
        return IntentClassificationResult.model_validate(data)

    @staticmethod
    def _extract_raw_text(response: Any) -> str:
    # 1. LangChain AIMessage / message-like object with `.content`
        if hasattr(response, "content") and isinstance(response.content, str):
            return response.content

        # 2. Cohere v2 chat response with `.message.content` list
        if hasattr(response, "message") and hasattr(response.message, "content"):
            content = response.message.content
            if isinstance(content, str):
                return content
            if isinstance(content, list) and content:
                first = content[0]
                if hasattr(first, "text"):
                    return first.text
                if isinstance(first, dict) and "text" in first:
                    return first["text"]

        # 3. OpenAI / Groq-style `.choices[0].message.content`
        if hasattr(response, "choices") and response.choices:
            msg = getattr(response.choices[0], "message", None)
            if msg and getattr(msg, "content", None):
                return msg.content

        # 4. Dict response fallback
        if isinstance(response, dict):
            if isinstance(response.get("content"), str):
                return response["content"]
            if isinstance(response.get("text"), str):
                return response["text"]

        return str(response)

    @staticmethod
    def _strip_json_fences(text: str) -> str:
        cleaned = text.strip()
        # Remove ```json ... ``` or ``` ... ``` fences if present
        cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\n?```\s*$", "", cleaned)
        return cleaned.strip()