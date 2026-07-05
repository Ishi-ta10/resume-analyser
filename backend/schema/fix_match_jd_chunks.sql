-- ===========================================================================
-- Fix for the match_jd_chunks RPC
-- ---------------------------------------------------------------------------
-- Symptom: the existing function returns 0-1 rows even though jd_chunks has
-- valid embeddings (an internal similarity threshold / filter is excluding
-- almost everything). This replaces it with a clean top-k cosine search:
-- no threshold, ordered by cosine distance, joined to jd_corpus for metadata.
--
-- Run this whole script in the Supabase SQL editor.
-- ===========================================================================

-- 1) Drop any existing overload of match_jd_chunks, whatever its signature.
do $$
declare
    r record;
begin
    for r in
        select oid::regprocedure as sig
        from pg_proc
        where proname = 'match_jd_chunks'
    loop
        execute 'drop function ' || r.sig::text;
    end loop;
end $$;

-- 2) Recreate it as a straightforward top-k cosine search.
--    `<=>` is pgvector's cosine-distance operator; similarity = 1 - distance.
create function public.match_jd_chunks(
    query_embedding extensions.vector(384),
    match_count int default 8
)
returns table (
    chunk_text text,
    section_label text,
    role_title text,
    seniority text,
    similarity float
)
language sql
stable
set search_path = public, extensions
as $$
    select
        jc.chunk_text,
        jc.section_label,
        jd.role_title,
        jd.seniority,
        1 - (jc.embedding <=> query_embedding) as similarity
    from public.jd_chunks jc
    join public.jd_corpus jd on jd.id = jc.jd_id
    order by jc.embedding <=> query_embedding
    limit match_count;
$$;

-- 3) Let the API roles call it.
grant execute on function public.match_jd_chunks(extensions.vector, int)
    to anon, authenticated, service_role;
