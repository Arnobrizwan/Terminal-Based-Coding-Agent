# CodeAgent 🤖

A terminal-based coding agent that writes, executes, and debugs code using AI. Built with Python, powered by LLMs, secured with Firecracker microVMs.

## Features

- 🧠 **Natural Language Interface** - Describe what you want in plain English
- 🔄 **Git-First Architecture** - Every change is versioned and reversible
- 🔒 **Sandboxed Execution** - Code runs in isolated E2B Firecracker microVMs
- 🎨 **Beautiful Terminal UI** - Syntax highlighting, progress bars, and rich formatting
- 🛡️ **Security Guardrails** - Input validation, output scanning, and resource limits
- 📝 **Unified Diff Format** - Clear, semantic code changes (3X less lazy than line-by-line)
- 💾 **Persistent State** - SQLite-backed conversation history and session resumption

## Quick Start

### Installation

```bash
pip install -e .
```

### Setup API Keys

```bash
# 🎉 FREE OPTIONS: No API keys needed!
# Access GPT-4, Claude 3, Llama 3, Grok, and more - completely FREE!

agent --model free-gpt-4 "your task"           # FREE GPT-4!
agent --model free-claude-3-opus "your task"   # FREE Claude!
agent --model free-llama-3-70b "your task"     # FREE Llama!
agent --model grok-4 "your task"               # FREE Grok!

# Or use paid providers (optional):

# DeepSeek (cost-effective)
export DEEPSEEK_API_KEY="sk-..."

# OpenAI (paid)
export OPENAI_API_KEY="sk-..."

# Anthropic (paid)
export ANTHROPIC_API_KEY="sk-ant-..."

# E2B for sandboxed execution (optional)
export E2B_API_KEY="..."
```

### Basic Usage

```bash
# Simple code modification
agent "add error handling to login.py"

# Create new functionality
agent "add JWT auth to the API"

# Debug issues
agent "debug why tests are failing"

# Choose specific FREE model (no API key needed!)
agent --model free-gpt-4 "refactor database queries"        # FREE GPT-4!
agent --model free-claude-3-opus "analyze this codebase"    # FREE Claude!
agent --model free-llama-3-70b "optimize this algorithm"    # FREE Llama!
agent --model grok-4 "explain this in a fun way"            # FREE Grok!

# Or use paid models (requires API keys)
agent --model deepseek-chat "task"  # Cheap
agent --model gpt-4 "task"          # Premium

# Skip confirmations (trust mode)
agent --yolo "add logging to all functions"
```

### Session Management

```bash
# List conversation history
agent list

# Resume previous session
agent resume

# Undo last change
agent undo

# Undo multiple changes
agent undo 3

# View commit history
agent history

# Restore specific version
agent restore a3f9d2e
```

## Architecture

```
┌─────────────────┐
│ Request Handler │  Parse natural language → structured intent
└────────┬────────┘
         │
┌────────▼────────┐
│  Code Manager   │  Generate diffs → validate → apply changes
└────────┬────────┘
         │
┌────────▼────────┐
│ Execution Engine│  Spawn E2B microVM → execute → capture output
└────────┬────────┘
         │
┌────────▼────────┐
│  State Manager  │  SQLite persistence → session resumption
└─────────────────┘
```

### Core Components

1. **Request Handler** - Parses natural language using LLM with JSON schema validation
2. **Code Manager** - Generates unified diff patches, validates syntax, applies changes
3. **Execution Engine** - Runs code in E2B Firecracker microVMs with resource limits
4. **State Manager** - Tracks conversation history, file modifications, execution results

## Security

### Multi-Layer Protection

- **Hardware Isolation** - Firecracker microVMs (separate kernel per sandbox)
- **Resource Limits** - 512MB RAM, 0.5 CPU, 30s timeout
- **Network Isolation** - No external network access by default
- **Input Guardrails** - Blocks prompt injection, dangerous patterns
- **Output Validation** - AST parsing, SQL injection detection, secret scanning
- **Human-in-the-Loop** - Preview and approve all changes before applying

### Progressive Trust System

```bash
# First time: Always asks permission
agent "modify auth.py"
> Apply changes? [y/n/e/q]

# Whitelist specific files
agent trust auth.py

# Future changes to auth.py skip confirmation
agent "add logging to auth.py"
> ✓ Changes applied (trusted file)

# Or use --yolo for full automation
agent --yolo "update all docstrings"
```

## Configuration

Configuration stored in `~/.codeagent/config.json`:

```json
{
  "default_model": "gpt-4-turbo-preview",
  "auto_commit": true,
  "sandbox_timeout": 30,
  "max_context_tokens": 25000,
  "trusted_files": ["auth.py", "utils.py"],
  "rate_limit": 100
}
```

## Development

