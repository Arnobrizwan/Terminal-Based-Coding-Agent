"""
Data models for CodeAgent using Pydantic for validation.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class IntentType(str, Enum):
    """Types of intents the agent can handle."""

    CREATE = "create"
    MODIFY = "modify"
    DEBUG = "debug"
    REFACTOR = "refactor"
    EXECUTE = "execute"


class Intent(BaseModel):
    """Structured representation of user intent parsed from natural language."""

    intent: IntentType = Field(..., description="The type of action to perform")
    target_files: List[str] = Field(
        default_factory=list, description="Files to be modified or created"
    )
    description: str = Field(..., description="Detailed description of the task")
    requires_execution: bool = Field(
        default=False, description="Whether code execution is needed"
    )
    reasoning: Optional[str] = Field(
        None, description="Chain-of-thought reasoning for the intent"
    )

    class Config:
        use_enum_values = True


@dataclass
class CodeChange:
    """Represents a code change with diff and git metadata."""

    filepath: str
    diff: str
    commit_hash: Optional[str] = None
    timestamp: Optional[datetime] = None
    description: Optional[str] = None


@dataclass
class ExecutionResult:
    """Results from sandboxed code execution."""

    output: str
    exit_code: int
    duration_ms: int
    error: Optional[str] = None
    sandbox_id: Optional[str] = None


@dataclass
class Conversation:
    """A conversation session with the agent."""

    id: int
    timestamp: datetime
    prompt: str
    intent: Intent
    response: str
    model: str
    changes: List[CodeChange]
    execution: Optional[ExecutionResult] = None


class ModelProvider(str, Enum):
    """Supported LLM providers."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    DEEPSEEK = "deepseek"
    GROK = "grok"
    PUTER_OPENAI = "puter-openai"
    PUTER_CLAUDE = "puter-claude"
    PUTER_LLAMA = "puter-llama"
    PUTER_OPENROUTER = "puter-openrouter"
    PUTER_LIQUID = "puter-liquid"
    PUTER_KIMI = "puter-kimi"


class ModelConfig(BaseModel):
    """Configuration for LLM model selection."""

    provider: ModelProvider
    model_name: str
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, gt=0)
    timeout: int = Field(default=60, gt=0)

    class Config:
        use_enum_values = True


class SafetyConfig(BaseModel):
    """Configuration for safety guardrails."""

    enable_input_validation: bool = True
    enable_output_validation: bool = True
    enable_sandbox: bool = True
    sandbox_timeout: int = Field(default=30, gt=0, le=300)
    sandbox_memory_mb: int = Field(default=512, gt=0, le=4096)
    max_file_size_kb: int = Field(default=1024, gt=0)
    rate_limit_per_hour: int = Field(default=100, gt=0)


class AgentConfig(BaseModel):
    """Main configuration for the CodeAgent."""

    model: ModelConfig
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    auto_commit: bool = True
    max_context_tokens: int = Field(default=25000, gt=0)
    trusted_files: List[str] = Field(default_factory=list)
    workspace_path: str = Field(default=".")

    class Config:
        use_enum_values = True
