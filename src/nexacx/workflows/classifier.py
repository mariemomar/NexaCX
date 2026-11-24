import json
from typing import Any
from src.nexacx.workflows.intent import IntentClassificationResult
from src.nexacx.llm.factory import LLMFactory
from src.nexacx.config import settings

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

        raw_content = self._extract_text(response)
        data = json.loads(raw_content)
        return IntentClassificationResult.model_validate(data)

    @staticmethod
    def _extract_text(response: Any) -> str:
        # Handle common SDK response shapes safely
        if hasattr(response, "message") and hasattr(response.message, "content"):
            first = response.message.content[0]
            return getattr(first, "text", str(first))
        if hasattr(response, "choices"):
            return response.choices[0].message.content or "{}"
        return str(response)