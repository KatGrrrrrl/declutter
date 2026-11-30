-- Filament Shelf (3d.ktdesigns.tech): a personal filament and order tracker.
--
-- NOT part of Inventory Our Home. It lives in the declutter Supabase project
-- "for now" and is listed in docs/EXTRA-PROJECTS.md so it can be moved out.
-- Applied with the Supabase MCP as migration "filament_shelf_init"; it is kept
-- here, outside supabase/migrations/, so `supabase db push` for declutter never
-- tries to own it.
--
-- Shape: three tables that nobody can reach directly (RLS on, no policies, no
-- grants) and six SECURITY DEFINER functions that are the only way in. The site
-- sends one passcode to filament_unlock and gets a session token back; every
-- other call needs that token. Functions answer with {"status": ...} instead of
-- raising, so a wrong passcode can still record the failed try.

create table public.filament_docs (
  coll       text        not null check (coll in ('spools', 'orders')),
  id         text        not null check (id ~ '^[A-Za-z0-9_.:@+~-]{1,200}$'),
  data       jsonb       not null check (jsonb_typeof(data) = 'object'),
  updated_at timestamptz not null default now(),
  primary key (coll, id)
);

create table public.filament_gate (
  id            boolean     primary key default true check (id),
  passcode_hash text        not null,
  failed_count  integer     not null default 0,
  locked_until  timestamptz,
  updated_at    timestamptz not null default now()
);

create table public.filament_sessions (
  token_hash text        primary key,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null
);

alter table public.filament_docs     enable row level security;
alter table public.filament_gate     enable row level security;
alter table public.filament_sessions enable row level security;
revoke all on public.filament_docs, public.filament_gate, public.filament_sessions from anon, authenticated;

-- Is this token a live session? Internal helper, never exposed through the API.
create function private.filament_session_ok(p_token text)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select p_token is not null
     and char_length(p_token) between 32 and 128
     and exists (
       select 1 from public.filament_sessions s
        where s.token_hash = encode(extensions.digest(p_token, 'sha256'), 'hex')
          and s.expires_at > now()
     );
$$;
revoke all on function private.filament_session_ok(text) from public, anon, authenticated;

