# Deployment, backups and launch checklist

## 1. Production stack

```bash
cp .env.example .env
# Required: DJANGO_SECRET_KEY (50+ random chars), POSTGRES_PASSWORD, DJANGO_ALLOWED_HOSTS,
# CORS_ALLOWED_ORIGINS, CSRF_TRUSTED_ORIGINS, FRONTEND_URL, SECURE_SSL_REDIRECT=true
docker compose up -d --build
docker compose exec backend python manage.py createsuperuser
```

Put a TLS-terminating proxy (Caddy, Traefik, a cloud load balancer or nginx with certbot) in front of the `frontend` service on port 8080. The backend trusts `X-Forwarded-Proto` for HTTPS detection.

| Service | Command | Notes |
|---|---|---|
| backend | gunicorn (migrates, collects static, seeds reference content on start) | `GUNICORN_WORKERS` env var, `/health/` checked by Compose |
| worker | `celery -A config worker` | Scale with `docker compose up --scale worker=2` |
| beat | `celery -A config beat` | Run exactly **one** instance |
| frontend | nginx | SPA, `/media`, `/static`, proxies `/api` and `/django-admin` |
| db / redis | Postgres 16 / Redis 7 | Use managed services in production if available |

### Object storage
Set `USE_S3=true`, `S3_ENDPOINT_URL` (blank for AWS), `S3_PUBLIC_BUCKET`, `S3_PRIVATE_BUCKET`, and AWS credentials. The private bucket must block public access; evidence URLs are presigned for 5 minutes.

### Email
Set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`. Use a verified sender domain (SPF, DKIM, DMARC).

### Malware scanning
`docker compose --profile scan up -d` and set `CLAMAV_HOST=clamav`. The Control Room overview shows whether scanning is connected.

## 2. Backups

**Database (daily, keep 30 days):**
```bash
docker compose exec -T db pg_dump -U scamguard -Fc scamguard > backups/scamguard_$(date +%F).dump
```

**Media volumes (daily):**
```bash
docker run --rm -v scamguard_media:/m -v scamguard_private_media:/p -v "$PWD/backups":/b alpine \
  tar czf /b/media_$(date +%F).tgz /m /p
```
With S3, enable bucket versioning and lifecycle rules instead.

Encrypt backups at rest and store them off-site. Private evidence backups are as sensitive as the live data.

## 3. Restore (test this monthly)

```bash
docker compose stop backend worker beat
docker compose exec -T db pg_restore -U scamguard -d scamguard --clean --if-exists < backups/scamguard_YYYY-MM-DD.dump
docker run --rm -v scamguard_media:/m -v scamguard_private_media:/p -v "$PWD/backups":/b alpine \
  sh -c "cd / && tar xzf /b/media_YYYY-MM-DD.tgz"
docker compose start backend worker beat
curl -f https://your-domain/health/
```

## 4. Monitoring

- `/health/` for uptime checks (returns 503 if the database is unreachable).
- JSON logs on stdout; ship them to your log platform. Each response carries an `X-Request-ID`.
- Control Room → Automation shows job status, errors, retries and YouTube quota usage.
- Add Sentry (`sentry-sdk[django]`) for error tracking before launch.

## 5. Launch checklist

- [ ] Privacy policy, terms and community guidelines reviewed by qualified counsel in Bangladesh
- [ ] HTTPS, HSTS and secure cookies verified (`python manage.py check --deploy --settings=config.settings.prod`)
- [ ] SMTP, S3 (private bucket blocked from public), ClamAV configured and tested
- [ ] API credentials for AI and YouTube set, and quotas checked
- [ ] Publisher feeds enabled only after reuse permission is confirmed
- [ ] Upload limits, malware scanning and evidence access tested with real files
- [ ] Moderator accounts created; moderators trained on verification criteria and redaction
- [ ] `seed_demo` **not** run in production; no demo data in the database
- [ ] Backup and restore rehearsed
- [ ] Limited pilot run; false positives, duplicates and abuse reviewed

## v4: automated collection

- **Worker and beat must both run** (`docker compose` starts them). Beat fires `dispatch-due-connectors` every
  minute; each connector keeps its own `next_run_at` in PostgreSQL, so restarts lose nothing. The Control Room's
  *System health* shows a scheduler heartbeat.
- Set `CREDENTIALS_ENCRYPTION_KEY` if admins should enter API keys in the Control Room. Back it up: without it,
  stored keys can't be decrypted (environment variables keep working).
- The classifier model is written to `CLASSIFIER_MODEL_DIR` (default `backend/classifier_models/`). It's rebuilt
  automatically if missing, and moderator corrections live in the database, so the folder doesn't need backups.
  Run `python manage.py train_classifier` after deploys that change the seed corpus.
- After the first deploy: `python manage.py seed_scamguard` (also runs `seed_sources`) and, if upgrading from v3,
  `python manage.py migrate_legacy_sources`.
- Outbound HTTPS is required to: news.google.com, www.youtube.com, api.gdeltproject.org, www.reddit.com,
  openphish.com, cirt.gov.bd, plus any keyed APIs you enable. The frontend embeds `youtube-nocookie.com` and loads
  thumbnails from `i.ytimg.com`; allow both in any Content-Security-Policy.
- Never run `seed_feed_demo` in production (it refuses when `DEBUG` is off).
