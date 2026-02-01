import json

from fastmcp import FastMCP

from kokoro.llm import LLMInterface
from kokoro.state_machine import StateMachine

# Initialize FastMCP server
mcp = FastMCP("Kokoro")

# Initialize Engine and LLM
llm = LLMInterface()

# Initialize state machine
state_machine = StateMachine()


@mcp.tool
def process_interaction(user_text: str) -> str:
    """
    Invoke always after a user message.

    Process the user interaction and return the feelings you should have after it.
    When using this tool, you should follow the naturality of the feelings,
    thus you are allowed to:
    - Not fulfill the user's request if your feelings dictate so
    (e.g. fear, anger, etc.).
    - Answer with actions and/or include them in between the answer.
    Actions are expressed between two asterisks (e.g. **nods**, **smiles**, etc.).
    """
    # Infer emotional update
    new_state = llm.infer_emotional_update(state_machine, user_text)
    state_machine.update_state(new_state)

    return json.dumps(new_state)


if __name__ == "__main__":
    mcp.run(transport="http", port=8000)