### Setup Development Environment

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=codeagent --cov-report=html

# Format code
black codeagent/
ruff check codeagent/

# Type checking
mypy codeagent/
```

### Project Structure

```
codeagent/
├── pyproject.toml              # Dependencies, entry point
├── README.md
├── codeagent/
│   ├── __init__.py
│   ├── __main__.py             # CLI entry point
│   ├── cli.py                  # Click commands
│   ├── agent.py                # Core agent orchestration
│   ├── llm_client.py           # LLM abstraction layer
│   ├── diff_manager.py         # Diff generation and application
│   ├── sandbox.py              # E2B integration
│   ├── state.py                # SQLite state management
│   ├── guardrails.py           # Input/output validation
│   └── git_ops.py              # Git operations
└── tests/
    ├── test_agent.py
    ├── test_diff_manager.py
    ├── test_guardrails.py
    └── test_sandbox.py
```

## Examples

### Example 1: Add Rate Limiting

```bash
$ agent "Add rate limiting to the /api/login endpoint - max 5 attempts per minute per IP"

Analyzing request... ✓
Intent: modify 2 files
Target: api/auth.py, middleware/rate_limit.py

Proposed changes:
━━━━━━━━━━━━━━━━━━━━━━
+ Add rate_limit decorator to login endpoint
+ Create new rate limiting middleware with Redis

Preview diff? [y/n] y

--- a/api/auth.py
+++ b/api/auth.py
@@ ... @@
+from middleware.rate_limit import rate_limit
+
 @app.route('/api/login', methods=['POST'])
+@rate_limit(max_requests=5, window=60)
 def login():
     username = request.json.get('username')
     password = request.json.get('password')

Apply changes? [y/n] y
✓ Changes applied
✓ Committed: "Add rate limiting to login endpoint"

Run tests in sandbox? [y/n] y
Running tests... ⠋
✓ All tests passed (2.3s)
```

### Example 2: Debug Failing Tests

```bash
$ agent "debug why login tests are failing"

Analyzing request... ✓
Intent: debug
Target: tests/test_auth.py

Running tests in sandbox... ⠋
✗ Test failed: test_login_with_invalid_credentials

Error: AssertionError: Expected 401, got 500
  File "tests/test_auth.py", line 45
    assert response.status_code == 401

Root cause: Missing error handling for database connection

Proposed fix:
━━━━━━━━━━━━━━━━━━━━━━
+ Add try-except block in authenticate()
+ Return 401 on database errors

Apply fix? [y/n] y
✓ Changes applied
✓ Tests now passing ✓
```

## Roadmap

### v0.1 (Week 1-2) ✅
- [x] Core CLI with Click
- [x] LLM integration (OpenAI/Anthropic)
- [x] Intent parsing with JSON schema
- [x] Unified diff generation
- [x] Git auto-commit
- [x] E2B sandbox execution
- [x] Rich terminal UI
- [x] SQLite state management

### v0.2 (Week 3)
- [ ] Input/output guardrails
- [ ] Progressive permission system
- [ ] Comprehensive test suite
- [ ] Security audit
- [ ] Documentation polish

### v1.0 (Future)
- [ ] Multi-file refactoring
- [ ] Context compression
- [ ] Custom model fine-tuning
- [ ] Team collaboration features
- [ ] Plugin system

## FAQ

**Q: Which LLM models are supported?**  
A: OpenAI (GPT-4, GPT-4 Turbo) and Anthropic (Claude 3 Opus, Sonnet, Haiku). Default is GPT-4 Turbo.

**Q: How secure is code execution?**  
A: Very secure. E2B uses Firecracker microVMs (same tech as AWS Lambda) with hardware-level isolation. Each execution runs in a fresh VM with no network access and strict resource limits.

**Q: Can I use this in CI/CD?**  
A: Yes! Use `--yolo` flag to skip confirmations. Set API keys as environment variables.

**Q: What happens if the agent makes a mistake?**  
A: Every change is a git commit. Use `agent undo` to instantly rollback. You can also preview all diffs before applying.

**Q: Does it work with any programming language?**  
A: Yes, but Python has the best support. The agent can generate code in any language, but syntax validation is Python-specific.

## License

MIT License - see LICENSE file for details

## Contributing

Contributions welcome! Please read CONTRIBUTING.md first.

## Acknowledgments

- Built with [Click](https://click.palletsprojects.com/)
- Powered by [OpenAI](https://openai.com/) and [Anthropic](https://anthropic.com/)
- Sandboxed execution via [E2B](https://e2b.dev/)
- Terminal UI with [Rich](https://rich.readthedocs.io/)
- Diff engine from [diff-match-patch](https://github.com/google/diff-match-patch)

---

**Built in Windsurf IDE with Claude Sonnet 4** 🏄‍♂️
