# Deployment

Production target: Ubuntu 24.04, Python 3.12, PostgreSQL, Nginx, no Docker. The
server is shared with other apps, so every step below is scoped to Accounting and
must not touch other services or databases.

Paths used throughout:

- Backend repo + venv: `/home/ubuntu/accounting`, venv at `/home/ubuntu/accounting/venv`
- Backend listens on `127.0.0.1:8011` (Gunicorn, behind Nginx)
- Frontend build output served from: `/var/www/accounting/frontend`
- Django static files: `/var/www/accounting/static`
- Backups: `/home/ubuntu/accounting-backups`

One domain serves both the API and the frontend, so there is no CORS setup and no
CORS package is used.

---

## 1. Database

Create a dedicated database and user (do this once, as a PostgreSQL superuser).
Never reuse another app's database or credentials.

```bash
sudo -u postgres psql <<'SQL'
CREATE USER accounting WITH PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
CREATE DATABASE accounting OWNER accounting;
SQL
```

## 2. Clone the repository (read-only GitHub deploy key)

Deployment is done through Git. The repo (backend + `/frontend`) is cloned into
`/home/ubuntu/accounting` from a private GitHub repo.

Generate a read-only deploy key on the server and add its public half to the
repository's **Settings → Deploy keys** (leave "Allow write access" unchecked):

```bash
ssh-keygen -t ed25519 -C "accounting-deploy" -f ~/.ssh/accounting_deploy -N ""

cat >> ~/.ssh/config <<'CONF'
Host github-accounting
    HostName github.com
    User git
    IdentityFile ~/.ssh/accounting_deploy
    IdentitiesOnly yes
CONF
chmod 600 ~/.ssh/config ~/.ssh/accounting_deploy
```

Print `~/.ssh/accounting_deploy.pub` and add it to the repo's deploy keys, then
clone (adjust the host alias and repo path):

```bash
git clone git@github-accounting:OWNER/REPO.git /home/ubuntu/accounting
```

## 3. Environment file

```bash
cd /home/ubuntu/accounting
cp .env.production.example .env
# Edit .env and fill in the real values (never commit .env).
chmod 600 .env
```

`.env` must set at least: `DJANGO_SETTINGS_MODULE=config.settings.prod`,
`DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`,
`DJANGO_STATIC_ROOT=/var/www/accounting/static`, `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `POSTGRES_HOST=127.0.0.1`, `POSTGRES_PORT=5432`,
`SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_SECONDS=3600`.

Value rules: every value must use only letters, numbers, `-` and `_`.
`DJANGO_ALLOWED_HOSTS` may also use `.` and `,` (comma separated hosts).

Generate `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Do not use Django's `get_random_secret_key` for this.

## 4. Virtualenv and backend dependencies

Create the shared web directories once and give them to the deploy user, before
any pip, collectstatic or frontend step:

```bash
sudo mkdir -p /var/www/accounting/frontend /var/www/accounting/static
sudo chown -R ubuntu:ubuntu /var/www/accounting
```

```bash
cd /home/ubuntu/accounting
python3.12 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements/prod.txt
```

## 5. First backend run

```bash
cd /home/ubuntu/accounting
export DJANGO_SETTINGS_MODULE=config.settings.prod
./venv/bin/python manage.py check --deploy
./venv/bin/python manage.py migrate --noinput
./venv/bin/python manage.py collectstatic --noinput
```

Static files land in `/var/www/accounting/static` (from `DJANGO_STATIC_ROOT`).

## 6. Frontend

Node 20+ and npm must already be installed on the server (the tooling never
installs Node). Build the frontend on the server and publish it:

```bash
cd /home/ubuntu/accounting/frontend
npm ci
npm run build
rsync -a --delete dist/ /var/www/accounting/frontend/
```

`deploy/update.sh` performs these steps for you (see below).

## 7. systemd service and backup timer

```bash
sudo cp deploy/accounting.service /etc/systemd/system/accounting.service
sudo cp deploy/accounting-backup.service /etc/systemd/system/accounting-backup.service
sudo cp deploy/accounting-backup.timer  /etc/systemd/system/accounting-backup.timer

sudo systemctl daemon-reload
sudo systemctl enable --now accounting.service
sudo systemctl enable --now accounting-backup.timer
```

The backup timer runs `deploy/backup.sh` daily; it writes custom-format dumps to
`/home/ubuntu/accounting-backups` (directory `700`, files `600`) and keeps the
newest 14.

## 8. Nginx

Never edit the site file inside the repo. Copy it to
`/etc/nginx/sites-available/accounting.conf` first, then set the domain in that
copy with `sed`, and validate it **before** reloading:

```bash
sudo cp deploy/nginx-accounting.conf /etc/nginx/sites-available/accounting.conf
sudo sed -i 's/YOUR_DOMAIN/your-domain.example.com/g' /etc/nginx/sites-available/accounting.conf
sudo ln -sf /etc/nginx/sites-available/accounting.conf /etc/nginx/sites-enabled/accounting.conf

sudo nginx -t
sudo systemctl reload nginx
```

Keep the site HTTP-only to start; Certbot adds TLS in the next step.

> Warning: never copy `deploy/nginx-accounting.conf` over
> `/etc/nginx/sites-available/accounting.conf` again after Certbot has run. The
> repo file is the pre-Certbot version; copying it back would delete the HTTPS
> settings Certbot added. Edit the live copy in `/etc/nginx/sites-available/`
> instead.

## 9. HTTPS with Certbot

```bash
sudo certbot --nginx -d YOUR_DOMAIN
```

Certbot rewrites the server block to redirect HTTP→HTTPS and manages renewal.
`SECURE_SSL_REDIRECT=True` and `SECURE_PROXY_SSL_HEADER` make Django aware it is
behind the TLS-terminating proxy. Once you have confirmed HTTPS works, you can
raise `SECURE_HSTS_SECONDS` in `.env`.

---

## Updating

```bash
cd /home/ubuntu/accounting
git pull --ff-only
bash deploy/update.sh
```

`deploy/update.sh` refuses to run as root, and stops before changing anything if
`.env`, `node`, or `npm` is missing or if Node is older than v20 (it never
installs Node). It then, in order: builds the frontend (`npm ci`, `npm run
build`), runs the database backup, installs `requirements/prod.txt` into the
venv, runs `manage.py check --deploy`, migrates, collects static files, copies
`frontend/dist/` to `/var/www/accounting/frontend/` with `rsync --delete` (only
if the build produced `dist/index.html`), and restarts only the `accounting`
service. It never runs `git`, `apt`, or any database DDL.

## Rolling back

Roll back the code to an earlier commit, rebuild, and redeploy:

```bash
cd /home/ubuntu/accounting
git log --oneline            # find the last known-good commit
git checkout <commit>        # or: git revert <bad-commit> for a new commit
bash deploy/update.sh
```

To return to the normal branch head afterwards: `git checkout main` (or your
branch) and run `git pull --ff-only`.

**Rolling back code does not undo database migrations.** If a rolled-back release
shipped migrations, the database schema stays ahead of the code. Something that
dropped or renamed a column may leave the older code broken. Prefer reverting with
a forward fix, and restore from a backup in `/home/ubuntu/accounting-backups`
(e.g. `pg_restore --clean --if-exists --dbname=accounting <file>.dump`) only when
a schema change must truly be undone.
