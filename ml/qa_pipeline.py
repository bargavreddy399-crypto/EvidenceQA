"""
SQuAD-fine-tuned BERT extractive question answering pipeline.
INTENDED FOR GOOGLE COLAB (requires transformers + torch installed in Colab).
Do NOT import locally on lightweight CPU machines.
"""
from typing import Any


class BERTExtractiveQA:
    """Wrapper around a Hugging Face SQuAD-fine-tuned BERT extractive QA model."""

    DEFAULT_MODEL = "bert-large-uncased-whole-word-masking-finetuned-squad"

    def __init__(self, model_name: str = DEFAULT_MODEL, device: int | None = None):
        import torch
        from transformers import pipeline

        self.model_name = model_name
        if device is None:
            device = 0 if torch.cuda.is_available() else -1
        self.device = device
        self.qa = pipeline(
            "question-answering",
            model=model_name,
            tokenizer=model_name,
            device=device,
        )

    def extract_from_passage(self, question: str, context: str) -> dict[str, Any]:
        out = self.qa(question=question, context=context, handle_impossible_answer=False)
        return {
            "answer": out["answer"],
            "start": int(out["start"]),
            "end": int(out["end"]),
            "score": float(out["score"]),
            "model_name": self.model_name,
        }

    def extract_from_passages(
        self,
        question: str,
        passages: list[dict[str, Any]],
    ) -> dict[str, Any]:
        candidates: list[dict[str, Any]] = []
        for p in passages:
            text = (p.get("text") or "").strip()
            if not text:
                continue
            pred = self.extract_from_passage(question, text)
            candidates.append(
                {
                    "passage_id": p.get("passage_id"),
                    "document_title": p.get("document_title", ""),
                    "page_number": p.get("page_number"),
                    "answer": pred["answer"],
                    "start": pred["start"],
                    "end": pred["end"],
                    "score": pred["score"],
                }
            )
        candidates.sort(key=lambda c: c["score"], reverse=True)
        return {
            "model_name": self.model_name,
            "best": candidates[0] if candidates else None,
            "candidates": candidates,
        }
