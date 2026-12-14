# Bella's Hair Braiding: bellashairbraiding.com

A one-page, phone-first website with a booking request form, plus a private admin area at
`/admin/` where the owner edits services, prices, business details, FAQs and reviews, and
manages booking requests. Changes show on the site as soon as they're saved.

- **Stack:** Django 6.1 (Python 3.12+), PostgreSQL in production (SQLite locally),
  server-rendered templates, plain CSS and a little JavaScript. No front-end framework.
- **Email:** booking requests are emailed to the address in Business details
  (`hello@bellashairbraiding.com`) through Postmark or Resend (via django-anymail).
- **Approved design:** `design/` (static mockups; open `design/index.html`).

## Run it locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate          # creates the database and seeds the 5 services, FAQs, hours
.venv/bin/python manage.py create_admin you@example.com
.venv/bin/python manage.py runserver
```

Open http://localhost:8000 for the site and http://localhost:8000/admin/ for the admin area.
Locally, emails are printed in the terminal instead of being sent.

Run the tests (these cover the brief's acceptance checks):

```bash
.venv/bin/python manage.py test salon
```

## Create the first admin user

```bash
python manage.py create_admin owner@bellashairbraiding.com
```

It asks for a password twice (at least 10 characters, not a common one). Run it again with the
same email to reset that person's password from the server. Add more admin users the same way.
Admins sign in with their email. After 5 wrong passwords, sign-in pauses for 15 minutes. "Forgot
your password?" emails a reset link that works for 2 hours.

## Deploy on Render

`render.yaml` sets up everything: the website (`bellas-web`) and a Postgres database (`bellas-db`),
both in Render's Frankfurt region. `build.sh` runs on every deploy: it installs packages,
prepares images and styles, updates the database, creates the first admin and deletes booking
requests older than 12 months.

1. In Render, choose **New → Blueprint** and pick this GitHub repository. Allow Render access to it if asked.
2. Render asks for the values it can't fill in itself. For each:
   - `ADMIN_EMAIL` and `ADMIN_PASSWORD`: the owner's sign-in. The password must be at least 10 characters
     and not too common. If it's refused, the build log says so and you can change it and redeploy.
   - `EMAIL_PROVIDER` plus `POSTMARK_SERVER_TOKEN` or `RESEND_API_KEY`: leave blank until the email
     account is ready (step 6). Until then, booking requests are still saved and shown in `/admin`,
     but no email is sent.
3. Click **Deploy Blueprint**. When the build finishes, open the `https://bellas-web….onrender.com`
   address Render shows and sign in at `/admin/`.
4. In **bellas-web → Environment**, delete `ADMIN_PASSWORD`. The admin stays; the build never
   changes an existing admin's password. (To reset a forgotten password later, use "Forgot your password?".)
5. **Domain:** in **bellas-web → Settings → Custom Domains**, add `bellashairbraiding.com` and
   `www.bellashairbraiding.com`, then add the DNS records Render shows at the domain registrar.
   Render issues the HTTPS certificates. `www` redirects to the main address.
6. **Email:** create a Postmark (or Resend) account, verify `bellashairbraiding.com` there (more DNS
   records), then in **bellas-web → Environment** set `EMAIL_PROVIDER` to `postmark` (or `resend`)
   and paste its key. Saving redeploys the site.

**Before taking real bookings, move off the free plans:**
- **The free database is deleted 30 days after it's created** (after a 14-day grace period) and has no
  backups. Change `plan: free` under `databases` in `render.yaml` to a paid plan, push, and
  approve the change in Render. Paid plans include daily backups, so `scripts/backup.sh` isn't needed.
- The free website sleeps after 15 minutes without visitors, and the next visitor waits about a
  minute. A paid web plan stays awake.

**Clean-up without a paid scheduled job:** Render has no free cron jobs, so old booking requests
are deleted on every deploy and whenever the owner opens the requests page. With a paid plan you
can instead add a Render cron job running `python manage.py purge_old_requests` daily.

## Deploy elsewhere

Any host that runs a Python web app plus a Postgres database works, for example Railway,
Fly.io, Heroku or a small VPS.

1. Create a Postgres database and set the environment variables from `.env.example`
   (`SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`, `SITE_URL`, `CANONICAL_HOST`, email keys).
   Set `DEBUG=false`.
2. **Build step:** `pip install -r requirements.txt && python manage.py collectstatic --noinput`
3. **Release step:** `python manage.py migrate --noinput` (in the `Procfile`)
4. **Start command:** `gunicorn config.wsgi --workers 2` (in the `Procfile`)
5. Create the owner's sign-in: `python manage.py create_admin owner@bellashairbraiding.com`
6. **Domain:** point `bellashairbraiding.com` and `www.bellashairbraiding.com` at the host and turn on HTTPS
   (most hosts issue certificates automatically). With `DEBUG=false` the app redirects HTTP to HTTPS,
   sends HSTS, and redirects `www` to the main address.
7. **Email:** create a Postmark (or Resend) account, verify the `bellashairbraiding.com` domain
   (add their DNS records), then set `EMAIL_PROVIDER` and its key.
