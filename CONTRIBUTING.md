# Contributing to CodeAgent

Thank you for your interest in contributing to CodeAgent! This document provides guidelines and instructions for contributing.

## Getting Started

1. **Fork the repository**
   ```bash
   git clone https://github.com/yourusername/codeagent.git
   cd codeagent
   ```

2. **Set up development environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -e ".[dev]"
   ```

3. **Set up API keys**
   ```bash
   export OPENAI_API_KEY="sk-..."
   export ANTHROPIC_API_KEY="sk-ant-..."
   export E2B_API_KEY="..."
   ```

## Development Workflow

1. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Write clean, documented code
   - Follow existing code style
   - Add tests for new functionality

3. **Run tests**
   ```bash
   pytest
   pytest --cov=codeagent --cov-report=html
   ```

4. **Format code**
   ```bash
   black codeagent/
   ruff check codeagent/
   mypy codeagent/
   ```

5. **Commit your changes**
   ```bash
   git add .
   git commit -m "feat: add new feature"
   ```

   Use conventional commit messages:
   - `feat:` - New feature
   - `fix:` - Bug fix
   - `docs:` - Documentation changes
   - `test:` - Test additions/changes
   - `refactor:` - Code refactoring
   - `chore:` - Maintenance tasks

6. **Push and create pull request**
   ```bash
   git push origin feature/your-feature-name
   ```

## Code Style

- **Python**: Follow PEP 8, use Black formatter (line length 100)
- **Type hints**: Use type hints for all function signatures
- **Docstrings**: Use Google-style docstrings
- **Imports**: Group imports (stdlib, third-party, local)

Example:
```python
"""
Module description.
"""

import os
from typing import List, Optional

from rich.console import Console

from codeagent.models import Intent


def process_request(prompt: str, auto_approve: bool = False) -> Optional[Intent]:
    """
    Process user request.

    Args:
        prompt: User's natural language request
        auto_approve: Skip confirmation prompts

    Returns:
        Parsed intent or None if invalid

    Raises:
        ValueError: If prompt is empty
    """
    pass
```

## Testing Guidelines

- Write tests for all new functionality
- Aim for >80% code coverage
- Use pytest fixtures for common setup
- Mock external API calls (LLM, E2B)

Example test:
```python
import pytest

from codeagent.guardrails import InputGuardrails


class TestInputGuardrails:
    """Test input validation."""

    def test_safe_input(self):
        """Test that safe input passes validation."""
        prompt = "Add error handling to login.py"
        is_safe, warnings = InputGuardrails.validate(prompt, strict=False)
        assert is_safe
        assert len(warnings) == 0
```

## Adding New Features

### Adding a New LLM Provider

1. Create client class in `codeagent/llm_client.py`:
   ```python
   class NewProviderClient(LLMClient):
       def generate_intent(self, prompt: str, context: Optional[str] = None) -> Intent:
           # Implementation
           pass
   ```

2. Update `create_llm_client()` factory function

3. Add provider to `ModelProvider` enum in `codeagent/models.py`

4. Add tests in `tests/test_llm_client.py`

### Adding a New Command

1. Add command to `codeagent/cli.py`:
   ```python
   @main.command()
   @click.option("--option", help="Option description")
   def newcommand(option):
       """Command description."""
       # Implementation
       pass
   ```

2. Add corresponding method to `CodeAgent` class if needed

3. Add tests

## Security Considerations

- Never commit API keys or secrets
- Add new security patterns to `guardrails.py` when discovered
- Test security features thoroughly
- Report security vulnerabilities privately

## Documentation

- Update README.md for user-facing changes
- Update docstrings for code changes
- Add examples for new features
- Keep CHANGELOG.md updated

## Pull Request Process

1. Ensure all tests pass
2. Update documentation
3. Add entry to CHANGELOG.md
4. Request review from maintainers
5. Address review feedback
6. Squash commits if requested

## Questions?

- Open an issue for bugs or feature requests
- Start a discussion for questions
- Join our Discord community (link in README)

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
