"""OpenRouter model for a Context without an LLM."""

import os
from typing import Any

from langchain_openai import ChatOpenAI


def get_llm(llm: Any) -> Any:
    """Use the LLM from Context. If None, create the OpenRouter model."""
    if llm is not None:
        return llm
    return ChatOpenAI(
        model=os.environ.get("OPENROUTER_MODEL", "openai/gpt-6-luna"),
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
        tiktoken_model_name="gpt-4o",
        use_responses_api=False,
        temperature=0,
        extra_body={"plugins": [{"id": "file-parser", "pdf": {"engine": "native"}}]},
    )