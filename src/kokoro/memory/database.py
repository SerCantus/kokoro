"""
Database connection and schema management for the memory system.
"""
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Generator, List, Optional

from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from kokoro.config.memory import (
    DATABASE_URL,
    EMBEDDING_DIMENSION,
    SHORT_TERM_MEMORY_TTL_HOURS,
    SIMILARITY_THRESHOLD,
)

# Lazy-initialized connection pool
_pool: ConnectionPool | None = None


def _get_pool() -> ConnectionPool:
    """Get or create the lazy-initialized connection pool."""
    global _pool
    if _pool is None:
        _pool = ConnectionPool(DATABASE_URL, min_size=2, max_size=10, open=True)
    return _pool


@contextmanager
def get_db(with_vector: bool = True) -> Generator:
    """Context manager for pooled database connections."""
    with _get_pool().connection() as conn:
        conn.row_factory = dict_row
        if with_vector:
            register_vector(conn)
        yield conn


def init_schema() -> None:
    """Initialize the database schema with pgvector extension and tables."""
    with get_db(with_vector=False) as conn:
        with conn.cursor() as cur:
            # Enable pgvector extension
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")

            # Create long-term memories table
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS long_term_memories (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    content TEXT NOT NULL,
                    summary TEXT,
                    tags TEXT[] DEFAULT ARRAY[]::TEXT[],
                    embedding VECTOR({EMBEDDING_DIMENSION}),
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """
            )

            # Create short-term memories table
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS short_term_memories (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    content TEXT NOT NULL,
                    tags TEXT[] DEFAULT ARRAY[]::TEXT[],
                    embedding VECTOR({EMBEDDING_DIMENSION}),
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    expires_at TIMESTAMPTZ NOT NULL
                )
            """
            )

            # Create HNSW indexes for vector similarity search
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_long_term_embedding_hnsw
                ON long_term_memories USING hnsw (embedding vector_cosine_ops)
                WITH (m = 16, ef_construction = 64)
            """
            )

            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_short_term_embedding_hnsw
                ON short_term_memories USING hnsw (embedding vector_cosine_ops)
                WITH (m = 16, ef_construction = 64)
            """
            )

            # Create indexes for tag-based search
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_long_term_tags 
                ON long_term_memories USING GIN (tags)
            """
            )

            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_short_term_tags 
                ON short_term_memories USING GIN (tags)
            """
            )


def store_long_term_memory(
    content: str,
    embedding: List[float],
    tags: List[str],
    summary: Optional[str] = None,
) -> str:
    """Store a long-term memory and return its ID."""
    memory_id = uuid.uuid4()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO long_term_memories (id, content, summary, tags, embedding)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (memory_id, content, summary, tags, embedding),
            )
    return str(memory_id)


def store_short_term_memory(
    content: str,
    embedding: List[float],
    tags: List[str],
    ttl_hours: Optional[int] = None,
) -> str:
    """Store a short-term memory with expiration and return its ID."""
    memory_id = uuid.uuid4()
    ttl = ttl_hours or SHORT_TERM_MEMORY_TTL_HOURS
    expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO short_term_memories (id, content, tags, embedding, expires_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (memory_id, content, tags, embedding, expires_at),
            )
    return str(memory_id)


def search_by_embedding(
    embedding: List[float],
    memory_type: str = "all",
    limit: int = 5,
    similarity_threshold: float | None = SIMILARITY_THRESHOLD,
) -> List[dict]:
    """Search memories by vector similarity.

    Args:
        embedding: Query embedding vector.
        memory_type: Filter by 'long_term', 'short_term', or 'all'.
        limit: Maximum number of results.
        similarity_threshold: Minimum similarity score. Defaults to config value.
    """
    results = []

    with get_db() as conn:
        with conn.cursor() as cur:
            if memory_type in ("all", "long_term"):
                cur.execute(
                    """
                    SELECT id, content, summary, tags, created_at,
                           1 - (embedding <=> %s::vector) as similarity
                    FROM long_term_memories
                    WHERE 1 - (embedding <=> %s::vector) >= %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (embedding, embedding, similarity_threshold, embedding, limit),
                )
                for row in cur.fetchall():
                    row["memory_type"] = "long_term"
                    results.append(row)

            if memory_type in ("all", "short_term"):
                cur.execute(
                    """
                    SELECT id, content, tags, created_at, expires_at,
                           1 - (embedding <=> %s::vector) as similarity
                    FROM short_term_memories
                    WHERE expires_at > NOW()
                      AND 1 - (embedding <=> %s::vector) >= %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (embedding, embedding, similarity_threshold, embedding, limit),
                )
                for row in cur.fetchall():
                    row["memory_type"] = "short_term"
                    results.append(row)

    # Sort combined results by similarity
    results.sort(key=lambda x: x.get("similarity", 0), reverse=True)
    return results[:limit]


