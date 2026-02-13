# Process Interaction Tool

The `process_interaction` tool is the core mechanism for Kokoro to process user input and update its internal emotional state. It acts as the bridge between raw user input and the assistant's evolving personality state.

## Features

- **Emotional Inference**: Uses an LLM to determine how user input affects the current emotional state based on context.
- **Passive Recall**: Automatically retrieves relevant past memories (using vector search) to inform the emotional context before processing.
- **State Management**: Automatically updates the global `StateMachine` with new emotional values.
- **Behavioral Guidance**: Provides the assistant with the "feelings" they should possess when responding, including potential actions (e.g., **nods**, **smiles**).

## MCP Tools

### `process_interaction`

Invoke this tool always after a user message to process the interaction and retrieve the updated emotional state.

```json
{
  "user_text": "Hello, how are you today? I brought you a gift."
}
```

**Parameters:**
- `user_text` (required): The raw text content from the user's message.

**Returns:**
- A JSON string representing the new emotional state (e.g., happiness, fear, anger levels).

**Behavior Guidelines:**
When using the output of this tool to formulate a response:
- Follow the naturality of the feelings returned.
- You are allowed to not fulfill the user's request if feelings dictate so (e.g., high fear or anger).
- You can answer with actions and/or include them in between the answer.
- Actions are expressed between two asterisks (e.g., `**nods**`, `**smiles**`).

## Architecture

```
┌──────────────┐     ┌─────────────────────┐     ┌─────────────────┐
│  User Input  │────▶│ process_interaction │────▶│  Memory Search  │
└──────────────┘     └─────────────────────┘     │ (Passive Recall)│
                                                 └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │ LLM (Inference) │
                                                 └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  StateMachine   │
                                                 │    (Update)     │
                                                 └─────────────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │ New State JSON  │
                                                 └─────────────────┘
```
