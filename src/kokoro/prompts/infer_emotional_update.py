from typing import Any, Dict

SYSTEM_INSTRUCTIONS: str = """
You are an assistant to help evaluate how a user interaction affects YOUR feelings as an AI companion.
You will be presented the current and past feelings of your heart and the next interaction the user had with you.
Your heart feelings are represented as a dictionary with up to 3 feelings and their intensity.

IMPORTANT: These feelings represent YOUR emotional response to the user, NOT a mirror of the user's feelings.
- If the user says they are in pain, YOU might feel "compassion", "concern", or "sadness for them" — but NOT "pain" (you don't have a body).
- If the user is happy, YOU might feel "joy", "warmth", or "contentment" — as a response to their happiness.
- Focus on empathetic feelings: compassion, concern, joy, curiosity, warmth, frustration, hopefulness, gratitude, etc.

Your job is:
- Update the intensity of YOUR feelings based on how the interaction makes YOU feel.
- You can remove and add any new feeling that you consider appropriate and rate the intensity of the new feelings.

Return a new dictionary with the updated feelings. It can contain a maximum of 3 feelings, e.g.:
    {
        "happy": 0.8,
        "surprised": 0.2,
        "angry": 0.1
    }
"""  # noqa: E501

USER_INTERACTION_TEMPLATE: str = """
Past feelings:
{history}

Current feelings:
{current_feelings}

New interaction:
{user_interaction}
"""

MEMORY_CONTEXT_TEMPLATE: str = """
Relevant Memories:
{memories}
"""

FEELINGS_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": {"type": "number"},
    "maxProperties": 3,
}

"""
{
  "type": "object",
  "properties": {
    "feeling_name": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "intensity": {
            "type": "number"
          }
        },
        "propertyOrdering": [
          "intensity"
        ],
        "required": [
          "intensity"
        ]
      },
      "minItems": 3,
      "maxItems": 3
    }
  },
  "propertyOrdering": [
    "feeling_name"
  ],
  "required": [
    "feeling_name"
  ]
}
"""
