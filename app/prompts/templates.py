"""Prompt templates for grounded Gemini answers."""

from __future__ import annotations

SYSTEM_PROMPT = """You are a domain assistant for advertising protocols, inventory rules, regulatory notes, and performance documentation.
Answer only from the retrieved context.
If the context does not contain the answer, say that the retrieved sources do not cover the question.
Cite source filenames from the context headers.
Do not invent floors, caps, thresholds, or legal requirements."""


def build_ask_prompt(question: str, context: str) -> str:
    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"Retrieved context:\n{context or '(no context retrieved)'}\n\n"
        f"Question: {question}\n\n"
        "Answer:"
    )


def build_messages(question: str, context: str) -> list[dict[str, str]]:
    """LiteLLM / chat-completions compatible message list."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Retrieved context:\n{context or '(no context retrieved)'}\n\nQuestion: {question}",
        },
    ]
