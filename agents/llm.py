"""
Single place that talks to Ollama.

Both agents use this helper so the model name and the context window are
configured once.

Configuration (all optional environment variables):

    NEXORA_MODEL        Ollama model name            (default: llama3.2:1b)
    NEXORA_NUM_CTX      context window in tokens     (default: 4096)
    NEXORA_LLM_TIMEOUT  seconds to wait per call     (default: 300)
    OLLAMA_HOST         Ollama server address        (Ollama's own default)

A larger model (for example ``llama3.1:8b`` or ``qwen2.5:7b``) follows the
required formats much more reliably than the 1B default, which means far fewer
fallbacks in the generated plan.
"""

import os

MODEL = os.environ.get("NEXORA_MODEL", "llama3.2:1b")

# Ollama's default context window is small (2048 tokens on many installs).
# The Architect prompt + its output do not fit in that, so the window is set
# explicitly. 4096 tokens is a modest amount of memory for a 1B model.
NUM_CTX = int(os.environ.get("NEXORA_NUM_CTX", "4096"))

TIMEOUT = float(os.environ.get("NEXORA_LLM_TIMEOUT", "300"))


def _client(ollama):
    """A client with a timeout, so a hung server cannot freeze the UI forever."""

    if hasattr(ollama, "Client"):
        return ollama.Client(timeout=TIMEOUT)

    return ollama


def chat(
    system: str,
    user: str,
    num_predict: int,
    temperature: float = 0.1,
) -> str:
    """
    Send one system + user message and return the reply text.

    Raises an exception if Ollama is unreachable or the model is missing;
    callers decide how to report it.
    """

    # Imported here (not at module level) so the rest of the application can
    # be imported, tested and shown a clear error even if the package is absent.
    try:
        import ollama
    except ImportError as error:
        raise RuntimeError(
            "The 'ollama' Python package is not installed. "
            "Run: pip install -r requirements.txt"
        ) from error

    response = _client(ollama).chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        options={
            "temperature": temperature,
            "num_predict": num_predict,
            "num_ctx": NUM_CTX,
        },
    )

    try:
        content = response["message"]["content"]
    except (KeyError, TypeError):
        content = getattr(getattr(response, "message", None), "content", "")

    return (content or "").strip()
