import asyncio
import json
from pathlib import Path
from typing import Any

from datasets import Dataset
from ragas import evaluate
from ragas.metrics import (
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)
from pathlib import Path
from cohere.errors.too_many_requests_error import TooManyRequestsError
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from ragas import evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.run_config import RunConfig
from langchain_groq import ChatGroq
from langchain_ollama import OllamaEmbeddings

from src.nexacx.config import settings
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore
from src.nexacx.rag.retrieve import KnowledgeRetrievalService
from src.nexacx.workflows.supporting_nodes import policy_node


DATASET_PATH = Path(__file__).resolve().parent / "dataset" / "rag_evaluation_dataset.jsonl"


def load_eval_rows(jsonl_path: str | Path, limit: int | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(jsonl_path).open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
            if limit is not None and len(rows) >= limit:
                break
    return rows


def extract_contexts(result: dict[str, Any]) -> list[str]:
    context_block = (
        result.get("retrieved_context")
        or result.get("context_block")
        or ""
    ).strip()

    if context_block:
        chunks = [
            part.strip()
            for part in context_block.split("\n\n---\n\n")
            if part.strip()
        ]
        if chunks:
            return chunks

    return [
        citation["snippet"]
        for citation in result.get("citations", [])
        if citation.get("snippet")
    ]


async def _evaluate_one(
    row: dict[str, Any],
    *,
    tenant_id: str,
    retrieval_service: KnowledgeRetrievalService,
    semaphore: asyncio.Semaphore,
    max_retries: int = 5,
) -> dict[str, Any]:
    question = row["question"]
    state: dict[str, Any] = {
        "tenant_id": tenant_id,
        "messages": [{"role": "user", "content": question}],
    }

    async with semaphore:
        for attempt in range(max_retries + 1):
            try:
                result = await policy_node(
                    state,
                    retrieval_service=retrieval_service,
                )
                break
            except TooManyRequestsError:
                if attempt == max_retries:
                    raise
                wait_s = 65.0 * (attempt + 1)
                print(
                    f"[429 retry] Row {row.get('id', '?')} hit Cohere limit; "
                    f"sleeping {wait_s:.0f}s (attempt {attempt + 1}/{max_retries})"
                )
                await asyncio.sleep(wait_s)

        # Extra buffer so rapid back-to-back rows don't burst at the top of the next minute
        await asyncio.sleep(12.0) # Rate limiting to avoid API throttling

    contexts = extract_contexts(result)
    answer = result.get("assistant_response") or ""
    retrieved_titles = {
        c.get("title", "") for c in result.get("citations", []) if c.get("title")
    }
    expected_sources = set(row.get("expected_source_documents") or [])
    source_doc_hit = bool(retrieved_titles & expected_sources) if expected_sources else True

    print(f"\nQuestion: {question}")
    print(f"Expected sources: {expected_sources}")

    for citation in result.get("citations", []):
        print({
            "title": citation.get("title"),
            "document_id": citation.get("document_id"),
            "section": citation.get("section"),
            "score": citation.get("relevance_score"),
        })
    
    return {
        "id": row.get("id", ""),
        "policy_topic": row.get("policy_topic", ""),
        "source_doc_hit": source_doc_hit,
        "question": question,
        "answer": answer,
        "contexts": contexts,
        "ground_truth": row.get("expected_answer", ""),
    }



async def run_evaluation(
    jsonl_path: str | Path,
    *,
    tenant_id: str,
    qdrant_store: QdrantKnowledgeStore,
    concurrency: int = 1,
    limit: int | None = None,
) -> None:
    rows = load_eval_rows(jsonl_path, limit=limit)
    if not rows:
        raise ValueError(f"No evaluation rows found in {jsonl_path}")

    # Instantiate once outside the per-row loop
    retrieval_service = KnowledgeRetrievalService(
        qdrant_store=qdrant_store,
        cohere_api_key=settings.COHERE_API_KEY,
        top_n=4,
        min_relevance_score=0.2,
    )

    semaphore = asyncio.Semaphore(concurrency)
    collected = await asyncio.gather(
        *[
            _evaluate_one(
                row,
                tenant_id=tenant_id,
                retrieval_service=retrieval_service,
                semaphore=semaphore,
            )
            for row in rows
        ]
    )

    ragas_dataset = Dataset.from_dict(
        {
            "question": [item["question"] for item in collected],
            "answer": [item["answer"] for item in collected],
            "contexts": [item["contexts"] for item in collected],
            "ground_truth": [item["ground_truth"] for item in collected],
        }
    )

    # 1. Instantiate your LangChain judge chat LLM and embeddings model
    judge_chat = ChatGroq(
        model="openai/gpt-oss-120b",
        api_key=settings.GROQ_API_KEY,
        temperature=0,
    )
    judge_emb = OllamaEmbeddings(model="mxbai-embed-large")

    # 2. Wrap them for Ragas
    ragas_llm = LangchainLLMWrapper(judge_chat)
    ragas_embeddings = LangchainEmbeddingsWrapper(judge_emb)

    # 3. Pass them into evaluate(...)
    answer_relevancy.strictness = 1
    results = evaluate(
        dataset=ragas_dataset,
        metrics=[
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
        ],
        llm=ragas_llm,
        embeddings=ragas_embeddings,
        run_config=RunConfig(max_workers=1, timeout=120, max_retries=5),
    )

    print("=== Aggregate Ragas Scores ===")
    print(results)

    df = results.to_pandas()
    df["id"] = [item["id"] for item in collected]
    df["policy_topic"] = [item["policy_topic"] for item in collected]
    df["source_doc_hit"] = [item["source_doc_hit"] for item in collected]

    print("\n=== Source Doc Hit Rate ===")
    print(f"{df['source_doc_hit'].mean():.2%}")

    print("\n=== Lowest Faithfulness Rows ===")
    print(
        df.sort_values("faithfulness", ascending=True)[
            ["id", "policy_topic", "source_doc_hit", "faithfulness", "context_recall"]
        ].head(5).to_string(index=False)
    )


if __name__ == "__main__":
    # Initialize your QdrantKnowledgeStore with the same URL/collection/API key used in lifespan
    store = QdrantKnowledgeStore(
        url=settings.QDRANT_URL,
        collection_name=settings.QDRANT_COLLECTION,
        dense_dim=1024,
    )
    asyncio.run(
        run_evaluation(
            jsonl_path=DATASET_PATH,
            tenant_id="f8ab9b7a-355e-41f6-82ce-0ac0c78141a1",
            qdrant_store=store,
            concurrency=4,
            limit=20,  # Set to an integer to limit the number of rows evaluated
        )
    )

"""
=== Aggregate Ragas Scores ===
{'faithfulness': 0.7991, 'answer_relevancy': 0.8217, 'context_precision': 0.9500, 'context_recall': 0.7833}

=== Source Doc Hit Rate ===
15.00%

=== Lowest Faithfulness Rows ===
        id                  policy_topic  source_doc_hit  faithfulness  context_recall
policy_011                    paid_leave           False      0.000000             0.0
policy_019              sickness_absence           False      0.166667             0.5
policy_016                   remote_work           False      0.400000             0.5
policy_017 personal_protective_equipment            True      0.500000             0.5
policy_018               public_holidays           False      0.500000             0.5
"""