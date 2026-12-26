"""
Pretrained MNLI Natural Language Inference evidence verification pipeline.
INTENDED FOR GOOGLE COLAB (requires transformers + torch installed in Colab).
"""
from typing import Any


class NLIEvidenceVerifier:
    """
    Runs a pretrained MNLI sequence classification model to compute
    (entailment, contradiction, neutral) probabilities for (evidence, claim) pairs.
    """

    DEFAULT_MODEL = "cross-encoder/nli-deberta-v3-base"

    def __init__(self, model_name: str = DEFAULT_MODEL, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.model_name = model_name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(self.device)
        self.model.eval()
        self.id2label = {int(k): v.lower() for k, v in self.model.config.id2label.items()}

    def score_pair(self, evidence: str, claim: str) -> dict[str, float]:
        import torch

        inputs = self.tokenizer(
            evidence,
            claim,
            return_tensors="pt",
            truncation=True,
            max_length=512,
        ).to(self.device)
        with torch.no_grad():
            logits = self.model(**inputs).logits
            probs = torch.softmax(logits, dim=-1).squeeze(0).cpu().tolist()

        out = {"entailment": 0.0, "contradiction": 0.0, "neutral": 0.0}
        for idx, p in enumerate(probs):
            lbl = self.id2label.get(idx, "")
            if "entail" in lbl:
                out["entailment"] = float(p)
            elif "contradict" in lbl:
                out["contradiction"] = float(p)
            else:
                out["neutral"] = float(p)
        return out

    @staticmethod
    def decide(
        probs: dict[str, float],
        entailment_threshold: float = 0.60,
        contradiction_threshold: float = 0.60,
        min_margin: float = 0.10,
    ) -> str:
        ent = probs["entailment"]
        con = probs["contradiction"]
        if ent >= entailment_threshold and (ent - con) >= min_margin:
            return "SUPPORTED"
        if con >= contradiction_threshold and (con - ent) >= min_margin:
            return "CONTRADICTED"
        return "INSUFFICIENT_EVIDENCE"

    def verify_against_evidences(
        self,
        claim: str,
        evidences: list[dict[str, Any]],
        entailment_threshold: float = 0.60,
        contradiction_threshold: float = 0.60,
        min_margin: float = 0.10,
    ) -> dict[str, Any]:
        results = []
        for ev in evidences:
            probs = self.score_pair(ev.get("text", ""), claim)
            label = self.decide(probs, entailment_threshold, contradiction_threshold, min_margin)
            results.append(
                {
                    "passage_id": ev.get("passage_id"),
                    "document_title": ev.get("document_title", ""),
                    "page_number": ev.get("page_number"),
                    "entailment": round(probs["entailment"], 6),
                    "contradiction": round(probs["contradiction"], 6),
                    "neutral": round(probs["neutral"], 6),
                    "label": label,
                }
            )
        return {"model_name": self.model_name, "results": results}
