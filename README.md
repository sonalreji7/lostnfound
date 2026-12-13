# Lost & Found

A mobile-first Django Lost & Found web app for exhibitions, managed with `uv` and ready for Vercel + Neon Postgres + Vercel Blob.

## Features

- **No visitor login required**: Visitors can search, filter (`All` / `Found` / `Lost`), browse paginated lists, and report lost or found items.
- **Photo preview & compression**: Client-side canvas resizing/compression keeps uploads under 3.5 MB (within Vercel's 4.5 MB request body limit) with live preview and `"Use my location"` geolocation support.
- **Admin-only moderation**: Staff users logged in via `/admin/` can edit, delete, and mark items as returned either in Django Admin or inline on item cards.
- **Environment-aware storage**:
  - Uses **Neon Postgres** when `DATABASE_URL` is set, or **SQLite** locally.
  - Uses **Vercel Blob** (`vercel-blob` sync SDK) when `BLOB_READ_WRITE_TOKEN` is set, or local `media/` otherwise.
  - Static files are collected to `lostnfound/staticfiles/` and served via WhiteNoise / Vercel CDN.

## Local Development (`uv`)

```bash
uv sync
uv run python lostnfound/manage.py migrate
uv run python lostnfound/manage.py createsuperuser
uv run python lostnfound/manage.py runserver
```

Optional: copy `.env.example` to `.env` to customize `SECRET_KEY`, `DEBUG`, `DATABASE_URL`, or `BLOB_READ_WRITE_TOKEN`.

### Run Tests

```bash
uv run python lostnfound/manage.py test
```

## Deploying to Vercel

See environment variables in `.env.example`:

- `SECRET_KEY` (required when `DEBUG=False`; `DEBUG` defaults to `False` on Vercel)
- `DATABASE_URL` (provisioned automatically by Neon integration)
- `BLOB_READ_WRITE_TOKEN` (created automatically when connecting a public Vercel Blob store)
- `ALLOWED_HOSTS` (optional; `.vercel.app` and Vercel deployment URLs are allowed automatically)
