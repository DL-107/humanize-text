"""ChatGPT MCP adapter for lynote-ai/humanize-text.

Run from the humanize-text repository root:
    pip install -r requirements.txt
    pip install -r chatgpt-integration/requirements.txt
    PYTHONPATH=. python chatgpt-integration/server.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

mcp = FastMCP(
    "Humanize Text",
    instructions=(
        "Improve the clarity, flow, and natural cadence of user-provided writing "
        "using the open-source humanize-text Standard Pipeline. Preserve the "
        "meaning and important details. Do not claim that output is guaranteed "
        "to evade AI detectors or to establish authorship. Remind users to review "
        "technical terms, citations, and factual details."
    ),
    host="0.0.0.0",
    port=int(os.getenv("PORT", "8000")),
)

@mcp.tool()
def humanize_text(text: str, target_language: str = "en") -> dict[str, Any]:
    """Rewrite supplied text for clearer, more natural prose.

    Args:
        text: The text to revise. Maximum 20,000 characters.
        target_language: Output language code; defaults to English ("en").
    """
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Please provide some text to revise.")
    if len(cleaned) > 20_000:
        raise ValueError("Please keep each request below 20,000 characters.")
    if not target_language or len(target_language) > 12:
        raise ValueError("Please provide a valid short language code, such as 'en'.")

    config_path = Path(os.getenv("HUMANIZE_CONFIG", str(REPO_ROOT / "config" / "config.toml")))
    if not config_path.is_file():
        raise RuntimeError(
            f"Configuration file not found at {config_path}. "
            "Copy config/config.example.toml to config/config.toml and add provider keys."
        )

    try:
        import toml
        from src.standard import run_standard_pipeline
        config = toml.load(str(config_path))
        result = run_standard_pipeline(
            text=cleaned,
            config=config,
            target_lang=target_language,
        )
    except Exception as exc:
        # Avoid returning environment variables, keys, or full tracebacks to ChatGPT.
        raise RuntimeError(f"The humanization pipeline failed: {type(exc).__name__}. "
                           "Check the server logs and API configuration.") from None

    rewritten = result.get("result") if isinstance(result, dict) else None
    if not isinstance(rewritten, str) or not rewritten.strip():
        raise RuntimeError("The pipeline returned no revised text.")

    return {
        "revised_text": rewritten.strip(),
        "processing_time_ms": result.get("processing_time_ms"),
        "note": (
            "Review the result for factual accuracy, technical terminology, "
            "citations, and whether it still reflects your intended meaning. "
            "No detector outcome or authorship status is guaranteed."
        ),
    }

if __name__ == "__main__":
    mcp.run(transport="streamable-http")