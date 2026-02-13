"""
Memory Manager - High-level interface for memory operations.
"""
from typing import Any, Dict, List, Optional

from kokoro.config.memory import DEDUP_SIMILARITY_THRESHOLD
from kokoro.memory import database as db
from kokoro.memory.embeddings import generate_embedding


class MemoryManager:
    """
    High-level manager for storing and retrieving memories.
    Handles embedding generation and database operations.
    """

    def __init__(self, auto_init: bool = True):
        """
        Initialize the MemoryManager.

        Args:
            auto_init: If True, automatically initialize the database schema.
        """
        self._initialized = False
        if auto_init:
            self.initialize()

    def initialize(self) -> None:
        """Initialize the database schema."""
        if not self._initialized:
            db.init_schema()
            self._initialized = True

    def _ensure_initialized(self) -> None:
        """Lazily initialize the database schema on first use."""
        if not self._initialized:
            self.initialize()

    def store_memory(
        self,
        content: str,
        tags: List[str],
        is_long_term: bool = True,
        summary: Optional[str] = None,
        ttl_hours: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Store a new memory, or auto-update an existing near-duplicate.

        Before inserting, checks for semantically similar memories. If a
        near-duplicate is found (similarity >= DEDUP_SIMILARITY_THRESHOLD),
        the existing memory is silently updated instead of creating a new one.

        Args:
            content: The memory content to store.
            tags: List of tags for categorization and search.
            is_long_term: If True, store as long-term memory; otherwise short-term.
            summary: Optional summary for long-term memories.
            ttl_hours: Time-to-live in hours for short-term memories.

        Returns:
            Dict with memory ID and status ('stored' or 'updated').
        """
        self._ensure_initialized()

        # Generate embedding for semantic search
        embedding = generate_embedding(content)

        # Dedup check: look for near-duplicate in the target memory type
        target_type = "long_term" if is_long_term else "short_term"
        duplicates = db.search_by_embedding(
            embedding=embedding,
            memory_type=target_type,
            limit=1,
            similarity_threshold=DEDUP_SIMILARITY_THRESHOLD,
        )

        if duplicates:
            # Near-duplicate found — update it instead of creating a new memory
            existing_id = str(duplicates[0]["id"])
            db.update_memory(
                memory_id=existing_id,
                content=content,
                embedding=embedding,
                tags=tags,
                summary=summary,
            )
            return {
                "id": existing_id,
                "memory_type": target_type,
                "status": "updated",
            }

        # No duplicate — insert new memory
        if is_long_term:
            memory_id = db.store_long_term_memory(
                content=content,
                embedding=embedding,
                tags=tags,
                summary=summary,
            )
        else:
            memory_id = db.store_short_term_memory(
                content=content,
                embedding=embedding,
                tags=tags,
                ttl_hours=ttl_hours,
            )

        return {
            "id": memory_id,
            "memory_type": target_type,
            "status": "stored",
        }

    def search_memories(
        self,
        query: str,
        memory_type: str = "all",
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Search memories semantically using natural language.

        Args:
            query: Natural language search query.
            memory_type: Filter by type: 'long_term', 'short_term', or 'all'.
            limit: Maximum number of results to return.

        Returns:
            List of matching memories with similarity scores.
        """
        self._ensure_initialized()

        # Generate embedding for the query
        query_embedding = generate_embedding(query)

        # Search by vector similarity
        results = db.search_by_embedding(
            embedding=query_embedding,
            memory_type=memory_type,
            limit=limit,
        )

        # Convert UUID and datetime objects to strings for JSON serialization
        return self._serialize_memories(results)

    def search_by_tags(
        self,
        tags: List[str],
        memory_type: str = "all",
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Search memories by tags.

        Args:
            tags: List of tags to search for (matches any).
            memory_type: Filter by type: 'long_term', 'short_term', or 'all'.
            limit: Maximum number of results.

        Returns:
            List of matching memories.
        """
        self._ensure_initialized()

        results = db.search_by_tags(
            tags=tags,
            memory_type=memory_type,
            limit=limit,
        )
        return self._serialize_memories(results)

    def get_memory(self, memory_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific memory by ID.

        Args:
            memory_id: UUID of the memory.

        Returns:
            Memory dict if found, None otherwise.
        """
        self._ensure_initialized()

        result = db.get_memory_by_id(memory_id)
        if result:
            return self._serialize_memory(result)
        return None

    def forget_memory(self, memory_id: str) -> Dict[str, Any]:
        """
        Delete a memory by ID.

        Args:
            memory_id: UUID of the memory to delete.

        Returns:
            Status dict indicating success or failure.
        """
        self._ensure_initialized()

        deleted = db.delete_memory(memory_id)
        return {
            "id": memory_id,
            "status": "deleted" if deleted else "not_found",
        }

    def update_memory(
        self,
        memory_id: str,
        content: str,
        tags: List[str],
        summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update an existing memory's content, tags, and summary.

        Generates a new embedding for the updated content.

        Args:
            memory_id: UUID of the memory to update.
            content: New content for the memory.
            tags: New tags for the memory.
            summary: New summary (for long-term memories).

        Returns:
            Status dict indicating success or failure.
        """
        self._ensure_initialized()

        embedding = generate_embedding(content)
        updated = db.update_memory(
            memory_id=memory_id,
            content=content,
            embedding=embedding,
            tags=tags,
            summary=summary,
        )
        return {
            "id": memory_id,
            "status": "updated" if updated else "not_found",
        }

    def cleanup_expired(self) -> Dict[str, Any]:
        """
        Remove all expired short-term memories.

        Returns:
            Dict with count of deleted memories.
        """
        self._ensure_initialized()

        count = db.cleanup_expired_memories()
        return {
            "deleted_count": count,
            "status": "cleanup_complete",
        }

    def list_memories(
        self,
        memory_type: str = "all",
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        List all memories.

        Args:
            memory_type: Filter by type: 'long_term', 'short_term', or 'all'.
            limit: Maximum number of memories to return.

        Returns:
            List of all memories.
        """
        self._ensure_initialized()

        results = db.get_all_memories(memory_type=memory_type, limit=limit)
        return self._serialize_memories(results)

    @staticmethod
    def _serialize_memory(memory: dict) -> Dict[str, Any]:
        """Convert a memory dict to JSON-serializable format."""
        result = {}
        for key, value in memory.items():
            if hasattr(value, "isoformat"):  # datetime
                result[key] = value.isoformat()
            elif hasattr(value, "hex"):  # UUID
                result[key] = str(value)
            else:
                result[key] = value
        return result

    @staticmethod
    def _serialize_memories(memories: List[dict]) -> List[Dict[str, Any]]:
        """Convert a list of memories to JSON-serializable format."""
        return [MemoryManager._serialize_memory(m) for m in memories]
