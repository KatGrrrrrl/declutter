# Filament Shelf

A personal tracker for Bambu Lab filament spools and orders, live at
**https://3d.ktdesigns.tech**. It is **not part of Inventory Our Home**; it sits
in this repo and in the declutter Supabase project for now. See
`docs/EXTRA-PROJECTS.md` for how to separate it.

## Files

- `app.html` — the tracker page. The same file is published as a Claude
  artifact; inside Claude it stores data through `window.claude.use("db")`.
- `build.py` — wraps `app.html` for the open web: adds the passcode screen and
  an adapter that provides the same `window.claude.use("db")` on top of the
  `filament_*` database functions. Writes `site/index.html`.
- `site/` — what Vercel serves (root directory `filament-shelf/site`, no build
  step). `site/index.html` is generated; edit `app.html` or `build.py` and run
  `python3 filament-shelf/build.py`.
- `site/photos/` — product photos, named by Bambu Lab color code. The page maps
  "material|color name" to a photo in the `PHOTOS` table in `app.html`.
- `sql/` — the database objects, as applied to the declutter Supabase project.

## How access works

One passcode opens the shelf. `filament_unlock` checks it and returns a session
token that the browser keeps for 180 days; every other call needs the token.
Five wrong passcodes in a row lock new sign-ins for 15 minutes. The tables have
row-level security on and no policies, so the functions are the only way in.
The Supabase URL and publishable key in the page are public by design.

To reset a forgotten passcode, run this in the Supabase SQL editor:

```sql
update public.filament_gate
   set passcode_hash = extensions.crypt('new passcode here', extensions.gen_salt('bf', 10)),
       failed_count = 0, locked_until = null;
delete from public.filament_sessions;
```

## Deploying

Vercel project `filament-shelf` (team KT Designs) is connected to this repo
with root directory `filament-shelf/site`.