8. **Daily jobs** (cron or the host's scheduler):
   - `python manage.py purge_old_requests`: deletes booking requests older than 12 months.
   - `scripts/backup.sh /path/to/backups`: daily database backup, keeps 14 days.
     Many managed Postgres plans also include daily backups; if yours does, check it keeps
     at least 14 days and you can skip the script.

## Back up and restore

```bash
scripts/backup.sh backups/                       # writes backups/bellas-<date>.dump.gz (Postgres) or .sqlite3.gz
scripts/restore.sh backups/bellas-<date>.dump.gz # asks you to type RESTORE, then replaces all data
```

`backup.sh` uses `DATABASE_URL` (needs `pg_dump`) or falls back to the local `db.sqlite3`.
Keep a copy of backups off the server (for example, sync the folder to cloud storage).
Test a restore into a spare database once after launch.

## What's where

| Path | What |
|---|---|
| `salon/models.py` | Services, FAQs, reviews, business details, opening hours, booking requests |
| `salon/views.py`, `salon/forms.py` | Public page, booking form rules, owner email, robots.txt, sitemap |
| `salon/admin_views.py` | Admin area (sign-in, requests, services, photos, details, Q&A) |
| `salon/photos.py` | Turns an uploaded photo into small WebP files for the gallery |
| `salon/templates/salon/` | Page, admin and email templates |
| `salon/static/salon/` | CSS, JS, brand logos (unaltered), WebP images, favicons, link-preview image |
| `salon/migrations/0002_seed_content.py` | Starting content and placeholders |
| `scripts/` | Backup, restore, and rebuilding the link-preview image |

## Brief compliance notes

- **Booking spam:** a hidden honeypot field (bots get a fake "thanks" and nothing is saved), at most
  3 requests per phone number per 24 hours, and 10 per connection per hour. No picture puzzles.
- **Privacy:** only the listed fields are collected. Requests are visible only in the admin area,
  removed after 12 months, and the rate-limit records store hashed keys, never raw IP addresses.
- **Security:** hashed passwords (Django's PBKDF2), CSRF protection on every form, server-side
  validation of every input, limited sign-in attempts, admin pages sent with `noindex` and blocked in
  robots.txt, no framing of pages (`X-Frame-Options: DENY`), secure cookies over HTTPS.
- **Performance:** first load is small (HTML, CSS, JS and the hero photo) plus the Google Fonts files (Fraunces 600, Nunito
  400/700, `font-display: swap`). Images are WebP at their display size, and everything below the
  hero is lazy-loaded. The map only loads when tapped.
- **Images:** the hero, booking and style photos are **AI-generated illustrations** from
  `bellas-website-images 4`. The hero and booking photos are labelled "Illustrative image"; the photos on
  the service cards are labelled "Style inspiration" and chosen per service in Admin > Services. The
  Kids' styles card has none, because every bundled photo shows an adult.
- **Gallery:** real client photos are uploaded in **Admin > Photos** (up to 60). Uploads are cropped to
  portrait 4:5, stripped of hidden details such as location, saved as two small WebP files **in the
  database** (Render's free disk is wiped on every deploy), and served at `/photos/...webp` with a
  one-year cache. The gallery section and its menu link only appear once there's at least one photo.
- **SEO:** the page title and description leave out placeholders like `[CITY]` and pick up the city and
  lowest price once they're filled in. The structured data (JSON-LD) describes the salon, its price list
  and opening hours, and adds the FAQs once their draft wording has been saved. The sitemap lists gallery
  photos. There's also a web app manifest and a link-preview image (`scripts/make_og_image.py`).
- **Reviews:** the section only appears once the owner adds a real review in the admin area.
- **Draft copy:** service descriptions, FAQ answers and the About text are drafts. The admin area
  marks them "Draft wording" until the owner edits and saves each one.

### Not yet verified

- A Lighthouse mobile run (target 90+ for performance and accessibility). Run it against the
  deployed site, since local results don't reflect real hosting.
- Real email delivery (needs the Postmark/Resend account and DNS records).
- Testing on a real iPhone (Safari) and Android phone (Chrome). It has been checked in a desktop
  browser at 360, 390, 768 and 1280 px wide.

## Placeholders still to replace

All of these are edited in the admin area, with no code changes:

| Placeholder | Where to change it |
|---|---|
| `[PRICE]`, `[TIME]` | Admin > Services (each service) |
| `[PHONE]` (phone and WhatsApp) | Admin > Details > Contact |
| `[REPLY TIME]` | Admin > Details > Contact |
| `[ADDRESS]`, `[CITY]`, `[PARKING AND TRANSPORT]` | Admin > Details > Address |
| `[HOURS]` | Admin > Details > Opening hours (set times; switch off closed days) |
| `[OWNER NAME]`, draft bio | Admin > Details > About you |
| `[HAIR INCLUDED ANSWER]`, `[PAYMENT METHODS]` | Admin > Q&A > the two FAQ answers |

Also still to supply or confirm:

- Real client photos for the gallery (upload 8 to 12 in Admin > Photos), the owner's photo, and
  optionally a real hero photo.
- Client reviews (the section stays hidden until then).
- Deposit and cancellation rules (left off the page, as the brief says).
- Country calling code (Admin > Details), so "Reply on WhatsApp" works with local numbers like 07700…
- `TIME_ZONE` (defaults to `Europe/London`) and the currency in prices, once the city is known.
- Whether new requests should also reach the owner by WhatsApp or text (currently email + admin area only).
- Hosting provider and who deploys.
