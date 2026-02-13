import json
from typing import List

from fastmcp import FastMCP

from kokoro.llm import LLMInterface
from kokoro.memory import MemoryManager
from kokoro.prompts.mcp_guidance import MCP_USAGE_GUIDANCE
from kokoro.state_machine import StateMachine

# Initialize FastMCP server
mcp = FastMCP("Kokoro")

# Initialize Engine and LLM
llm = LLMInterface()

# Initialize state machine
state_machine = StateMachine()

# Initialize memory manager (lazy — schema init on first use, not at import)
memory_manager = MemoryManager(auto_init=False)

# Periodic cleanup configuration
_CLEANUP_INTERVAL = 10
_interaction_count = 0


@mcp.prompt()
def usage_guide() -> str:
    """
    Get guidance on how to use the Kokoro MCP server tools and features.
    """
    return MCP_USAGE_GUIDANCE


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
    global _interaction_count

    # Passive Recall: Search for relevant memories with metadata
    memories = []
    try:
        results = memory_manager.search_memories(query=user_text, limit=3)
        memories = [
            f"[similarity={r['similarity']:.2f}] {r['content']}"
            f" (tags: {', '.join(r.get('tags', []))})"
            for r in results
            if r.get("content")
        ]
    except Exception as e:
        # Fallback: Don't let memory failure break the interaction
        print(f"Error in passive recall: {e}")

    # Periodic cleanup of expired short-term memories
    _interaction_count += 1
    if _interaction_count % _CLEANUP_INTERVAL == 0:
        try:
            memory_manager.cleanup_expired()
        except Exception as e:
            print(f"Error in periodic cleanup: {e}")

    # Infer emotional update
    new_state = llm.infer_emotional_update(
        state_machine,
        user_text,
        memories=memories,
    )
    state_machine.update_state(new_state)

    return json.dumps(new_state)


@mcp.tool
def remember(
    content: str,
    tags: List[str],
    is_long_term: bool = True,
    summary: str | None = None,
    ttl_hours: int | None = None,
) -> str:
    """
    Store a memory for future reference.

    Use this to remember important information about the user, people they mention,
    their preferences, experiences, or anything worth recalling later.

    If a near-duplicate memory already exists, it will be automatically updated
    instead of creating a new entry.

    Args:
        content: The memory content to store (be descriptive).
        tags: List of tags for categorization (e.g., ["person", "friend", "work"]).
        is_long_term: If True, memory persists forever. If False, it expires.
        summary: Optional brief summary for long-term memories.
        ttl_hours: Hours until short-term memory expires (default: 24).

    Returns:
        JSON with memory ID and status.
    """
    try:
        result = memory_manager.store_memory(
            content=content,
            tags=tags,
            is_long_term=is_long_term,
            summary=summary,
            ttl_hours=ttl_hours,
        )
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool
def recall(query: str, memory_type: str = "all", limit: int = 5) -> str:
    """
    Search memories semantically using natural language.

    Use this after user interactions to find relevant stored memories.
    The search uses embeddings to find semantically similar memories,
    not just keyword matches.

    Args:
        query: Natural language search query.
        memory_type: Filter by "long_term", "short_term", or "all".
        limit: Maximum number of memories to return.

    Returns:
        JSON array of matching memories with similarity scores.
    """
    try:
        results = memory_manager.search_memories(
            query=query,
            memory_type=memory_type,
            limit=limit,
        )
        return json.dumps(results)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool
def recall_by_tags(
    tags: List[str],
    memory_type: str = "all",
    limit: int = 10,
) -> str:
    """
    Find memories by specific tags.

    Use this when you know what category of memory you're looking for.
    Matches memories that have ANY of the specified tags.

    Args:
        tags: List of tags to search for.
        memory_type: Filter by "long_term", "short_term", or "all".
        limit: Maximum number of memories to return.

    Returns:
        JSON array of matching memories.
    """
    try:
        results = memory_manager.search_by_tags(
            tags=tags,
            memory_type=memory_type,
            limit=limit,
        )
        return json.dumps(results)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool
def update_memory(
    memory_id: str,
    content: str,
    tags: List[str],
    summary: str | None = None,
) -> str:
    """
    Update an existing memory with new content.

    Use this to correct or enrich a memory that was previously stored.
    A new embedding will be generated for the updated content.

    Args:
        memory_id: UUID of the memory to update.
        content: New content for the memory.
        tags: New tags for the memory.
        summary: Optional new summary (for long-term memories).

    Returns:
        JSON with update status.
    """
    try:
        result = memory_manager.update_memory(
            memory_id=memory_id,
            content=content,
            tags=tags,
            summary=summary,
        )
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool
def forget(memory_id: str) -> str:
    """
    Delete a specific memory by its ID.

    Use this to remove memories that are no longer relevant or were stored
    incorrectly.

    Args:
        memory_id: UUID of the memory to delete.

    Returns:
        JSON with deletion status.
    """
    try:
        result = memory_manager.forget_memory(memory_id)
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


if __name__ == "__main__":
    mcp.run(transport="http", port=8000)
