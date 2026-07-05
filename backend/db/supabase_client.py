"""Supabase client factory.

Provides a single, lazily-created and cached Supabase client used across the
backend for both table access and the pgvector `match_jd_chunks` RPC call.
"""

from __future__ import annotations

from functools import lru_cache

from supabase import Client, create_client

from config import get_settings


@lru_cache
def get_supabase() -> Client:
    """Return a cached Supabase client.

    Raises:
        RuntimeError: if the Supabase credentials are missing so the failure
            is obvious at startup instead of surfacing as a cryptic error deep
            inside a request handler.
    """
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_KEY must be set. Copy backend/.env.example "
            "to backend/.env and fill in your Supabase project credentials."
        )
    return create_client(settings.supabase_url, settings.supabase_key)