-- Passcode in, session token out. Five wrong tries in a row lock the gate for
-- 15 minutes; devices that are already unlocked keep working during a lock.
create function public.filament_unlock(p_passcode text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_pass  text := btrim(coalesce(p_passcode, ''));
  v_gate  public.filament_gate%rowtype;
  v_token text;
begin
  if char_length(v_pass) not between 1 and 100 then
    return jsonb_build_object('status', 'bad');
  end if;
  select * into v_gate from public.filament_gate where id for update;
  if not found then
    return jsonb_build_object('status', 'unset');
  end if;
  if v_gate.locked_until is not null and v_gate.locked_until > now() then
    return jsonb_build_object('status', 'wait');
  end if;
  if v_gate.passcode_hash <> extensions.crypt(v_pass, v_gate.passcode_hash) then
    if v_gate.failed_count + 1 >= 5 then
      update public.filament_gate set failed_count = 0, locked_until = now() + interval '15 minutes' where id;
    else
      update public.filament_gate set failed_count = failed_count + 1, locked_until = null where id;
    end if;
    return jsonb_build_object('status', 'wrong');
  end if;
  update public.filament_gate set failed_count = 0, locked_until = null where id;
  delete from public.filament_sessions where expires_at < now();
  v_token := encode(extensions.gen_random_bytes(32), 'hex');
  insert into public.filament_sessions (token_hash, expires_at)
  values (encode(extensions.digest(v_token, 'sha256'), 'hex'), now() + interval '180 days');
  return jsonb_build_object('status', 'ok', 'token', v_token);
end;
$$;

-- Everything, keyed by id: {"status":"ok","spools":{id:doc},"orders":{id:doc}}.
create function public.filament_load(p_token text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if not private.filament_session_ok(p_token) then
    return jsonb_build_object('status', 'expired');
  end if;
  return jsonb_build_object(
    'status', 'ok',
    'spools', coalesce((select jsonb_object_agg(d.id, d.data) from public.filament_docs d where d.coll = 'spools'), '{}'::jsonb),
    'orders', coalesce((select jsonb_object_agg(d.id, d.data) from public.filament_docs d where d.coll = 'orders'), '{}'::jsonb)
  );
end;
$$;

-- Write one document. p_merge = true merges top-level fields into an existing
-- document (and answers "missing" if there is none); false replaces or creates.
create function public.filament_save(p_token text, p_coll text, p_id text, p_data jsonb, p_merge boolean default false)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_data jsonb;
begin
  if not private.filament_session_ok(p_token) then
    return jsonb_build_object('status', 'expired');
  end if;
  if p_coll is null or p_coll not in ('spools', 'orders')
     or p_id is null or p_id !~ '^[A-Za-z0-9_.:@+~-]{1,200}$'
     or p_data is null or jsonb_typeof(p_data) <> 'object' then
    return jsonb_build_object('status', 'bad');
  end if;
  if octet_length(p_data::text) > 200000 then
    return jsonb_build_object('status', 'big');
  end if;
  if coalesce(p_merge, false) then
    update public.filament_docs
       set data = data || p_data, updated_at = now()
     where coll = p_coll and id = p_id
    returning data into v_data;
    if not found then
      return jsonb_build_object('status', 'missing');
    end if;
  else
    if not exists (select 1 from public.filament_docs where coll = p_coll and id = p_id)
       and (select count(*) from public.filament_docs) >= 5000 then
      return jsonb_build_object('status', 'full');
    end if;
    insert into public.filament_docs (coll, id, data)
    values (p_coll, p_id, p_data)
    on conflict (coll, id) do update set data = excluded.data, updated_at = now()
    returning data into v_data;
  end if;
  return jsonb_build_object('status', 'ok', 'data', v_data);
end;
$$;

create function public.filament_remove(p_token text, p_coll text, p_id text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not private.filament_session_ok(p_token) then
    return jsonb_build_object('status', 'expired');
  end if;
  delete from public.filament_docs where coll = p_coll and id = p_id;
  return jsonb_build_object('status', 'ok');
end;
$$;

-- Change the passcode from an unlocked device. Every other device is signed out.
create function public.filament_set_passcode(p_token text, p_new text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_new text := btrim(coalesce(p_new, ''));
begin
  if not private.filament_session_ok(p_token) then
    return jsonb_build_object('status', 'expired');
  end if;
  if char_length(v_new) not between 8 and 100 then
    return jsonb_build_object('status', 'bad');
  end if;
  update public.filament_gate
     set passcode_hash = extensions.crypt(v_new, extensions.gen_salt('bf', 10)),
         failed_count = 0, locked_until = null, updated_at = now()
   where id;
  delete from public.filament_sessions
   where token_hash <> encode(extensions.digest(p_token, 'sha256'), 'hex');
  return jsonb_build_object('status', 'ok');
end;
$$;

-- Sign this device out.
create function public.filament_lock(p_token text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_token is not null then
    delete from public.filament_sessions
     where token_hash = encode(extensions.digest(p_token, 'sha256'), 'hex');
  end if;
  return jsonb_build_object('status', 'ok');
end;
$$;

revoke all on function
  public.filament_unlock(text),
  public.filament_load(text),
  public.filament_save(text, text, text, jsonb, boolean),
  public.filament_remove(text, text, text),
  public.filament_set_passcode(text, text),
  public.filament_lock(text)
from public;
grant execute on function
  public.filament_unlock(text),
  public.filament_load(text),
  public.filament_save(text, text, text, jsonb, boolean),
  public.filament_remove(text, text, text),
  public.filament_set_passcode(text, text),
  public.filament_lock(text)
to anon, authenticated;

comment on table public.filament_docs is 'Filament Shelf (3d.ktdesigns.tech). Not Inventory Our Home; see docs/EXTRA-PROJECTS.md.';
comment on table public.filament_gate is 'Filament Shelf (3d.ktdesigns.tech). Not Inventory Our Home; see docs/EXTRA-PROJECTS.md.';
comment on table public.filament_sessions is 'Filament Shelf (3d.ktdesigns.tech). Not Inventory Our Home; see docs/EXTRA-PROJECTS.md.';
