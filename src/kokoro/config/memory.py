"""
Configuration for the memory system.
"""
import os

# Database connection settings
DATABASE_HOST = os.getenv("KOKORO_DB_HOST", "localhost")
DATABASE_PORT = int(os.getenv("KOKORO_DB_PORT", "5432"))
DATABASE_NAME = os.getenv("KOKORO_DB_NAME", "kokoro_memory")
DATABASE_USER = os.getenv("KOKORO_DB_USER", "kokoro")
DATABASE_PASSWORD = os.getenv("KOKORO_DB_PASSWORD", "kokoro_secret")

# Connection string
DATABASE_URL = f"postgresql://{DATABASE_USER}:{DATABASE_PASSWORD}@{DATABASE_HOST}:{DATABASE_PORT}/{DATABASE_NAME}"

# Embedding configuration
EMBEDDING_MODEL = os.getenv("KOKORO_EMBEDDING_MODEL", "gemini/text-embedding-001")
EMBEDDING_DIMENSION = 768

# Short-term memory TTL in hours (default: 24 hours)
SHORT_TERM_MEMORY_TTL_HOURS = int(os.getenv("KOKORO_SHORT_TERM_TTL", "24"))

# Minimum similarity score for search results (0.0 to 1.0)
SIMILARITY_THRESHOLD = float(os.getenv("KOKORO_SIMILARITY_THRESHOLD", "0.3"))

# Similarity threshold for deduplication (memories above this are considered duplicates)
DEDUP_SIMILARITY_THRESHOLD = float(
    os.getenv("KOKORO_DEDUP_SIMILARITY_THRESHOLD", "0.85")
)
