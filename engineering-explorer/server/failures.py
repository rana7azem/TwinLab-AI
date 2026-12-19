"""Only these public descriptions cross the worker boundary."""

MESSAGES = {
    "missing_credentials": "Set GOOGLE_API_KEY in the Explorer API terminal and restart the API.",
    "authentication": "Gemini rejected authentication. Verify the server credential and restart the API.",
    "permission": "Access denied. Check the project permissions and model access.",
    "quota": "Quota or rate limit reached. Check the project quota before trying again.",
    "timeout": "Execution timed out. Try again manually or use a shorter objective.",
    "network": "Connection failed. Check network access to Gemini before trying again.",
    "structured_output": "The proposal did not meet the required structure. Clarify the objective and ranges.",
    "unknown_provider": "Gemini planning failed for an unidentified reason. Check service status and model availability.",
    "execution": "The Explorer could not complete this run. Check the local service.",
    "busy": "Explorer busy. Wait for an active execution to finish.",
}


def failure(category):
    if category not in MESSAGES:
        category = "execution"
    return {"type": "error", "category": category, "message": MESSAGES[category]}


def classify(exc):
    import httpx
    from langchain_core.exceptions import OutputParserException
    from langchain_google_genai.chat_models import (
        GoogleAuthenticationError,
        GoogleConnectionError,
        GooglePermissionDeniedError,
        GoogleRateLimitError,
        GoogleTimeoutError,
    )
    from pydantic import ValidationError

    seen = set()
    while exc and id(exc) not in seen:
        seen.add(id(exc))
        status = getattr(getattr(exc, "response", None), "status_code", None)
        code = status or getattr(exc, "status_code", None) or getattr(exc, "code", None)
        if isinstance(exc, GoogleAuthenticationError) or code == 401:
            return "authentication"
        if isinstance(exc, GooglePermissionDeniedError) or code == 403:
            return "permission"
        if isinstance(exc, GoogleRateLimitError) or code == 429:
            return "quota"
        if isinstance(
            exc, (TimeoutError, httpx.TimeoutException, GoogleTimeoutError)
        ) or code in (408, 504):
            return "timeout"
        if isinstance(
            exc, (ConnectionError, httpx.TransportError, GoogleConnectionError)
        ):
            return "network"
        if (
            isinstance(exc, OutputParserException)
            or (
                isinstance(exc, ValidationError)
                and exc.title
                in (
                    "LLMExperimentDraft",
                    "ExperimentDraft",
                    "ScenarioDraft",
                    "ParameterRange",
                )
            )
            or (
                isinstance(exc, ValueError)
                and str(exc).startswith("Duplicate parameter:")
            )
        ):
            return "structured_output"
        exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    return "unknown_provider"
