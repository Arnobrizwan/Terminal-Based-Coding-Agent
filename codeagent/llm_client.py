"""LLM client abstraction supporting FREE Puter API via putergenai."""

import getpass
import json
import os
import re
import sys
import requests
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from anthropic import Anthropic
from openai import OpenAI
from pydantic import BaseModel, ValidationError
from putergenai import PuterClient as PuterGenAIClient

from codeagent.models import Intent, ModelConfig, ModelProvider


class JSONExtractionError(ValueError):
    """Raised when an LLM response cannot be parsed into the expected JSON structure."""


class LLMClient(ABC):
    """Abstract base class for LLM clients."""

    def __init__(self, config: ModelConfig):
        """
        Initialize LLM client.

        Args:
            config: Model configuration
        """
        self.config = config

    @classmethod
    def _parse_json_response(cls, raw: str, context: str) -> Any:
        """
        Extract and parse the first JSON payload from a language model response.

        Args:
            raw: Original response text from the LLM
            context: Description used for error reporting

        Returns:
            Parsed JSON data (dict/list)

        Raises:
            JSONExtractionError: If no valid JSON payload can be extracted
        """
        candidates = cls._collect_json_candidates(raw)
        if not candidates:
            raise JSONExtractionError(
                f"{context}: no JSON object found. Response excerpt: {cls._preview_text(raw)}"
            )

        errors: List[str] = []
        for candidate in candidates:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError as exc:
                errors.append(f"{exc.msg} at position {exc.pos}")

        detail = "; ".join(errors[:3])

        raise JSONExtractionError(
            f"{context}: failed to parse JSON ({detail}). Response excerpt: {cls._preview_text(raw)}"
        )

    @staticmethod
    def _collect_json_candidates(text: str) -> List[str]:
        """Return candidate JSON snippets ordered by likelihood."""
        candidates: List[str] = []

        if not text:
            return candidates

        # Prefer fenced code blocks first
        for match in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE):
            snippet = match.group(1).strip()
            if snippet:
                candidates.append(snippet)

        trimmed = text.strip()
        if trimmed:
            # Try balanced braces/brackets in trimmed text
            for opener, closer in (("{", "}"), ("[", "]")):
                snippet = LLMClient._extract_balanced_segment(trimmed, opener, closer)
                if snippet:
                    candidates.append(snippet)

            candidates.append(trimmed)

        # Dedupe while preserving order
        unique_candidates: List[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            key = candidate.strip()
            if key and key not in seen:
                unique_candidates.append(key)
                seen.add(key)

        return unique_candidates

    @staticmethod
    def _extract_balanced_segment(text: str, opener: str, closer: str) -> Optional[str]:
        """Extract the first balanced segment enclosed by opener/closer."""
        start = text.find(opener)
        while start != -1:
            depth = 0
            in_string = False
            escape = False
            for index in range(start, len(text)):
                char = text[index]
                if in_string:
                    if escape:
                        escape = False
                    elif char == "\\":
                        escape = True
                    elif char == '"':
                        in_string = False
                else:
                    if char == '"':
                        in_string = True
                    elif char == opener:
                        depth += 1
                    elif char == closer:
                        depth -= 1
                        if depth == 0:
                            return text[start : index + 1].strip()
            start = text.find(opener, start + 1)
        return None

    @staticmethod
    def _preview_text(text: str, length: int = 200) -> str:
        """Return a single-line preview of text trimmed to the given length."""
        if not text:
            return ""
        single_line = " ".join(text.split())
        if len(single_line) <= length:
            return single_line
        return f"{single_line[:length]}..."

    @abstractmethod
    def generate_intent(self, prompt: str, context: Optional[str] = None) -> Intent:
        """
        Parse natural language prompt into structured intent.

        Args:
            prompt: User's natural language request
            context: Optional context about the codebase

        Returns:
            Structured Intent object
        """
        pass

    @abstractmethod
    def generate_diff(
        self,
        intent: Intent,
        file_contents: Dict[str, str],
        context: Optional[str] = None,
    ) -> str:
        """
        Generate unified diff for code changes.

        Args:
            intent: Structured intent
            file_contents: Dictionary of filepath -> file content
            context: Optional additional context

        Returns:
            Unified diff string
        """
        pass

    @abstractmethod
    def analyze_error(
        self, error: str, code: str, context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze an error and suggest fixes.

        Args:
            error: Error message or traceback
            code: Code that caused the error
            context: Optional additional context

        Returns:
            Dictionary with root_cause, explanation, and suggested_fix
        """
        pass


class OpenAIClient(LLMClient):
    """OpenAI LLM client via Puter.js - NO API KEY NEEDED!"""

    INTENT_SCHEMA = {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": ["create", "modify", "debug", "refactor", "execute"],
            },
            "target_files": {"type": "array", "items": {"type": "string"}},
            "description": {"type": "string"},
            "requires_execution": {"type": "boolean"},
            "reasoning": {"type": "string"},
        },
        "required": ["intent", "description"],
        "additionalProperties": False,
    }

    def __init__(self, config: ModelConfig):
        """Initialize OpenAI client via Puter - no API key needed!"""
        super().__init__(config)
        # No API key needed - using Puter.js!

    def generate_intent(self, prompt: str, context: Optional[str] = None) -> Intent:
        """Parse natural language into structured intent via Puter."""
        system_prompt = self._get_intent_system_prompt()
        user_prompt = self._format_intent_prompt(prompt, context)

        response = self._call_puter_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=1000
        )

        raw_response = response.strip()
        intent_payload = self._parse_json_response(
            raw_response, "Intent parsing response (Puter/OpenAI)"
        )
        try:
            return Intent(**intent_payload)
        except ValidationError as exc:
            details = "; ".join(
                f"{'.'.join(str(part) for part in err.get('loc', [])) or '<root>'}: {err.get('msg')}"
                for err in exc.errors()
            )
            raise JSONExtractionError(
                f"Intent response failed validation ({details}). "
                f"Response excerpt: {self._preview_text(raw_response)}"
            ) from exc

    def generate_diff(
        self,
        intent: Intent,
        file_contents: Dict[str, str],
        context: Optional[str] = None,
    ) -> str:
        """Generate unified diff via Puter."""
        system_prompt = self._get_diff_system_prompt()
        user_prompt = self._format_diff_prompt(intent, file_contents, context)

        response = self._call_puter_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens
        )

        return response

    def analyze_error(
        self, error: str, code: str, context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Analyze error and suggest fixes via Puter."""
        system_prompt = """You are an expert debugging assistant.
Analyze errors, identify root causes, and suggest minimal fixes.
Respond in JSON format with: root_cause, explanation, suggested_fix."""

        user_prompt = f"""Error:
{error}

Code:
{code}

{f"Context: {context}" if context else ""}

Analyze this error and provide a fix in JSON format."""

        response = self._call_puter_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=2000
        )

        raw_response = response.strip()
        payload = self._parse_json_response(
            raw_response, "Error analysis response (Puter/OpenAI)"
        )

        if not isinstance(payload, dict):
            raise JSONExtractionError(
                "Error analysis response must be a JSON object. "
                f"Response excerpt: {self._preview_text(raw_response)}"
            )

        required_fields = {"root_cause", "explanation", "suggested_fix"}
        missing = [field for field in required_fields if field not in payload]
        if missing:
            raise JSONExtractionError(
                f"Error analysis JSON missing field(s): {', '.join(missing)}. "
                f"Response excerpt: {self._preview_text(raw_response)}"
            )

        return payload

    def _get_intent_system_prompt(self) -> str:
        """Get system prompt for intent parsing."""
        return """You are CodeAgent, an expert coding assistant that parses natural language into structured intents.

# YOUR TASK
Parse user requests into structured JSON with these fields:
- intent: One of [create, modify, debug, refactor, execute]
- target_files: Array of file paths mentioned or implied
- description: Clear description of what needs to be done
- requires_execution: Boolean indicating if code execution is needed
- reasoning: Brief chain-of-thought explaining your interpretation

# RULES
1. Infer target_files from context if not explicitly mentioned
2. Set requires_execution=true for debugging or testing tasks
3. Be specific in descriptions
4. Use reasoning to show your thought process

# EXAMPLES
Input: "Add error handling to login.py"
Output: {
  "intent": "modify",
  "target_files": ["login.py"],
  "description": "Add try-except blocks for error handling in login functionality",
  "requires_execution": false,
  "reasoning": "User wants to modify existing file login.py to add error handling"
}

Input: "Debug why tests are failing"
Output: {
  "intent": "debug",
  "target_files": [],
  "description": "Identify and fix the root cause of test failures",
  "requires_execution": true,
  "reasoning": "Debugging requires running tests to see failures"
}

Respond ONLY with valid JSON matching the schema."""

    def _get_diff_system_prompt(self) -> str:
        """Get system prompt for diff generation."""
        return """You are CodeAgent, an expert coding assistant that generates code changes.

# TOOLS
Use unified diff format for all changes:
--- a/filepath
+++ b/filepath
@@ ... @@
-old_function()
+new_function()

# RULES
1. Generate high-level diffs - replace entire functions, not single lines
2. Use complete semantic blocks for clarity
3. Include proper context lines (unchanged code around changes)
4. Verify syntax correctness
5. Add comments explaining non-obvious changes
6. Follow existing code style

# DIFF FORMAT (CRITICAL)
- Start with file headers: --- a/file and +++ b/file
- Use @@ markers for hunks: @@ -start,count +start,count @@
- Lines starting with - are removed
- Lines starting with + are added
- Lines starting with space are context (unchanged)
- NO line numbers in the actual diff content

# SAFETY
Never generate:
- Malicious code or backdoors
- Hardcoded credentials or secrets
- Shell injection vulnerabilities
- SQL injection vulnerabilities

# EXAMPLE
--- a/auth.py
+++ b/auth.py
@@ -10,5 +10,12 @@
 def authenticate(user):
-    return check_password(user)
+    try:
+        return check_password(user)
+    except DatabaseError as e:
+        logger.error(f"Auth failed for {user}: {e}")
+        return False
+    except Exception as e:
+        logger.critical(f"Unexpected error: {e}")
+        raise

Generate ONLY the unified diff, no explanations before or after."""

    def _format_intent_prompt(self, prompt: str, context: Optional[str]) -> str:
        """Format prompt for intent parsing."""
        parts = [f"User request: {prompt}"]

        if context:
            parts.append(f"\nCodebase context:\n{context}")

        parts.append("\nParse this into structured intent JSON.")

        return "\n".join(parts)

    def _format_diff_prompt(
        self, intent: Intent, file_contents: Dict[str, str], context: Optional[str]
    ) -> str:
        """Format prompt for diff generation."""
        parts = [
            f"Intent: {intent.intent}",
            f"Description: {intent.description}",
            f"Target files: {', '.join(intent.target_files) if intent.target_files else 'auto-detect'}",
        ]

        if file_contents:
            parts.append("\nCurrent file contents:")
            for filepath, content in file_contents.items():
                parts.append(f"\n--- {filepath} ---")
                parts.append(content[:5000])  # Limit to 5000 chars per file

        if context:
            parts.append(f"\nAdditional context:\n{context}")

        parts.append("\nGenerate unified diff for the required changes.")

        return "\n".join(parts)

    def _call_puter_api(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4096
    ) -> str:
        """Call Puter.js API."""
        # Get the driver name from provider
        driver_map = {
            "puter-openai": "openai",
            "puter-claude": "anthropic-claude",
            "puter-llama": "meta-llama",
            "puter-grok": "openrouter",
            "puter-openrouter": "openrouter",
            "puter-liquid": "liquid-ai",
            "puter-kimi": "kimi-k2"
        }

        driver = driver_map.get(self.config.provider.value, "openrouter")

        # Convert messages to Puter format
        if len(messages) == 1:
            prompt = messages[0]["content"]
        else:
            # Combine system and user messages
            prompt = "\n\n".join([msg["content"] for msg in messages])

        payload = {
            "interface": "puter-chat-completion",
            "driver": driver,
            "method": "complete",
            "args": {
                "messages": [{"role": "user", "content": prompt}],
                "model": self.config.model_name,
                "temperature": temperature,
                "max_tokens": max_tokens
            }
        }

        try:
            response = requests.post(
                "https://api.puter.com/drivers/call",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=self.config.timeout
            )
            response.raise_for_status()

            result = response.json()

            # Extract message content from Puter response
            if "message" in result and "content" in result["message"]:
                return result["message"]["content"]
            elif "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0]["message"]["content"]
            else:
                raise ValueError(f"Unexpected Puter API response format: {result}")

        except requests.exceptions.RequestException as e:
            raise ValueError(f"Puter API request failed: {e}")


class AnthropicClient(LLMClient):
    """Anthropic Claude LLM client implementation."""

    def __init__(self, config: ModelConfig):
        """Initialize Anthropic client."""
        super().__init__(config)
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
        self.client = Anthropic(api_key=api_key)

    def generate_intent(self, prompt: str, context: Optional[str] = None) -> Intent:
        """Parse natural language into structured intent."""
        system_prompt = self._get_intent_system_prompt()

        message = self.client.messages.create(
            model=self.config.model_name,
            max_tokens=1000,
            temperature=self.config.temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": self._format_intent_prompt(prompt, context)}],
        )

        content = (message.content[0].text or "").strip()
        intent_payload = self._parse_json_response(
            content, "Intent parsing response (Anthropic)"
        )
        try:
            return Intent(**intent_payload)
        except ValidationError as exc:
            details = "; ".join(
                f"{'.'.join(str(part) for part in err.get('loc', [])) or '<root>'}: {err.get('msg')}"
                for err in exc.errors()
            )
            raise JSONExtractionError(
                f"Intent response failed validation ({details}). "
                f"Response excerpt: {self._preview_text(content)}"
            ) from exc

    def generate_diff(
        self,
        intent: Intent,
        file_contents: Dict[str, str],
        context: Optional[str] = None,
    ) -> str:
        """Generate unified diff using Claude."""
        system_prompt = self._get_diff_system_prompt()

        message = self.client.messages.create(
            model=self.config.model_name,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            system=system_prompt,
            messages=[
                {
                    "role": "user",
                    "content": self._format_diff_prompt(intent, file_contents, context),
                }
            ],
        )

        return message.content[0].text

    def analyze_error(
        self, error: str, code: str, context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Analyze error and suggest fixes."""
        system_prompt = """You are an expert debugging assistant.
Analyze errors, identify root causes, and suggest minimal fixes.
Respond in JSON format with: root_cause, explanation, suggested_fix."""

        user_prompt = f"""Error:
{error}

Code:
{code}

{f"Context: {context}" if context else ""}

Analyze this error and provide a fix in JSON format."""

        message = self.client.messages.create(
            model=self.config.model_name,
            max_tokens=2000,
            temperature=self.config.temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        content = (message.content[0].text or "").strip()
        payload = self._parse_json_response(
            content, "Error analysis response (Anthropic)"
        )

        if not isinstance(payload, dict):
            raise JSONExtractionError(
                "Error analysis response must be a JSON object. "
                f"Response excerpt: {self._preview_text(content)}"
            )

        required_fields = {"root_cause", "explanation", "suggested_fix"}
        missing = [field for field in required_fields if field not in payload]
        if missing:
            raise JSONExtractionError(
                f"Error analysis JSON missing field(s): {', '.join(missing)}. "
                f"Response excerpt: {self._preview_text(content)}"
            )

        return payload

    def _get_intent_system_prompt(self) -> str:
        """Get system prompt for intent parsing (same as OpenAI)."""
        return OpenAIClient(self.config)._get_intent_system_prompt()

    def _get_diff_system_prompt(self) -> str:
        """Get system prompt for diff generation (same as OpenAI)."""
        return OpenAIClient(self.config)._get_diff_system_prompt()

    def _format_intent_prompt(self, prompt: str, context: Optional[str]) -> str:
        """Format prompt for intent parsing."""
        return OpenAIClient(self.config)._format_intent_prompt(prompt, context)

    def _format_diff_prompt(
        self, intent: Intent, file_contents: Dict[str, str], context: Optional[str]
    ) -> str:
        """Format prompt for diff generation."""
        return OpenAIClient(self.config)._format_diff_prompt(intent, file_contents, context)

class DeepSeekClient(LLMClient):
    """DeepSeek LLM client implementation (OpenAI-compatible API)."""

    INTENT_SCHEMA = {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": ["create", "modify", "debug", "refactor", "execute"],
            },
            "target_files": {"type": "array", "items": {"type": "string"}},
            "description": {"type": "string"},
            "requires_execution": {"type": "boolean"},
            "reasoning": {"type": "string"},
        },
        "required": ["intent", "description"],
        "additionalProperties": False,
    }

    def __init__(self, config: ModelConfig):
        """Initialize DeepSeek client."""
        super().__init__(config)
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY environment variable not set")
        
        # DeepSeek uses OpenAI-compatible API
        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com"
        )

    def generate_intent(self, prompt: str, context: Optional[str] = None) -> Intent:
        """Parse natural language into structured intent using JSON schema."""
        system_prompt = self._get_intent_system_prompt()

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": self._format_intent_prompt(prompt, context)},
        ]

        response = self.client.chat.completions.create(
            model=self.config.model_name,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from DeepSeek")

        intent_data = json.loads(content)
        return Intent(**intent_data)

    def generate_diff(
        self,
        intent: Intent,
        file_contents: Dict[str, str],
        context: Optional[str] = None,
    ) -> str:
        """Generate unified diff using DeepSeek."""
        system_prompt = self._get_diff_system_prompt()

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": self._format_diff_prompt(intent, file_contents, context),
            },
        ]

        response = self.client.chat.completions.create(
            model=self.config.model_name,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from DeepSeek")

        return content

    def analyze_error(
        self, error: str, code: str, context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Analyze error and suggest fixes."""
        system_prompt = """You are an expert debugging assistant.
Analyze errors, identify root causes, and suggest minimal fixes.
Respond in JSON format with: root_cause, explanation, suggested_fix."""

        user_prompt = f"""Error:
{error}

Code:
{code}

{f"Context: {context}" if context else ""}

Analyze this error and provide a fix."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = self.client.chat.completions.create(
            model=self.config.model_name,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from DeepSeek")

        return json.loads(content)

    def _get_intent_system_prompt(self) -> str:
        """Get system prompt for intent parsing."""
        return """You are CodeAgent, an expert coding assistant that parses natural language into structured intents.

# YOUR TASK
Parse user requests into structured JSON with these fields:
- intent: One of [create, modify, debug, refactor, execute]
- target_files: Array of file paths mentioned or implied
- description: Clear description of what needs to be done
- requires_execution: Boolean indicating if code execution is needed
- reasoning: Brief chain-of-thought explaining your interpretation

# RULES
1. Infer target_files from context if not explicitly mentioned
2. Set requires_execution=true for debugging or testing tasks
3. Be specific in descriptions
4. Use reasoning to show your thought process

Respond ONLY with valid JSON matching the schema."""

    def _get_diff_system_prompt(self) -> str:
        """Get system prompt for diff generation."""
        return """You are CodeAgent, an expert coding assistant that generates code changes.

Use unified diff format for all changes. Generate high-level diffs - replace entire functions, not single lines.
Follow existing code style and verify syntax correctness.

Generate ONLY the unified diff, no explanations before or after."""

    def _format_intent_prompt(self, prompt: str, context: Optional[str]) -> str:
        """Format prompt for intent parsing."""
        parts = [f"User request: {prompt}"]
        if context:
            parts.append(f"\nCodebase context:\n{context}")
        parts.append("\nParse this into structured intent JSON.")
        return "\n".join(parts)

    def _format_diff_prompt(
        self, intent: Intent, file_contents: Dict[str, str], context: Optional[str]
    ) -> str:
        """Format prompt for diff generation."""
        parts = [
            f"Intent: {intent.intent}",
            f"Description: {intent.description}",
            f"Target files: {', '.join(intent.target_files) if intent.target_files else 'auto-detect'}",
        ]
        if file_contents:
            parts.append("\nCurrent file contents:")
            for filepath, content in file_contents.items():
                parts.append(f"\n--- {filepath} ---")
                parts.append(content[:5000])
        if context:
            parts.append(f"\nAdditional context:\n{context}")
        parts.append("\nGenerate unified diff for the required changes.")
        return "\n".join(parts)


class PuterClient(LLMClient):
    """Puter's FREE AI API client using putergenai - Login with your Puter account!"""

    TOKEN_ENV_VAR = "PUTER_API_TOKEN"
    _session_token: Optional[str] = None

    def __init__(self, config: ModelConfig):
        """Initialize Puter client using putergenai."""
        super().__init__(config)
        token = os.getenv(self.TOKEN_ENV_VAR) or PuterClient._session_token
        self.client = PuterGenAIClient(token=token)
        if token:
            PuterClient._session_token = token
        self._ensure_authenticated()

    def _ensure_authenticated(self):
        """Ensure client is authenticated with Puter without persisting credentials."""
        # If we already have a token (env or cached for this process), we're done
        if self.client.token:
            PuterClient._session_token = self.client.token
            return

        # If running in a non-interactive environment, require an access token
        if not self._is_interactive():
            raise RuntimeError(
                "Puter authentication requires an access token when running non-interactively. "
                f"Set the {self.TOKEN_ENV_VAR} environment variable with a session token obtained "
                "from Puter (Login -> copy token) or run CodeAgent in an interactive terminal."
            )

        # Interactive login flow (credentials stay in-memory only)
        print("\n🔐 Puter Login Required")
        print("Please login with your Puter account (Arnob0000 / arnobrizwan23@gmail.com)")

        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")

        try:
            token = self.client.login(username, password)
            PuterClient._session_token = token
            os.environ[self.TOKEN_ENV_VAR] = token
            print(
                "✅ Logged in successfully!\n"
                f"Tip: store this session token securely (e.g., export {self.TOKEN_ENV_VAR}=<token>) "
                "for future runs instead of saving your password.\n"
            )
        except Exception as e:
            raise ValueError(f"Failed to login to Puter: {e}")

    @staticmethod
    def _is_interactive() -> bool:
        """Detect whether stdin is attached to an interactive TTY."""
        return sys.stdin is not None and sys.stdin.isatty()

    def generate_intent(self, prompt: str, context: Optional[str] = None) -> Intent:
        """Parse natural language into structured intent using Grok via Puter."""
        system_prompt = self._get_intent_system_prompt()
        user_prompt = self._format_intent_prompt(prompt, context)

        response = self._call_puter_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=1000
        )

        raw_response = response.strip()
        intent_payload = self._parse_json_response(
            raw_response, "Intent parsing response (Puter)"
        )
        try:
            return Intent(**intent_payload)
        except ValidationError as exc:
            details = "; ".join(
                f"{'.'.join(str(part) for part in err.get('loc', [])) or '<root>'}: {err.get('msg')}"
                for err in exc.errors()
            )
            raise JSONExtractionError(
                f"Intent response failed validation ({details}). "
                f"Response excerpt: {self._preview_text(raw_response)}"
            ) from exc

    def generate_diff(
        self,
        intent: Intent,
        file_contents: Dict[str, str],
        context: Optional[str] = None,
    ) -> str:
        """Generate unified diff using Grok via Puter."""
        system_prompt = self._get_diff_system_prompt()
        user_prompt = self._format_diff_prompt(intent, file_contents, context)

        response = self._call_puter_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens
        )

        return response

    def analyze_error(
        self, error: str, code: str, context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Analyze error and suggest fixes using Grok."""
        system_prompt = """You are an expert debugging assistant.
Analyze errors, identify root causes, and suggest minimal fixes.
Respond in JSON format with: root_cause, explanation, suggested_fix."""

        user_prompt = f"""Error:
{error}

Code:
{code}

{f"Context: {context}" if context else ""}

Analyze this error and provide a fix in JSON format."""

        response = self._call_puter_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=2000
        )

        raw_response = response.strip()
        payload = self._parse_json_response(
            raw_response, "Error analysis response (Puter)"
        )

        if not isinstance(payload, dict):
            raise JSONExtractionError(
                "Error analysis response must be a JSON object. "
                f"Response excerpt: {self._preview_text(raw_response)}"
            )

        required_fields = {"root_cause", "explanation", "suggested_fix"}
        missing = [field for field in required_fields if field not in payload]
        if missing:
            raise JSONExtractionError(
                f"Error analysis JSON missing field(s): {', '.join(missing)}. "
                f"Response excerpt: {self._preview_text(raw_response)}"
            )

        return payload

    def _call_puter_api(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4096
    ) -> str:
        """Call Puter API using putergenai client."""
        # Convert messages to prompt
        if len(messages) == 1:
            prompt = messages[0]["content"]
        else:
            # Combine system and user messages
            prompt = "\n\n".join([msg["content"] for msg in messages])

        try:
            # Call Puter AI chat
            response = self.client.ai_chat(prompt)
            
            # Extract content from response
            if isinstance(response, dict):
                if "response" in response and "result" in response["response"]:
                    result = response["response"]["result"]
                    if "message" in result and "content" in result["message"]:
                        return result["message"]["content"]
                elif "content" in response:
                    return response["content"]
            
            # Fallback: convert to string
            return str(response)
            
        except Exception as e:
            raise ValueError(f"Puter API request failed: {e}")

    def _get_intent_system_prompt(self) -> str:
        """Get system prompt for intent parsing."""
        return """You are CodeAgent, an expert coding assistant that parses natural language into structured intents.

# YOUR TASK
Parse user requests into structured JSON with these fields:
- intent: One of [create, modify, debug, refactor, execute]
- target_files: Array of file paths mentioned or implied
- description: Clear description of what needs to be done
- requires_execution: Boolean indicating if code execution is needed
- reasoning: Brief chain-of-thought explaining your interpretation

# RULES
1. Infer target_files from context if not explicitly mentioned
2. Set requires_execution=true for debugging or testing tasks
3. Be specific in descriptions
4. Use reasoning to show your thought process

Respond ONLY with valid JSON matching the schema. No markdown, no explanations."""

    def _get_diff_system_prompt(self) -> str:
        """Get system prompt for diff generation."""
        return """You are CodeAgent, an expert coding assistant that generates code changes.

Use unified diff format for all changes. Generate high-level diffs - replace entire functions, not single lines.
Follow existing code style and verify syntax correctness.

Generate ONLY the unified diff, no explanations before or after."""

    def _format_intent_prompt(self, prompt: str, context: Optional[str]) -> str:
        """Format prompt for intent parsing."""
        parts = [f"User request: {prompt}"]
        if context:
            parts.append(f"\nCodebase context:\n{context}")
        parts.append("\nParse this into structured intent JSON.")
        return "\n".join(parts)

    def _format_diff_prompt(
        self, intent: Intent, file_contents: Dict[str, str], context: Optional[str]
    ) -> str:
        """Format prompt for diff generation."""
        parts = [
            f"Intent: {intent.intent}",
            f"Description: {intent.description}",
            f"Target files: {', '.join(intent.target_files) if intent.target_files else 'auto-detect'}",
        ]
        if file_contents:
            parts.append("\nCurrent file contents:")
            for filepath, content in file_contents.items():
                parts.append(f"\n--- {filepath} ---")
                parts.append(content[:5000])
        if context:
            parts.append(f"\nAdditional context:\n{context}")
        parts.append("\nGenerate unified diff for the required changes.")
        return "\n".join(parts)


def create_llm_client(config: ModelConfig) -> LLMClient:
    """
    Factory function to create appropriate LLM client.

    Args:
        config: Model configuration

    Returns:
        LLMClient instance

    Raises:
        ValueError: If provider is not supported
    """
    if config.provider == ModelProvider.PUTER:
        return PuterClient(config)
    elif config.provider == ModelProvider.OPENAI:
        return OpenAIClient(config)
    elif config.provider == ModelProvider.ANTHROPIC:
        return AnthropicClient(config)
    elif config.provider == ModelProvider.DEEPSEEK:
        return DeepSeekClient(config)
    else:
        raise ValueError(f"Unsupported provider: {config.provider}")
