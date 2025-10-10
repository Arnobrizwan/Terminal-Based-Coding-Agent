# DeepSeek Setup Guide

DeepSeek is now supported as a cost-effective LLM provider for CodeAgent!

## Why DeepSeek?

- **Cost-Effective**: Significantly cheaper than OpenAI/Anthropic
- **OpenAI-Compatible API**: Easy integration
- **Specialized Models**: `deepseek-chat` for general tasks, `deepseek-coder` for coding

## Setup Instructions

### 1. DeepSeek API Setup Guide

Your DeepSeek API key: `sk-6a54dce7968c48f9afadb7e7ca8e1bc2`

**⚠️ IMPORTANT: Your DeepSeek account needs credits added before use!**

Current Status: **Insufficient Balance** - Please add credits at https://platform.deepseek.com/

### 2. Set Environment Variable

```bash
export DEEPSEEK_API_KEY="sk-6a54dce7968c48f9afadb7e7ca8e1bc2"
```

**Make it permanent** (add to `~/.zshrc` or `~/.bashrc`):

```bash
echo 'export DEEPSEEK_API_KEY="sk-6a54dce7968c48f9afadb7e7ca8e1bc2"' >> ~/.zshrc
source ~/.zshrc
```

### 3. Verify Setup

```bash
agent config
```

Should show:
```
DeepSeek API Key    ✓ Set
```

### 4. Test It Out

```bash
# DeepSeek will be used by default if key is set
agent "add error handling to test.py"

# Or explicitly choose model
agent --model deepseek-chat "refactor this code"
agent --model deepseek-coder "optimize this algorithm"
```

## Available Models

### deepseek-chat
- General-purpose conversational model
- Good for understanding requirements and planning
- **Use for**: Intent parsing, general coding tasks

### deepseek-coder
- Specialized for code generation and analysis
- Optimized for programming tasks
- **Use for**: Complex refactoring, algorithm optimization

## Usage Examples

### Basic Usage (Auto-selects DeepSeek)

```bash
cd your-project
agent "add JWT authentication to the API"
```

### Explicit Model Selection

```bash
# Use DeepSeek Chat
agent --model deepseek-chat "explain this codebase"

# Use DeepSeek Coder
agent --model deepseek-coder "refactor database queries for performance"
```

### Compare with Other Models

```bash
# Try with DeepSeek
agent --model deepseek-coder "optimize this function"

# Compare with GPT-4 (if you have OpenAI key)
agent --model gpt-4 "optimize this function"

# Compare with Claude (if you have Anthropic key)
agent --model claude-3-sonnet "optimize this function"
```

## Cost Comparison

Approximate costs per 1M tokens:

| Provider | Model | Input | Output |
|----------|-------|-------|--------|
| DeepSeek | deepseek-chat | $0.14 | $0.28 |
| DeepSeek | deepseek-coder | $0.14 | $0.28 |
| OpenAI | gpt-4-turbo | $10.00 | $30.00 |
| Anthropic | claude-3-sonnet | $3.00 | $15.00 |

**DeepSeek is ~70x cheaper than GPT-4!**

## API Endpoint

DeepSeek uses an OpenAI-compatible API:
- **Base URL**: `https://api.deepseek.com`
- **Format**: Same as OpenAI API
- **Authentication**: Bearer token in header

## Troubleshooting

### "DEEPSEEK_API_KEY environment variable not set"

**Solution**: Set the environment variable:
```bash
export DEEPSEEK_API_KEY="sk-6a54dce7968c48f9afadb7e7ca8e1bc2"
```

### "Empty response from DeepSeek"

**Possible causes**:
1. Invalid API key
2. Network issues
3. Rate limiting

**Solution**: Check your API key and try again.

### Rate Limits

DeepSeek has rate limits. If you hit them:
- Wait a few seconds and retry
- Use `--yolo` flag to reduce confirmations
- Consider upgrading your DeepSeek plan

## Best Practices

1. **Use deepseek-coder for code tasks**: It's optimized for programming
2. **Use deepseek-chat for planning**: Better for understanding requirements
3. **Start with DeepSeek**: Try it first, fall back to GPT-4 if needed
4. **Monitor costs**: Even though it's cheap, track your usage

## Integration with CodeAgent

DeepSeek is fully integrated with all CodeAgent features:

- ✅ Intent parsing with JSON schema
- ✅ Unified diff generation
- ✅ Error analysis and debugging
- ✅ Multi-file modifications
- ✅ Context-aware code generation
- ✅ Security guardrails
- ✅ Git integration
- ✅ Sandboxed execution (with E2B)

## Performance Tips

1. **Be specific in prompts**: "Add error handling to login.py" works better than "improve code"
2. **Use deepseek-coder for complex tasks**: It's specialized for coding
3. **Trust files to speed up**: `agent trust auth.py` skips confirmations
4. **Use --yolo for automation**: Skip all confirmations for CI/CD

## Example Workflow

```bash
# 1. Set up DeepSeek
export DEEPSEEK_API_KEY="sk-6a54dce7968c48f9afadb7e7ca8e1bc2"

# 2. Verify setup
agent config

# 3. Start coding
cd my-project

# 4. Make changes with DeepSeek
agent --model deepseek-coder "add rate limiting to API endpoints"

# 5. Review and approve
# (CodeAgent shows diff and asks for confirmation)

# 6. Changes applied and committed automatically!
agent history
```

## Switching Between Providers

You can have multiple API keys set and switch between them:

```bash
# Set all keys
export DEEPSEEK_API_KEY="sk-..."
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."

# Use DeepSeek (default if set)
agent "add logging"

# Use GPT-4
agent --model gpt-4 "add logging"

# Use Claude
agent --model claude-3-sonnet "add logging"
```

## Priority Order

If multiple API keys are set, CodeAgent uses this priority:

1. **DeepSeek** (if DEEPSEEK_API_KEY is set)
2. **OpenAI** (if OPENAI_API_KEY is set)
3. **Anthropic** (if ANTHROPIC_API_KEY is set)

Override with `--model` flag.

## Support

- **DeepSeek Docs**: https://platform.deepseek.com/docs
- **CodeAgent Docs**: See README.md
- **Issues**: GitHub Issues

---

**Your DeepSeek API Key**: `sk-6a54dce7968c48f9afadb7e7ca8e1bc2`

**Ready to code!** 🚀

Try it now:
```bash
export DEEPSEEK_API_KEY="sk-6a54dce7968c48f9afadb7e7ca8e1bc2"
agent "your first task here"
```
