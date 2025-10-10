# Changelog

All notable changes to CodeAgent will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2025-10-10

### Added
- Initial release of CodeAgent
- Natural language interface for code generation and modification
- Support for OpenAI (GPT-4, GPT-3.5) and Anthropic (Claude 3) models
- Unified diff format for code changes
- Git-first architecture with automatic commits
- E2B Firecracker microVM sandboxed execution
- SQLite-based conversation history and state management
- Rich terminal UI with syntax highlighting
- Security guardrails (input validation, output scanning, rate limiting)
- Progressive trust system for file permissions
- CLI commands:
  - `agent "prompt"` - Main command
  - `agent undo` - Rollback changes
  - `agent history` - Show commit history
  - `agent list` - List conversations
  - `agent restore` - Restore to specific commit
  - `agent trust/untrust` - Manage trusted files
  - `agent status` - Show repository status
  - `agent config` - Show configuration
  - `agent stats` - Show statistics
- Comprehensive test suite with pytest
- Documentation (README, CONTRIBUTING, examples)

### Security
- Input validation against prompt injection
- Output validation for dangerous code patterns
- Sandboxed execution with resource limits
- Secret scanning in generated code
- Rate limiting for API calls

## [Unreleased]

### Planned for v0.2
- Enhanced context compression for large codebases
- Multi-file refactoring support
- Custom model fine-tuning
- Plugin system for extensibility
- Web dashboard for conversation history
- Team collaboration features
- CI/CD integration examples

### Planned for v1.0
- Production-ready security audit
- Performance optimizations
- Extended language support (JavaScript, Go, Rust)
- Advanced debugging workflows
- Code review automation
- Integration with popular IDEs
