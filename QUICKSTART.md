# Quick Start Guide

Get up and running with CodeAgent in 5 minutes.

## 1. Install

```bash
# Clone and install
git clone https://github.com/arnobrizwan/Terminal-Based-Coding-Agent.git
cd Terminal-Based-Coding-Agent
pip install -e .
```

## 2. Set API Key

Choose one LLM provider:

**Option A: OpenAI (Recommended)**
```bash
export OPENAI_API_KEY="sk-..."
```

**Option B: Anthropic**
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

**Optional: E2B for Sandboxed Execution**
```bash
export E2B_API_KEY="..."  # Get from https://e2b.dev/docs
```

## 3. Verify Setup

```bash
agent config
```

Should show:
```
✓ OpenAI API Key: Set
✓ E2B API Key: Set (or warning if not set)
```

## 4. Try Your First Command

```bash
# Create a test directory
mkdir my-project
cd my-project
git init

# Create a simple Python file
echo 'def hello():
    print("Hello")' > test.py

# Use CodeAgent to modify it
agent "add error handling to test.py"
```

## 5. Common Commands

```bash
# Modify code
agent "add JWT authentication to api.py"

# Create new files
agent "create a utils.py with email validation"

# Debug issues
agent "debug why the tests are failing"

# Choose specific model
agent --model claude-3-sonnet "refactor database queries"

# Skip confirmations (trust mode)
agent --yolo "add logging to all functions"

# Undo last change
agent undo

# View history
agent history

# Show statistics
agent stats
```

## 6. Workflow Example

```bash
# 1. Start with existing code
cd your-project

# 2. Make changes with CodeAgent
agent "add rate limiting to the login endpoint"

# 3. Review the diff (shown automatically)
# 4. Approve changes (y/n)

# 5. Changes are applied and committed automatically
# 6. If you don't like it, undo
agent undo

# 7. Try again with different prompt
agent "add rate limiting with Redis backend"
```

## 7. Trust Files (Skip Confirmations)

```bash
# Trust a file to skip future confirmations
agent trust auth.py

# Now changes to auth.py are auto-approved
agent "add logging to auth.py"  # No confirmation needed

# Untrust if needed
agent untrust auth.py
```

## 8. Sandboxed Execution

If you have E2B API key set:

```bash
# CodeAgent will automatically run code in sandbox for debugging
agent "debug why the API returns 500 error"

# It will:
# 1. Generate a fix
# 2. Ask if you want to run tests
# 3. Execute in isolated E2B sandbox
# 4. Show results
```

## 9. Tips

- **Be specific**: "Add error handling to login.py" works better than "improve code"
- **Mention files**: "Refactor database.py to use async" is clearer
- **Review diffs**: Always review changes before approving
- **Use undo**: Don't hesitate to undo and try again
- **Trust files**: Trust frequently modified files to speed up workflow

## 10. Troubleshooting

**"No LLM API key found"**
```bash
# Set your API key
export OPENAI_API_KEY="sk-..."
```

**"E2B_API_KEY not set"**
```bash
# This is just a warning. Code generation still works.
# To enable execution, get key from https://e2b.dev/docs
export E2B_API_KEY="..."
```

**"git: command not found"**
```bash
# Install git
brew install git  # macOS
sudo apt install git  # Linux
```

**Changes not working as expected?**
```bash
# Undo and try with more specific prompt
agent undo
agent "add try-except blocks around database calls in auth.py"
```

## Next Steps

- Read full [README.md](README.md) for detailed documentation
- See [SETUP.md](SETUP.md) for advanced configuration
- Check [examples/demo.py](examples/demo.py) for programmatic usage
- Read [CONTRIBUTING.md](CONTRIBUTING.md) to contribute

## Example Session

```bash
$ cd my-api-project

$ agent "add rate limiting to the login endpoint"

🤖 CodeAgent

Validating input... ✓
Analyzing request... ✓

┌─ 📋 Parsed Intent ──────────────────────────────┐
│ Intent: modify                                   │
│ Description: Add rate limiting middleware        │
│ Target Files: api/auth.py, middleware/rate.py   │
│ Requires Execution: false                        │
└──────────────────────────────────────────────────┘

Generating changes... ✓

Proposed Changes:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
--- a/api/auth.py
+++ b/api/auth.py
@@ -1,5 +1,7 @@
+from middleware.rate import rate_limit
+
 @app.route('/api/login', methods=['POST'])
+@rate_limit(max_requests=5, window=60)
 def login():
     username = request.json.get('username')
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Apply these changes? [y/n/e/q]: y

Applying changes... ✓
✓ Changes applied and committed: a3f9d2e

$ agent history

Commit History
┌──────────┬────────────────────────────┬──────────────────┬───────┐
│ Hash     │ Message                    │ Date             │ Files │
├──────────┼────────────────────────────┼──────────────────┼───────┤
│ a3f9d2e  │ Applied: Add rate limiting │ 2025-10-10 17:30 │ 2     │
└──────────┴────────────────────────────┴──────────────────┴───────┘
```

---

**Ready to build? Start with:** `agent "your first task here"`
