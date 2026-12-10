# CodeAgent 🤖

> **Prototype.** A portfolio project, not a deployed service. [![CI](https://github.com/Arnobrizwan/Terminal-Based-Coding-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Arnobrizwan/Terminal-Based-Coding-Agent/actions/workflows/ci.yml)

A terminal coding agent. It plans file edits, shows a diff for approval, commits through Git with rollback, and can run code inside an E2B microVM. The default model provider is Puter.ai, which needs a Puter login instead of an API key.

## 🎉 Features

- **🔑 No API key by default** - Uses Puter.ai after a one-time login
- **🧠 Natural Language** - Describe what you want in plain English
- **🔒 Sandboxed Execution** - Safe code execution using E2B Firecracker microVMs
- **🔄 Git Integration** - Automatic commits, rollback, and history tracking
- **🛡️ Security Guardrails** - Input validation, output sanitization, human-in-the-loop
- **💾 Session Persistence** - Resume conversations and undo changes
- **🎨 Terminal UI** - Syntax highlighting, progress bars and rich formatting

## 🚀 Quick Start

### Installation

```bash
pip install -e .
```

### Setup

```bash
# E2B Sandbox API Key (for safe code execution)
export E2B_API_KEY="your-e2b-api-key"

# Add to your shell profile for persistence (optional):
echo 'export E2B_API_KEY="your-e2b-api-key"' >> ~/.zshrc
source ~/.zshrc
```

### First Use

```bash
agent "create a hello world function"

# On first run, you'll be prompted to login to Puter:
# 🔐 Puter Login Required
# Username: [your Puter username]
# Password: [your Puter password]

# The session token stays in-memory only.
# To skip future prompts without saving your password, export the token securely:
# export PUTER_API_TOKEN="<session-token>"
```

## 💡 Usage Examples

### Basic Commands

```bash
# Simple code modification
agent "add error handling to login.py"

# Create new functionality
agent "create a REST API endpoint for user registration"

# Debug issues
agent "debug why the tests are failing"

# Refactor code
agent "refactor the database queries to use async/await"
```

### Model Selection

```bash
# Use Puter (default)
agent "your task"

# Or specify Puter explicitly
agent --model puter "your task"

# Optional: Use paid providers if you have API keys
agent --model gpt-4 "your task"              # Requires OPENAI_API_KEY
agent --model claude-3-sonnet "your task"    # Requires ANTHROPIC_API_KEY
agent --model deepseek-chat "your task"      # Requires DEEPSEEK_API_KEY
```

### Advanced Options

```bash
# Skip confirmations (trust mode)
agent --yolo "add logging to all functions"

# Specify workspace
agent --workspace /path/to/project "your task"
```

### Example CLI Transcript

```text
$ agent "add logging to login.py"
Analyzing request...
Parsed Intent: modify login.py
Proposed Changes:
  • login.py (+3 / -0)
Apply these changes? [y/n/e/q]: y
✓ Changes applied: 1 file

$ agent status
Repository Status:
  • login.py (modified)
```

The demo script (`examples/demo.py`) mirrors these flows using the mock sandbox
and LLM clients. Because those mocks skip real network calls, execution output
and timing are approximate and intended solely for onboarding walkthroughs.

### Session Management

```bash
# List conversation history
agent list

# Undo last change
agent undo

# Undo multiple changes
agent undo 3

# View commit history
agent history
```

## 🏗️ Architecture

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

1. **Request Handler** - Parses natural language using Puter AI (GPT-4.1-nano)
2. **Code Manager** - Generates unified diff patches, validates syntax
3. **Execution Engine** - Runs code in E2B Firecracker microVMs with resource limits
4. **State Manager** - Tracks conversation history, file modifications, git commits

## 🔒 Security

### Multi-Layer Protection

- **Hardware Isolation** - Firecracker microVMs (separate kernel per execution)
- **Resource Limits** - 512MB RAM, 0.5 CPU, 30s timeout
- **Network Isolation** - No external network access by default
- **Input Guardrails** - Blocks prompt injection, dangerous patterns
- **Output Validation** - AST parsing, SQL injection detection, shell escape validation
- **Human-in-the-Loop** - Preview and approve all changes before applying

## 💰 Cost Comparison

| Provider | Cost | Auth Method | Status |
|----------|------|-------------|--------|
| **Puter** | No API key | Login once | ✅ **Default** |
| DeepSeek | $0.14/1M tokens | API Key | ✅ Optional |
| OpenAI GPT-4 | $10/1M tokens | API Key | ✅ Optional |
| Anthropic Claude | $3/1M tokens | API Key | ✅ Optional |

## 🛠️ Development

### Project Structure

```
codeagent/
├── agent.py          # Main orchestration
├── llm_client.py     # Puter + LLM integrations
├── cli.py            # Command-line interface
├── diff_manager.py   # Unified diff generation
├── git_ops.py        # Git operations
├── guardrails.py     # Security validation
├── sandbox.py        # E2B execution
├── state.py          # SQLite persistence
└── models.py         # Pydantic data models
```

### Running Tests

```bash
pytest tests/
```

### Security & Dependency Hygiene

Run security linting with Bandit to catch risky patterns:

```bash
bandit -r codeagent
```

Keep dependencies fresh by running `pip install -e .[dev]` and checking the
`pyproject.toml` changelog entries before submitting pull requests.
Document any new secret-detection regexes in `~/.codeagent/secrets.json` so the
guardrail suite can alert collaborators consistently.

## 📝 How It Works

1. **Parse Intent** - Natural language → structured JSON (intent, files, description)
2. **Generate Diff** - LLM creates unified diff patch
3. **Validate** - Security checks, syntax validation, guardrails
4. **Preview** - Show changes to user for approval
5. **Apply** - Git commit with automatic rollback support
6. **Execute** - Optional sandboxed execution in E2B microVM

## 🎯 Design choices

- Terminal-first: works over SSH and in any editor.
- Whole-file changes are shown as diffs and need approval before they are written.
- Every applied change is a Git commit, so it can be rolled back.
- Code can run in an E2B microVM instead of on the host.

## 🤝 Contributing

Contributions welcome! This project is built with:
- **Python 3.11+**
- **Puter.ai** - default model provider
- **E2B** - Sandboxed execution
- **Rich** - Terminal UI
- **Click** - CLI framework
- **GitPython** - Git operations

## 📄 License

MIT License - See LICENSE file for details

## 🙏 Acknowledgments

- **Puter.ai** - for model access without an API key
- **E2B** - For sandboxed execution infrastructure
- **Anthropic** - For Claude's excellent code generation
- **OpenAI** - For GPT-4 architecture inspiration

## 🚀 Get Started Now!

```bash
# Install
pip install -e .

# Set E2B key
export E2B_API_KEY="your-e2b-api-key"

# Start coding!
agent "create a FastAPI hello world app"
```

**No API keys. No subscriptions. Just code.** ✨
