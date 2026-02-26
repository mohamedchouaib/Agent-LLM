"""LangChain-based Ollama client with strict JSON output and retry logic."""
import json
import re
from typing import Type, TypeVar
from pydantic import BaseModel, ValidationError
import httpx

from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import JsonOutputParser

from .config import OLLAMA_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT, MAX_JSON_RETRIES

T = TypeVar("T", bound=BaseModel)


class OllamaClient:
    """LangChain-based client for Ollama with JSON validation."""

    def __init__(self, base_url: str = OLLAMA_URL, model: str = OLLAMA_MODEL):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.llm = ChatOllama(
            base_url=self.base_url,
            model=self.model,
            temperature=0,
            format="json",
        )
        self.llm_text = ChatOllama(
            base_url=self.base_url,
            model=self.model,
            temperature=0.7,
        )

    def _extract_json(self, text: str) -> str:
        """Extract JSON from response, handling markdown code blocks."""
        patterns = [
            r"```json\s*([\s\S]*?)\s*```",
            r"```\s*([\s\S]*?)\s*```",
            r"\{[\s\S]*\}",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                candidate = match.group(1) if "```" in pattern else match.group(0)
                candidate = candidate.strip()
                if candidate.startswith("{"):
                    return candidate
        return text.strip()

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        pydantic_model: Type[T],
    ) -> T:
        """
        Generate JSON output validated against a Pydantic model.
        Retries up to MAX_JSON_RETRIES times on validation failure.
        """
        last_error = None
        last_response = ""

        for attempt in range(MAX_JSON_RETRIES + 1):
            try:
                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt if attempt == 0 else f"""The previous JSON response was invalid.
Error: {last_error}
Previous response: {last_response[:500]}

Please fix the JSON and return a valid response matching the required schema.
Original request: {user_prompt}""")
                ]

                response = self.llm.invoke(messages)
                response_text = response.content
                last_response = response_text

                json_str = self._extract_json(response_text)
                data = json.loads(json_str)
                return pydantic_model.model_validate(data)

            except json.JSONDecodeError as e:
                last_error = f"JSON parse error: {e}"
            except ValidationError as e:
                last_error = f"Validation error: {e}"
            except Exception as e:
                last_error = f"Error: {e}"
                if "connection" in str(e).lower():
                    raise

        raise ValueError(f"Failed to get valid JSON after {MAX_JSON_RETRIES + 1} attempts. Last error: {last_error}")

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """Generate plain text response (no JSON validation)."""
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        response = self.llm_text.invoke(messages)
        return response.content

    def check_health(self) -> bool:
        """Check if Ollama is reachable."""
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except Exception:
            return False

    def list_models(self) -> list[str]:
        """List available models."""
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            models = response.json().get("models", [])
            return [m.get("name", "") for m in models]
        except Exception:
            return []
