import collections
import json
from typing import Any, Dict

from litellm import completion

from kokoro.config.llm import MODEL
from kokoro.prompts.infer_emotional_update import (
    SYSTEM_INSTRUCTIONS,
)
from kokoro.state_machine import StateMachine


class LLMInterface:
    def __init__(self):
        self.model = MODEL
        self.user_history = collections.deque(maxlen=5)
        self.assistant_history = collections.deque(maxlen=5)

    def infer_emotional_update(
        self,
        state_machine: StateMachine,
        user_interaction: str,
        memories: list[str] = None,
    ) -> Dict[str, Any]:
        """
        Infers the emotional update based on the user interaction and current state.

        Args:
            state_machine: The state machine instance.
            user_interaction: The user's input text.
            memories: Optional list of relevant memory strings to inject.
        """
        # Prepare messages
        messages = []
        messages.append({"role": "system", "content": SYSTEM_INSTRUCTIONS})

        # Inject memories if present
        if memories:
            from kokoro.prompts.infer_emotional_update import MEMORY_CONTEXT_TEMPLATE

            memory_text = "\n".join([f"- {m}" for m in memories])
            memory_context = MEMORY_CONTEXT_TEMPLATE.format(memories=memory_text)
            messages.append({"role": "system", "content": memory_context})

        # Build history with tool call format
        history_list = self._build_tool_call_history()

        messages.extend(history_list)
        messages.append({"role": "user", "content": user_interaction})

        # Send messages to LLM
        response = completion(
            model=MODEL,
            messages=messages,
            seed=42,
            response_format={"type": "json_object"},
            drop_params=True,
        )

        new_feelings = response["choices"][0]["message"]["content"]
        new_feelings = json.loads(new_feelings)

        # Update history
        self.user_history.appendleft(user_interaction)
        self.assistant_history.appendleft(new_feelings)

        return new_feelings

    def _build_tool_call_history(self) -> list:
        """Build history messages in tool call format (user → tool_call → result)."""
        messages = []

        # Iterate from oldest to newest for chronological order
        pairs = zip(reversed(self.user_history), reversed(self.assistant_history))

        for idx, (user_text, feelings) in enumerate(pairs):
            messages.extend(self._create_tool_turn(idx, user_text, feelings))

        return messages

    def _create_tool_turn(self, idx: int, user_text: str, feelings: dict) -> list:
        """Create a single tool call turn: user message, tool call, tool result."""
        tool_call_id = f"call_{idx}"

        return [
            {"role": "user", "content": user_text},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": tool_call_id,
                        "type": "function",
                        "function": {
                            "name": "process_interaction",
                            "arguments": json.dumps({"user_text": user_text}),
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": json.dumps(feelings),
            },
        ]
