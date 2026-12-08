---
paths:
  - "**/*.py"
---

# MCP conventions

- MCP tools and the MCP response models have outside-facing docstrings: the LLM reads them
- On claude.ai the LLM reads only the tools. It cannot read the server's MCP prompts or resources
  (https://github.com/anthropics/claude-ai-mcp/issues/23). It does not get the server's
  `instructions` either (https://github.com/anthropics/claude-ai-mcp/issues/93). So guidance for
  the LLM, such as how to read the data, goes in a tool's docstring or in a tool that returns the
  guide. In a prompt, a resource or `instructions`, it never reaches the LLM on claude.ai, and no
  test shows the loss
- A tool's docstring may end with an `Args:` section, the one exception to the rule on parameter
  lists: fastmcp writes it into the tool's schema as the parameter descriptions the LLM reads. It
  goes last, because fastmcp keeps only the text before it as the tool's description and drops the
  `Returns:` and `Raises:` sections
