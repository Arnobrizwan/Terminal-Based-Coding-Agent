# CodeAgent Quick Reference

## 🎉 FREE Models (No API Key Needed!)

```bash
# Best Quality
agent --model free-gpt-4 "your task"              # GPT-4 Turbo - FREE!

# Best Analysis  
agent --model free-claude-3-opus "your task"      # Claude 3 Opus - FREE!

# Best Open Source
agent --model free-llama-3-70b "your task"        # Llama 3 70B - FREE!

# Most Fun
agent --model grok-4 "your task"                  # Grok 4 - FREE!

# Fast & Free
agent --model free-gpt-3.5 "your task"            # GPT-3.5 - FREE!
agent --model free-llama-3-8b "your task"         # Llama 3 8B - FREE!

# More Options
agent --model free-claude-3-sonnet "your task"    # Claude Sonnet - FREE!
agent --model free-liquid-ai "your task"          # Liquid AI - FREE!
agent --model free-kimi-k2 "your task"            # Kimi K2 - FREE!
```

## 💰 Paid Models (API Key Required)

```bash
# DeepSeek (Cheapest)
export DEEPSEEK_API_KEY="sk-..."
agent --model deepseek-chat "your task"           # $0.14/1M tokens

# OpenAI (Premium)
export OPENAI_API_KEY="sk-..."
agent --model gpt-4 "your task"                   # $10/1M tokens

# Anthropic (Premium)
export ANTHROPIC_API_KEY="sk-ant-..."
agent --model claude-3-sonnet "your task"         # $3/1M tokens
```

## 🚀 Common Commands

```bash
# Basic usage (uses free model by default)
agent "add error handling to login.py"

# Specific model
agent --model free-gpt-4 "refactor this code"

# Skip confirmations
agent --yolo "add logging"

# Undo last change
agent undo

# Undo multiple changes
agent undo 3

# View history
agent history

# List conversations
agent list

# Trust a file (skip future confirmations)
agent trust auth.py

# Show configuration
agent config

# Show statistics
agent stats
```

## 📊 Model Comparison

| Model | Cost | Speed | Quality | Best For |
|-------|------|-------|---------|----------|
| **free-gpt-4** | FREE | ⚡⚡⚡ | ⭐⭐⭐⭐⭐ | Complex tasks |
| **free-claude-3-opus** | FREE | ⚡⚡ | ⭐⭐⭐⭐⭐ | Analysis |
| **free-llama-3-70b** | FREE | ⚡⚡⚡⚡ | ⭐⭐⭐⭐ | Open source |
| **grok-4** | FREE | ⚡⚡⚡ | ⭐⭐⭐⭐ | Creative |
| **free-gpt-3.5** | FREE | ⚡⚡⚡⚡⚡ | ⭐⭐⭐ | Quick tasks |
| **free-llama-3-8b** | FREE | ⚡⚡⚡⚡⚡ | ⭐⭐⭐ | Fast fixes |
| **deepseek-chat** | $0.14 | ⚡⚡⚡⚡ | ⭐⭐⭐⭐ | Cost-effective |
| **gpt-4** | $10 | ⚡⚡⚡ | ⭐⭐⭐⭐⭐ | Premium |

## 💡 Tips

### Start with FREE Models
```bash
# Always try free first
agent --model free-gpt-4 "task"

# Only use paid if needed
agent --model gpt-4 "task"
```

### Match Model to Task
```bash
# Complex refactoring
agent --model free-gpt-4 "refactor entire auth system"

# Quick bug fix
agent --model free-llama-3-8b "fix this typo"

# Code analysis
agent --model free-claude-3-opus "analyze security"

# Creative solution
agent --model grok-4 "design innovative approach"
```

### Experiment Freely
```bash
# Try different approaches - all free!
agent --model free-gpt-4 "implement feature A"
agent undo
agent --model free-claude-3-opus "implement feature A"
agent undo
agent --model free-llama-3-70b "implement feature A"
```

## 🔥 Example Workflows

### Feature Development
```bash
# 1. Plan (FREE)
agent --model free-claude-3-opus "analyze requirements"

# 2. Implement (FREE)
agent --model free-gpt-4 "create user authentication"

# 3. Debug (FREE)
agent --model free-llama-3-70b "debug login issues"

# 4. Test (FREE)
agent --model free-gpt-4 "add unit tests"

# Total: $0.00 ✨
```

### Code Review
```bash
# Thorough analysis (FREE)
agent --model free-claude-3-opus "review this PR"
agent --model free-claude-3-opus "check security"
agent --model free-claude-3-opus "suggest improvements"

# Total: $0.00 ✨
```

### Quick Fixes
```bash
# Fast responses (FREE)
agent --model free-llama-3-8b "fix syntax error"
agent --model free-gpt-3.5 "add docstring"

# Total: $0.00 ✨
```

## 📚 Documentation

- **FREE_AI_APIS.md** - Complete guide to all free models
- **GROK_FREE_API.md** - Grok-specific guide
- **DEEPSEEK_SETUP.md** - DeepSeek setup (paid)
- **README.md** - Full documentation

## 🆘 Troubleshooting

### No API Keys Set
```bash
# Works automatically with free models!
agent --model free-gpt-4 "task"
```

### Model Not Responding
```bash
# Try a different free model
agent --model free-claude-3-opus "task"
```

### Want Better Quality
```bash
# Use GPT-4 or Claude Opus (both FREE!)
agent --model free-gpt-4 "task"
agent --model free-claude-3-opus "task"
```

## 🎯 Remember

- **10 FREE models** available - no API keys needed!
- **Start with free** - only use paid if necessary
- **Experiment freely** - no cost pressure
- **All features work** - full CodeAgent capabilities

## 🚀 Get Started

```bash
# Just pick a free model and go!
agent --model free-gpt-4 "let's build something amazing"
```

**Cost: $0.00 forever!** ✨
