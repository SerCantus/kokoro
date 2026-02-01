# Kokoro - A heart for the AI

Kokoro is a MCP server with multiple tools to help AI assistants to answer with emotions, feelings and be more human-like. 

## Features

- State machine with emotions and feelings

## Setup

1. **Create and activate virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -e .
   pip install pre-commit ruff
   ```

3. **Run MCP server ('http' transport by default):**
  ```bash
  python src/kokoro/main.py
  ```

## Development
- **Install pre-commit hooks:**
   ```bash
   pre-commit install
   ```

# Credits
Thanks to Toraboruta, whose "Kokoro" song inspired this project.
https://www.youtube.com/watch?v=0h8sqfo3QJ4
https://www.youtube.com/watch?v=nEQF7-B9mKw
