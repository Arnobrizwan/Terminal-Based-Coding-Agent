# Setup Guide

Complete setup instructions for CodeAgent.

## Prerequisites

- **Python 3.11+** (required)
- **Git** (required for version control)
- **API Keys** (at least one LLM provider required):
  - OpenAI API key (recommended) - [Get key](https://platform.openai.com/api-keys)
  - Anthropic API key (alternative) - [Get key](https://console.anthropic.com/)
  - E2B API key (optional, for sandboxed execution) - [Get key](https://e2b.dev/docs)

## Installation

### Option 1: Install from Source (Recommended for Development)

```bash
# Clone repository
git clone https://github.com/arnobrizwan/Terminal-Based-Coding-Agent.git
cd Terminal-Based-Coding-Agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in editable mode with dev dependencies
pip install -e ".[dev]"
```

### Option 2: Install from PyPI (Coming Soon)

```bash
pip install codeagent
```

## Configuration

### 1. Set Up API Keys

Create a `.env` file or export environment variables:

```bash
# OpenAI (recommended)
export OPENAI_API_KEY="sk-..."

# Or Anthropic
export ANTHROPIC_API_KEY="sk-ant-..."

# E2B for sandboxed execution (optional but recommended)
export E2B_API_KEY="..."
```

**Permanent Setup (macOS/Linux):**

Add to `~/.bashrc`, `~/.zshrc`, or `~/.bash_profile`:

```bash
export OPENAI_API_KEY="sk-..."
export E2B_API_KEY="..."
```

Then reload:
```bash
source ~/.zshrc  # or ~/.bashrc
```

**Windows:**

```powershell
# PowerShell
$env:OPENAI_API_KEY="sk-..."
$env:E2B_API_KEY="..."

# Or set permanently via System Properties > Environment Variables
```

### 2. Verify Installation

```bash
# Check version
agent version

# Check configuration
agent config
```

Expected output:
```
Configuration:

Setting                Value
─────────────────────────────────────
OpenAI API Key        ✓ Set
Anthropic API Key     ✗ Not set
E2B API Key           ✓ Set
Config Directory      /Users/you/.codeagent
Database              /Users/you/.codeagent/state.db ✓
```

### 3. Test Basic Functionality

```bash
# Create test directory
mkdir test-codeagent
cd test-codeagent
git init

# Create a simple Python file
echo 'def hello():
    print("Hello")' > test.py

# Test CodeAgent
agent "add error handling to test.py"
```

## Getting E2B API Key

E2B provides sandboxed code execution using Firecracker microVMs.

1. **Sign up**: Visit [e2b.dev](https://e2b.dev/docs)
2. **Get API key**: Navigate to dashboard and copy your API key
3. **Set environment variable**: `export E2B_API_KEY="..."`

**Note**: Without E2B, code execution features will be disabled, but code generation and modification will still work.

## Troubleshooting

### Issue: "No LLM API key found"

**Solution**: Ensure you've set either `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`:

```bash
echo $OPENAI_API_KEY  # Should print your key
```

If empty, set it:
```bash
export OPENAI_API_KEY="sk-..."
```

### Issue: "E2B_API_KEY environment variable not set"

**Solution**: This is a warning, not an error. CodeAgent will work without E2B, but code execution will be disabled.

To enable execution:
```bash
export E2B_API_KEY="your-key"
```

### Issue: "git: command not found"

**Solution**: Install Git:

- **macOS**: `brew install git` or download from [git-scm.com](https://git-scm.com/)
- **Ubuntu/Debian**: `sudo apt install git`
- **Windows**: Download from [git-scm.com](https://git-scm.com/)

### Issue: "ModuleNotFoundError"

**Solution**: Reinstall dependencies:

```bash
pip install --upgrade pip
pip install -e ".[dev]"
```

### Issue: Permission denied when running `agent`

**Solution**: Ensure the package is installed correctly:

```bash
pip install -e .
which agent  # Should show path to installed command
```

## Development Setup

For contributing or development:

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

## Configuration Files

CodeAgent stores configuration in `~/.codeagent/`:

```
~/.codeagent/
├── config.json          # User configuration (future)
├── state.db            # SQLite database
└── sessions/           # Session history (future)
```

## Next Steps

1. **Read the README**: [README.md](README.md)
2. **Try examples**: See examples in README
3. **Join community**: Discord link in README
4. **Report issues**: GitHub Issues

## Uninstallation

```bash
# Uninstall package
pip uninstall codeagent

# Remove configuration (optional)
rm -rf ~/.codeagent
```

## Support

- **Documentation**: [README.md](README.md)
- **Issues**: [GitHub Issues](https://github.com/arnobrizwan/Terminal-Based-Coding-Agent/issues)
- **Contributing**: [CONTRIBUTING.md](CONTRIBUTING.md)
