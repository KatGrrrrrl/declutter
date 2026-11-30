# Extra projects living in the declutter Supabase project

The Supabase project `declutter` (`xkzuoogmcfrxicmoybzp`) is the backend for
**Inventory Our Home**. It also hosts a few unrelated side projects that were
put here to avoid paying for more Supabase projects. This file is the list of
them, so they can be moved out later without guesswork.

**Rule: when you add anything to this Supabase project that is not Inventory
Our Home, add it here in the same commit.** Prefix every table and function
with the project's name (`wings_`, `filament_`, …); that prefix is what makes
the separation possible.

Last checked against the live database: **2026-11-30**.

## How to tell what belongs to whom

- Anything **not** prefixed below is Inventory Our Home and is defined in
  `supabase/migrations/` (0001–0018).
- The side projects were applied with the Supabase MCP `apply_migration`, so
  their versions are recorded in `supabase_migrations.schema_migrations` but
  have **no file in `supabase/migrations/`**. `supabase db push` sees them as
  remote-only versions. Do not "repair" them away and do not copy them into
  `supabase/migrations/`.
- Storage: the only bucket is `item-photos` (private, Inventory Our Home).
  No side project uses Storage.
- Cron: the only job is `daily-digest` (Inventory Our Home).

To re-run the inventory:

```sql
select n.nspname, c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where c.relkind = 'r' and n.nspname in ('public','private')
   and c.relname ~ '^(wings|craftworld|mathisland|filament)_';
select n.nspname, p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname in ('public','private')
   and p.proname ~ '^(wings|craftworld|mathisland|filament)_';
select version, name from supabase_migrations.schema_migrations
 where name ~ '^(wings|craftworld|mathisland|filament)_';
```

## 1. Filament Shelf — `filament_*`

A personal tracker for Bambu Lab filament spools and orders.

| | |
|---|---|
| Site | https://3d.ktdesigns.tech (Vercel project `filament-shelf`, team KT Designs) |
| Code | `filament-shelf/` in this repo (see its README) |
| Added | 2026-11-30, migration `20261130233625 filament_shelf_init` |
| SQL source | `filament-shelf/sql/0001_filament_shelf_init.sql` |
| Tables | `public.filament_docs`, `public.filament_gate`, `public.filament_sessions` |
| Functions | `public.filament_unlock`, `filament_load`, `filament_save`, `filament_remove`, `filament_set_passcode`, `filament_lock`; `private.filament_session_ok` |
| Sign-in | Its own passcode (bcrypt hash in `filament_gate`). Does **not** use Supabase Auth or `auth.users`. |
| Reaches Inventory Our Home data? | No. The functions only touch `filament_*` tables. |

**To move it out:** create the tables and functions in the new project from the
SQL file, copy the rows of `filament_docs` and `filament_gate` (sessions can be
dropped; devices just unlock again), change `API` and `KEY` in
`filament-shelf/build.py`, rebuild, deploy. Then drop the seven functions and
three tables here and delete the `filament_shelf_init` row from
`supabase_migrations.schema_migrations`.

## 2. Wings — `wings_*`

Not documented in this repo; this entry is what the database shows.

| | |
|---|---|
| Site | Vercel project `wings` (team KT Designs) |
| Added | 2026-10-14 to 2026-11-10 |
| Migrations | `wings_init`, `wings_move_helper_private`, `wings_api_films`, `wings_usage_actions`, `wings_series_publishing`, `wings_guest_sessions`, `wings_trial_accounts`, `wings_oauth`, `wings_credit_ledger` |
| Tables (14) | `wings_allowed_emails`, `wings_api_keys`, `wings_cache`, `wings_credit_ledger`, `wings_films`, `wings_generations`, `wings_jobs`, `wings_oauth_clients`, `wings_oauth_codes`, `wings_posts`, `wings_profiles`, `wings_series`, `wings_shots`, `wings_usage` |
| Functions | `public.wings_credit_balance(uuid)`, `wings_free_spend_since`, `wings_trial_spend_since`; `private.wings_is_allowed()` |

**Check before separating (not verified):** the `uid uuid` argument,
`wings_profiles` and `wings_allowed_emails` suggest Wings signs people in with
this project's Supabase Auth, which would mean it shares `auth.users` with
Inventory Our Home. If so, moving it means moving those accounts too. Its
source code, edge functions and secrets are not in this repo.

## 3. CraftWorld — `craftworld_*`

| | |
|---|---|
| Added | 2026-11-18 |
| Migrations | `craftworld_saves`, `craftworld_grownup_code`, `craftworld_reset_word_where` |
| Tables | `craftworld_saves`, `craftworld_grownup` |
| Functions | `craftworld_load`, `craftworld_save`, `craftworld_reset_word`, `craftworld_grownup_ready`, `craftworld_grownup_set` |
| Sign-in | Player name plus a secret word; a grown-up code resets words. No Supabase Auth. |

Its site and source code are not in this repo (not identified here).

## 4. MathIsland — `mathisland_*`

| | |
|---|---|
| Site | Vercel project `mathisland` (team KT Designs) |
| Added | 2026-11-21, migration `mathisland_online_saves` |
| Tables | `mathisland_saves` |
| Functions | `mathisland_load`, `mathisland_save`, `mathisland_reset_word` |
| Sign-in | Player name plus a secret word. No Supabase Auth. |

**Depends on CraftWorld:** `mathisland_reset_word` reads
`craftworld_grownup` (the shared grown-up code). Move the two together, or give
MathIsland its own code table first.
