"""LLM client abstraction supporting FREE Puter API via putergenai."""

import json
import os
import requests
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from anthropic import Anthropic
from openai import OpenAI
from pydantic import BaseModel
from putergenai import PuterClient as PuterGenAIClient

from codeagent.models import Intent, ModelConfig, ModelProvider


class LLMClient(ABC):
    """Abstract base class for LLM clients."""

    def __init__(self, config: ModelConfig):
        """
        Initialize LLM client.

        Args:
            config: Model configuration
        """
        self.config = config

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

        # Extract JSON from response
        content = response.strip()
        try:
            intent_data = json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            intent_data = json.loads(content)

        return Intent(**intent_data)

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

        # Extract JSON from response
        content = response.strip()
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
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

        content = message.content[0].text
        # Extract JSON from response (Claude sometimes adds explanation)
        json_match = json.loads(self._extract_json(content))
        return Intent(**json_match)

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

        content = message.content[0].text
        return json.loads(self._extract_json(content))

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

    def _extract_json(self, text: str) -> str:
        """Extract JSON from text that may contain explanations."""
        # Try to find JSON object in the text
        import re

        json_pattern = r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}"
        matches = re.findall(json_pattern, text, re.DOTALL)

        if matches:
            return matches[0]

        return text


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

    PUTER_CREDS_FILE = os.path.expanduser("~/.puter_credentials")

    def __init__(self, config: ModelConfig):
        """Initialize Puter client using putergenai."""
        super().__init__(config)
        self.client = PuterGenAIClient()
        self._ensure_authenticated()

    def _ensure_authenticated(self):
        """Ensure client is authenticated with Puter."""
        # Check if already has token
        if self.client.token:
            return

        # Try to load saved credentials
        username, password = self._load_credentials()
        
        if username and password:
            try:
                self.client.login(username, password)
                return
            except Exception as e:
                print(f"⚠️  Saved credentials failed: {e}")

        # Need to login
        print("\n🔐 Puter Login Required")
        print("Please login with your Puter account (Arnob0000 / arnobrizwan23@gmail.com)")
        
        username = input("Username: ").strip()
        password = input("Password: ").strip()
        
        try:
            self.client.login(username, password)
            # Save credentials for future use
            self._save_credentials(username, password)
            print("✅ Logged in successfully!\n")
        except Exception as e:
            raise ValueError(f"Failed to login to Puter: {e}")

    def _load_credentials(self) -> tuple[Optional[str], Optional[str]]:
        """Load saved Puter credentials."""
        try:
            if os.path.exists(self.PUTER_CREDS_FILE):
                with open(self.PUTER_CREDS_FILE, 'r') as f:
                    data = json.load(f)
                    return data.get("username"), data.get("password")
        except Exception:
            pass
        return None, None

    def _save_credentials(self, username: str, password: str):
        """Save Puter credentials for future use."""
        try:
            data = {"username": username, "password": password}
            with open(self.PUTER_CREDS_FILE, 'w') as f:
                json.dump(data, f, indent=2)
            # Set restrictive permissions
            os.chmod(self.PUTER_CREDS_FILE, 0o600)
        except Exception:
            pass  # Non-critical failure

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

        # Extract JSON from response
        content = response.strip()
        try:
            intent_data = json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            intent_data = json.loads(content)

        return Intent(**intent_data)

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

        # Extract JSON from response
        content = response.strip()
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            return json.loads(content)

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
