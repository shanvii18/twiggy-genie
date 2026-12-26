"""The language model behind Genie. It only understands and explains; code does the rest.

A "step" is one item of the model conversation in the Gemini Interactions format,
kept as a plain dict.
"""
from dataclasses import dataclass, field

from google import genai

from ..config import GEMINI_API_KEY, LLM_FALLBACK_MODEL, LLM_MODEL, LLM_TIMEOUT


@dataclass
class Reply:
    steps: list[dict]
    text: str = ""
    calls: list[dict] = field(default_factory=list)  # {"id", "name", "arguments"}
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""


class ModelUnavailable(Exception):
    pass


def to_reply(steps: list[dict], **extra) -> Reply:
    text = "".join(
        part.get("text", "")
        for step in steps if step["type"] == "model_output"
        for part in step.get("content", [])
    )
    calls = [step for step in steps if step["type"] == "function_call"]
    return Reply(steps=steps, text=text.strip(), calls=calls, **extra)


class GeminiLLM:
    def __init__(self, api_key: str = GEMINI_API_KEY, base_url: str | None = None,
                 models: tuple[str, ...] = (LLM_MODEL, LLM_FALLBACK_MODEL)):
        # One attempt each: on a 429 we move to the fallback instead of waiting.
        options = {"retry_options": {"attempts": 1}}
        if base_url:
            options["base_url"] = base_url
        self.client = genai.Client(api_key=api_key, http_options=options)
        self.models = models

    async def step(self, system: str, history: list[dict], tools: list[dict], context: dict) -> Reply:
        last_error = None
        for number, model in enumerate(self.models):
            # Another model cannot read the first model's private "thought" steps.
            steps = history if number == 0 else [s for s in history if s["type"] != "thought"]
            try:
                response = await self.client.aio.interactions.create(
                    model=model, input=steps, system_instruction=system, tools=tools,
                    store=False, timeout=LLM_TIMEOUT,
                )
            except Exception as error:  # quota, timeout, server error: try the fallback
                last_error = error
                continue
            usage = response.usage
            return to_reply(
                [s.model_dump(mode="json", exclude_none=True, by_alias=True) for s in response.steps],
                input_tokens=(usage.total_input_tokens or 0) if usage else 0,
                output_tokens=((usage.total_output_tokens or 0) + (usage.total_thought_tokens or 0))
                if usage else 0,
                model=model,
            )
        raise ModelUnavailable(type(last_error).__name__)
