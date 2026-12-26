"""Convert a question and extracted answer span into a concise factual claim."""
import re


def build_claim(question: str, answer: str) -> str:
    """
    Convert a (question, extractive answer) pair into a declarative statement
    suitable for Natural Language Inference (NLI) premise-hypothesis verification.

    Uses transparent rule-based templates for common WH-questions and falls back
    to a neutral explicit statement when question phrasing is complex.
    """
    q = (question or "").strip()
    a = (answer or "").strip().rstrip(".")
    if not a:
        return q
    if not q:
        return a

    q_clean = re.sub(r"\?+$", "", q).strip()
    q_lower = q_clean.lower()

    # Pattern: "Who is/was/are/were X?"
    m = re.match(r"^who\s+(is|was|are|were)\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        verb = m.group(1)
        subj = q_clean[m.start(2) :].strip()
        return f"{a} {verb} {subj}."

    # Pattern: "Who <verb-ed / verbs> X?"
    m = re.match(r"^who\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        rest = q_clean[m.start(1) :].strip()
        return f"{a} {rest}."

    # Pattern: "What is/was/are/were X?"
    m = re.match(r"^what\s+(is|was|are|were)\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        verb = m.group(1)
        subj = q_clean[m.start(2) :].strip()
        subj_cap = subj[0].upper() + subj[1:] if subj else subj
        return f"{subj_cap} {verb} {a}."

    # Pattern: "When did X happen?" / "When is/was X?"
    m = re.match(r"^when\s+(is|was|are|were)\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        verb = m.group(1)
        subj = q_clean[m.start(2) :].strip()
        subj_cap = subj[0].upper() + subj[1:] if subj else subj
        return f"{subj_cap} {verb} {a}."

    m = re.match(r"^when\s+did\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        rest = q_clean[m.start(1) :].strip()
        rest_cap = rest[0].upper() + rest[1:] if rest else rest
        return f"{rest_cap} in {a}."

    # Pattern: "Where is/was/are/were X?"
    m = re.match(r"^where\s+(is|was|are|were)\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        verb = m.group(1)
        subj = q_clean[m.start(2) :].strip()
        subj_cap = subj[0].upper() + subj[1:] if subj else subj
        return f"{subj_cap} {verb} located in {a}."

    # Pattern: "How many X ...?"
    m = re.match(r"^how\s+many\s+(.+)$", q_lower, re.IGNORECASE)
    if m:
        rest = q_clean[m.start(1) :].strip()
        return f"The number of {rest} is {a}."

    # General fallback: explicit factual pairing without distorting meaning
    return f"Regarding the question '{q_clean}', the answer is {a}."