def search_by_tags(
    tags: List[str],
    memory_type: str = "all",
    limit: int = 10,
) -> List[dict]:
    """Search memories by tags (matches any tag)."""
    results = []

    with get_db() as conn:
        with conn.cursor() as cur:
            if memory_type in ("all", "long_term"):
                cur.execute(
                    """
                    SELECT id, content, summary, tags, created_at
                    FROM long_term_memories
                    WHERE tags && %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (tags, limit),
                )
                for row in cur.fetchall():
                    row["memory_type"] = "long_term"
                    results.append(row)

            if memory_type in ("all", "short_term"):
                cur.execute(
                    """
                    SELECT id, content, tags, created_at, expires_at
                    FROM short_term_memories
                    WHERE tags && %s AND expires_at > NOW()
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (tags, limit),
                )
                for row in cur.fetchall():
                    row["memory_type"] = "short_term"
                    results.append(row)

    return results[:limit]


def get_memory_by_id(memory_id: str) -> Optional[dict]:
    """Get a specific memory by ID."""
    uid = uuid.UUID(memory_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            # Try long-term first
            cur.execute(
                """
                SELECT id, content, summary, tags, created_at, updated_at
                FROM long_term_memories WHERE id = %s
                """,
                (uid,),
            )
            row = cur.fetchone()
            if row:
                row["memory_type"] = "long_term"
                return row

            # Try short-term
            cur.execute(
                """
                SELECT id, content, tags, created_at, expires_at
                FROM short_term_memories WHERE id = %s AND expires_at > NOW()
                """,
                (uid,),
            )
            row = cur.fetchone()
            if row:
                row["memory_type"] = "short_term"
                return row

    return None


def delete_memory(memory_id: str) -> bool:
    """Delete a memory by ID. Returns True if deleted."""
    uid = uuid.UUID(memory_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            # Try long-term first
            cur.execute(
                "DELETE FROM long_term_memories WHERE id = %s RETURNING id",
                (uid,),
            )
            if cur.fetchone():
                return True

            # Try short-term
            cur.execute(
                "DELETE FROM short_term_memories WHERE id = %s RETURNING id",
                (uid,),
            )
            if cur.fetchone():
                return True

    return False


def update_memory(
    memory_id: str,
    content: str,
    embedding: List[float],
    tags: List[str],
    summary: Optional[str] = None,
) -> bool:
    """Update a memory's content, embedding, tags, and summary. Returns True if updated."""
    uid = uuid.UUID(memory_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            # Try long-term first
            cur.execute(
                """
                UPDATE long_term_memories
                SET content = %s, embedding = %s, tags = %s,
                    summary = %s, updated_at = NOW()
                WHERE id = %s
                RETURNING id
                """,
                (content, embedding, tags, summary, uid),
            )
            if cur.fetchone():
                return True

            # Try short-term
            cur.execute(
                """
                UPDATE short_term_memories
                SET content = %s, embedding = %s, tags = %s
                WHERE id = %s
                RETURNING id
                """,
                (content, embedding, tags, uid),
            )
            if cur.fetchone():
                return True

    return False


def cleanup_expired_memories() -> int:
    """Remove expired short-term memories. Returns count deleted."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM short_term_memories 
                WHERE expires_at <= NOW()
                RETURNING id
                """
            )
            return cur.rowcount


def get_all_memories(memory_type: str = "all", limit: int = 50) -> List[dict]:
    """Get all memories, optionally filtered by type."""
    results = []

    with get_db() as conn:
        with conn.cursor() as cur:
            if memory_type in ("all", "long_term"):
                cur.execute(
                    """
                    SELECT id, content, summary, tags, created_at
                    FROM long_term_memories
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                for row in cur.fetchall():
                    row["memory_type"] = "long_term"
                    results.append(row)

            if memory_type in ("all", "short_term"):
                cur.execute(
                    """
                    SELECT id, content, tags, created_at, expires_at
                    FROM short_term_memories
                    WHERE expires_at > NOW()
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                for row in cur.fetchall():
                    row["memory_type"] = "short_term"
                    results.append(row)

    return results
