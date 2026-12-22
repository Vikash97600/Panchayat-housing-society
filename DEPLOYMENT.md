# Panchayat deployment guide

From Windows and GitHub to a single Ubuntu 24.04 LTS VPS. For the Django 5.2 LTS release. These are instructions for a candidate deployment. No server has been provisioned or tested.

## 1. Plan the deployment

Browser → HTTPS Nginx → Daphne on 127.0.0.1:8001 → Django templates, REST and Channels → local MySQL and Redis.

- **Frontend** lives in templates/ and static/. Django renders the pages and Nginx serves the collected CSS, JavaScript, images and fonts. There is no npm build or second frontend domain.
- **Backend** runs panchayat.asgi:application for HTTP and WebSockets. Gunicorn serving only WSGI would leave chat and alerts without WebSockets.
- **Data** lives in MySQL and a private media directory for PDFs, signatures and invoices. Redis handles Channels and shared caching. Keep databases off the public internet.
- **Capacity** for a small pilot could start at 2 vCPUs, 4 GB RAM and 60 GB SSD. Measure actual usage. A single VPS has no failover.
- **Prerequisites** include a domain, a VPS with a fixed public IP, sudo access, GitHub access, an authorised SMTP sender, Groq and Gemini keys for AI features and encrypted off-site backup storage.

**Before public launch**, build and test on a separate staging VPS using fictional data. The project uses Django 5.2 LTS, mysqlclient and ReportLab. Verify your release against MySQL, Redis and your own providers before opening access. See [Django support dates](https://www.djangoproject.com/download/) and the [deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

Use different credentials and hostnames for staging and production. Replace society.example.com throughout, including inside configuration files. This guide assumes a dedicated fresh server, direct DNS without a CDN, an SSH account called ubuntu, Bash and the standard SSH port. Commands apply to this layout only.

## 2. Create the server, key and DNS record

1. In Windows PowerShell generate a dedicated SSH key. Choose a passphrase and a new filename if the path exists. Upload only the .pub content to the provider.
```powershell
ssh-keygen -t ed25519 -f "$HOME\.ssh\panchayat_vps"
Get-Content "$HOME\.ssh\panchayat_vps.pub"
```
2. Create an Ubuntu 24.04 LTS VPS, attach your key, enable backups and reserve an IPv4 address. Keep the provider recovery console available.
3. In the cloud firewall allow TCP 22 from your public IP, TCP 80 from everyone for certificate validation, and TCP 443 only from your IP during testing. Deny all other inbound connections, including IPv6 equivalents. Keep outbound DNS, HTTPS, package downloads and SMTP available.
4. In DNS create an A record for society under your domain pointing at the VPS. Use TTL 300 during cutover. Only add AAAA if IPv6 works end to end. Use a staging hostname first. For an existing live site plan a maintenance window before changing its DNS.
5. Substitute the VPS IP below. Check the DNS answer. Compare the SSH fingerprint with the provider console before accepting it.
```powershell
Resolve-DnsName society.example.com -Type A
ssh -i "$HOME\.ssh\panchayat_vps" ubuntu@203.0.113.10
```

## 3. Prepare Ubuntu

Run subsequent Bash blocks over SSH, individually. Stop on errors. Replace 198.51.100.20 with your own public IP. Keep the current session open and test a second SSH session after activating the firewall. See [Ubuntu firewall guidance](https://ubuntu.com/server/docs/how-to/security/firewalls/).
```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y git curl openssl ufw nginx certbot mysql-server redis-server \
  python3-venv python3-dev build-essential pkg-config default-libmysqlclient-dev \
  libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core fonts-noto-core
sudo ufw allow from 198.51.100.20 to any port 22 proto tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status verbose
sudo systemctl enable --now mysql redis-server nginx
python3 --version
sudo mysql -e "SELECT VERSION();"
redis-cli ping
sudo ss -lntp
```
Expect Python 3.12, MySQL 8 and PONG. Check that ports 3306, 33060 and 6379 listen only on loopback. If needed adjust bind-address and mysqlx-bind-address in /etc/mysql/mysql.conf.d/mysqld.cnf and bind in /etc/redis/redis.conf. Keep Redis protected mode enabled. Restart the affected service. Keep the cloud firewall restriction on 443 while staging. Reboot and reconnect if /var/run/reboot-required exists. See [Redis security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).

## 4. Create service account and release directories

Run once. The SSH user owns release code. The system account reads code and writes private media. Uploads live outside releases.
```bash
sudo useradd --system --home-dir /srv/panchayat --shell /usr/sbin/nologin panchayat
sudo install -d -m 755 /srv/panchayat
sudo install -d -o "$USER" -m 755 /srv/panchayat/releases
sudo install -d -o panchayat -g panchayat -m 750 /srv/panchayat/media
sudo install -d -o root -g panchayat -m 750 /etc/panchayat
sudo install -d -m 755 /var/www/acme
sudo install -d -m 700 /var/backups/panchayat
umask 022
cd /srv/panchayat/releases
git clone https://github.com/Vikash97600/Panchayat-housing-society.git r1
cd r1
git checkout --detach origin/main
git rev-parse HEAD
test -f manage.py && test -f templates/landing/home.html
git ls-files .env 'media/*'
```
The last command should print nothing. For private GitHub access use a read-only deploy key and SSH clone URL. Never put a token into the URL. On production substitute the approved release SHA from step 13. Never copy Windows venv, .env or test data to production.

## 5. Install the application dependencies

The repository includes the Django 5.2 upgrade, mysqlclient, Redis clients, ReportLab and authenticated WebSockets. Install the checked-in dependencies on both staging and production. WeasyPrint is optional. ReportLab provides PDF rendering if WeasyPrint is unavailable. See [Django database guidance](https://docs.djangoproject.com/en/5.2/ref/databases/).
```bash
cd /srv/panchayat/releases/r1
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -c "import django, MySQLdb, reportlab, redis; print(django.get_version())"
```
On staging, audit the installed environment. Review findings and retest any dependency changes before promoting a release.
```bash
python3 -m venv /srv/panchayat/releases/audit-tools
/srv/panchayat/releases/audit-tools/bin/pip install pip-audit
.venv/bin/python -m pip freeze > /srv/panchayat/releases/staging-freeze.txt
/srv/panchayat/releases/audit-tools/bin/pip-audit --no-deps --disable-pip -r /srv/panchayat/releases/staging-freeze.txt
```
Verify the AI integrations with your chosen providers. Model availability depends on the account and region.

## 6. Set up MySQL and private configuration

Use a fresh database for each environment. This example uses the local Unix socket. Generate two independent secrets in a private terminal and save them in your password manager. Do not share the output.
```bash
openssl rand -hex 32
openssl rand -hex 48
sudo env MYSQL_HISTFILE=/dev/null mysql
```
At the mysql prompt replace REPLACE_DB_PASSWORD with the first random value. The account gets migration rights on the application schema only. A stricter installation can use a separate migration account and restrict runtime to data operations.
```sql
CREATE DATABASE panchayat CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'panchayat'@'localhost' IDENTIFIED BY 'REPLACE_DB_PASSWORD';
GRANT ALL PRIVILEGES ON panchayat.* TO 'panchayat'@'localhost';
SHOW GRANTS FOR 'panchayat'@'localhost';
EXIT;
```
Check the credentials. Enter the DB password when prompted.
```bash
mysql -u panchayat -p -h localhost panchayat -e 'SELECT DATABASE(), CURRENT_USER();'
sudo install -o root -g panchayat -m 640 /dev/null /etc/panchayat/app.env
sudoedit /etc/panchayat/app.env
```
Paste the following settings. Use the second generated value for SECRET_KEY. Leave DEBUG exactly False. Preserve SECRET_KEY between releases. Use separate secrets for each environment. Never recreate an existing file with the install command above because it truncates it.
```dotenv
DJANGO_SETTINGS_MODULE=panchayat.settings
ALLOWED_HOSTS=society.example.com
CORS_ALLOWED_ORIGINS=
CSRF_TRUSTED_ORIGINS=
TRUST_PROXY_SSL_HEADER=True
MEDIA_ROOT=/srv/panchayat/media
SECRET_KEY=REPLACE_DJANGO_SECRET
DEBUG=False
DB_NAME=panchayat
DB_USER=panchayat
DB_PASSWORD=REPLACE_DB_PASSWORD
DB_HOST=localhost
DB_PORT=3306
REDIS_URL=redis://127.0.0.1:6379/0
CACHE_URL=redis://127.0.0.1:6379/1
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=sender@example.com
EMAIL_HOST_PASSWORD=REPLACE_SMTP_SECRET
DEFAULT_FROM_EMAIL=sender@example.com
GROQ_API_KEY=REPLACE_GROQ_KEY
GROQ_BYLAW_MODEL=openai/gpt-oss-20b
GROQ_BYLAW_FALLBACK_MODEL=openai/gpt-oss-120b
GEMINI_API_KEY=REPLACE_GEMINI_KEY
```
1. Use the actual SMTP hostname, port, verified sender and credentials from your provider. For implicit TLS use its SSL port, EMAIL_USE_SSL=True and EMAIL_USE_TLS=False. Configure SPF, DKIM and DMARC with the relay's DNS records. Check the VPS allows outbound SMTP.
2. Use [Groq](https://console.groq.com/) credentials for voice and bylaw questions and [Google AI Studio](https://aistudio.google.com/) credentials for summaries. Verify model access. Decide which society documents and recordings may be sent to providers before enabling them.
3. This file uses simple KEY=value entries. Quote values containing whitespace using systemd EnvironmentFile syntax. Never commit it or print it in logs.

### Optional transfer of existing records

Skip for a fresh installation. A Git clone does not contain MySQL records or local media. Only migrate authorised data. Review demo accounts, default passwords and private documents first. Back up both machines. Rehearse the migration in isolation before cutover. Stop writes on the source during the final database and media copy.

In Windows PowerShell from the old project folder, substitute the old database name and MySQL user. Use the actual mysqldump binary path if it is outside PATH. The result-file option avoids PowerShell encoding changes. Use a new private working directory.
```powershell
$transfer = Join-Path $HOME "panchayat-transfer"
New-Item -ItemType Directory -Path $transfer -ErrorAction Stop
mysqldump -u root -p --single-transaction --no-tablespaces --set-gtid-purged=OFF --default-character-set=utf8mb4 --result-file="$transfer\source.sql" panchayat_db
if ($LASTEXITCODE -ne 0) { throw "Dump failed" }
tar -czf "$transfer\media.tar.gz" media
if ($LASTEXITCODE -ne 0) { throw "Media archive failed" }
Get-FileHash "$transfer\source.sql","$transfer\media.tar.gz"
ssh -i "$HOME\.ssh\panchayat_vps" ubuntu@203.0.113.10 "mkdir -m 700 ~/incoming"
scp -i "$HOME\.ssh\panchayat_vps" "$transfer\source.sql" "$transfer\media.tar.gz" ubuntu@203.0.113.10:incoming/
```
On the VPS compare hashes and inspect the archive. Import only into an empty schema before running Django migrations. Use a trusted archive containing only media/ and its files. If the old installation has no uploads, skip archive commands on both ends.
```bash
cd ~/incoming
sha256sum source.sql media.tar.gz
tar -tzf media.tar.gz | head
mysql -u panchayat -p panchayat -e 'SHOW TABLES;'
```
Stop if any tables exist. Only after verification run the import.
```bash
mysql -u panchayat -p panchayat < source.sql
sudo tar --no-same-owner -xzf media.tar.gz -C /srv/panchayat
sudo chown -R panchayat:panchayat /srv/panchayat/media
sudo chmod -R u=rwX,g=rX,o= /srv/panchayat/media
```
Compare user counts and a sample of invoices against the source after migration. Remove temporary copies securely after verifying backups. See [MySQL dump options](https://dev.mysql.com/doc/refman/8.0/en/mysqldump.html).

## 7. Apply production settings and run checks

Django reads the production settings from step 6. DEBUG defaults to False. Set DEBUG=True explicitly only for local development. ALLOWED_HOSTS is a comma-separated list of exact names without ports or schemes. This same-origin setup leaves CORS and extra CSRF origins empty. If a separate frontend is authorised, specify its exact HTTPS origin in CORS_ALLOWED_ORIGINS and review its CSRF needs independently.

Only trust the forwarded scheme when a private proxy overwrites the header and Daphne listens on loopback. Production enforces HTTPS and secure cookies. Redis is mandatory for Channels and shared caching. CACHE_URL defaults to REDIS_URL, and the example separates them into two logical databases. The deployment check pings both services. Never publish Redis to the internet.

Create a management helper. It runs as the service account in a chosen release with the same environment as the live app. The first argument is the release name. It requires sudo for systemd-run.
```bash
sudo tee /usr/local/bin/pmanage >/dev/null <<'SH'
#!/bin/bash
set -eu
release=$1
shift
[[ "$release" =~ ^r[0-9]+$ ]] || exit 2
dir=/srv/panchayat/releases/$release
exec sudo systemd-run --quiet --wait --pipe --collect \
  --uid=panchayat --gid=panchayat --working-directory="$dir" \
  --property=EnvironmentFile=/etc/panchayat/app.env \
  "$dir/.venv/bin/python" manage.py "$@"
SH
sudo chmod 755 /usr/local/bin/pmanage
pmanage r1 check
pmanage r1 check --deploy
pmanage r1 makemigrations --check --dry-run
pmanage r1 migrate --plan
```
Review all warnings. Resolve failures before proceeding. Missing migrations should be created, reviewed and committed on a development branch. Avoid generating schema changes directly in production.

### Staging tests only

On the separate staging machine grant rights to the test schema only. The test runner creates and drops it. Never run against a live database or live uploads.
```bash
sudo mysql <<'SQL'
GRANT ALL PRIVILEGES ON `test\_panchayat`.* TO 'panchayat'@'localhost';
SQL
cd /srv/panchayat/releases/r1
cat > staging_checks.py <<'PY'
from panchayat.settings import *
import tempfile
SECURE_SSL_REDIRECT = False
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
MEDIA_ROOT = tempfile.mkdtemp(prefix="panchayat-test-")
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PY
pmanage r1 test apps --settings=staging_checks --noinput
```
Use sandbox integration credentials. Resolve every failure and repeat the tests. Keep staging_checks.py out of production. Verify real Redis and email separately in step 12.

## 8. Deploy schema, static files and application administrator

Back up existing data before applying migrations. On a fresh installation run these commands in order.
```bash
cd /srv/panchayat/releases/r1
pmanage r1 migrate --noinput
pmanage r1 migrate --check
pmanage r1 showmigrations
sudo install -d -o panchayat -g panchayat -m 755 "$PWD/staticfiles"
pmanage r1 collectstatic --noinput
sudo chmod -R a+rX "$PWD/staticfiles"
sudo -u www-data test -r "$PWD/staticfiles/landing/landing.css"
pmanage r1 shell -c "from django.core.cache import cache; cache.set('probe', 'ok', 30); assert cache.get('probe') == 'ok'; print('Redis cache OK')"
```
Expect all required migrations marked [X]. Nginx must be able to read staticfiles but must never serve the project root or private media. Django renders templates directly. Keep external font and icon CDNs reachable or bundle the assets locally.

For a new database create a unique application administrator. The demo seed command creates a publicly documented password. Skip it. A plain Django superuser also lacks the required application role and approval. If importing an existing administrator, verify the account and change any known default password instead.

Run this interactive command from the release directory. Enter a real administrator email and a new strong password twice. No password appears in shell history.
```bash
cd /srv/panchayat/releases/r1
sudo systemd-run --quiet --wait --pty --collect --uid=panchayat --gid=panchayat \
  --working-directory="$PWD" --property=EnvironmentFile=/etc/panchayat/app.env \
  "$PWD/.venv/bin/python" manage.py shell -c '
from getpass import getpass
from django.contrib.auth.password_validation import validate_password
from apps.accounts.models import CustomUser
email = input("Admin email: ").strip().lower()
if CustomUser.objects.filter(email__iexact=email).exists():
    raise ValueError("Email already exists")
user = CustomUser(username="site_admin", email=email, role="admin",
                  is_active=True, is_approved=True, first_name="Site", last_name="Admin")
pw = getpass("Password: ")
if pw != getpass("Repeat password: "):
    raise ValueError("Passwords differ")
validate_password(pw, user)
user.set_password(pw)
user.save()
print("Application admin created")'
```
This grants access to /admin-panel/ only. It does not grant Django staff or superuser powers.


## 9. Run the backend continuously with systemd

Create the current symlink on a new host. It points at the tested release directory. If it exists already, use the upgrade procedure in step 15.
```bash
sudo ln -s /srv/panchayat/releases/r1 /srv/panchayat/current
sudo tee /etc/systemd/system/panchayat.service >/dev/null <<'UNIT'
[Unit]
Description=Panchayat Django ASGI
After=network.target mysql.service redis-server.service
Requires=mysql.service redis-server.service

[Service]
Type=simple
User=panchayat
Group=panchayat
WorkingDirectory=/srv/panchayat/current
EnvironmentFile=/etc/panchayat/app.env
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/srv/panchayat/current/.venv/bin/daphne -b 127.0.0.1 -p 8001 --proxy-headers --access-log /dev/null panchayat.asgi:application
Restart=on-failure
RestartSec=5
UMask=0027
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=/srv/panchayat/media

[Install]
WantedBy=multi-user.target
UNIT
sudo systemd-analyze verify /etc/systemd/system/panchayat.service
sudo systemctl daemon-reload
sudo systemctl enable --now panchayat
sudo systemctl status panchayat --no-pager
curl -sS -o /dev/null -w '%{http_code}\n' -H 'Host: society.example.com' \
  -H 'X-Forwarded-Proto: https' http://127.0.0.1:8001/welcome/
```
Expect active (running) and HTTP 200. If it fails, inspect sudo journalctl -u panchayat -n 80 --no-pager. Check file permissions, Python imports and settings. Daphne accepts proxy headers only from the local Nginx listener in this layout. Disabling its access log avoids recording signed WebSocket URLs. See [Channels deployment](https://channels.readthedocs.io/en/stable/deploying.html).

## 10. Issue the HTTPS certificate

The following configuration is for a dedicated fresh server. It keeps the application inaccessible over plaintext HTTP. Do not remove another site's default configuration. The sample uses a domain-specific virtual host alongside Ubuntu's default site.
```bash
sudo tee /etc/nginx/sites-available/panchayat >/dev/null <<'NGINX'
server {
    listen 80;
    listen [::]:80;
    server_name society.example.com;
    location ^~ /.well-known/acme-challenge/ { root /var/www/acme; }
    location / { return 301 https://society.example.com$request_uri; }
}
NGINX
sudo ln -s /etc/nginx/sites-available/panchayat /etc/nginx/sites-enabled/panchayat
sudo nginx -t && sudo systemctl reload nginx
sudo certbot certonly --webroot -w /var/www/acme -d society.example.com
sudo certbot certificates
```
Enter the renewal contact and review the terms. Check the certificate and private key paths reported by Certbot. Use the actual paths in step 11 if different. If validation fails, verify A and AAAA records, port 80 and the challenge directory. See [Certbot webroot instructions](https://eff-certbot.readthedocs.io/en/stable/using.html#webroot).

## 11. Connect the frontend, API and WebSockets through Nginx

Append this block **once** to the HTTP configuration. For subsequent edits use sudoedit. The WebSocket path forwards upgrade headers. Clients offer panchayat.jwt and the access token as WebSocket subprotocols. The server selects only panchayat.jwt. Keep handshake headers private. Legacy alert clients can still use query tokens, so WebSocket access logging remains disabled. Nginx overwrites forwarded IP and scheme headers. This matters for the password recovery throttle. Do not place another proxy in front without revisiting trusted IP handling. See [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html).
```bash
sudo tee -a /etc/nginx/sites-available/panchayat >/dev/null <<'NGINX'

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name society.example.com;
    ssl_certificate /etc/letsencrypt/live/society.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/society.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    if ($host != society.example.com) { return 444; }
    client_max_body_size 12m;
    location /static/ {
        alias /srv/panchayat/current/staticfiles/;
        expires -1;
        add_header X-Content-Type-Options nosniff always;
    }
    location /media/ { return 404; }
    location /django-admin/ { return 404; }
    location /ws/ {
        access_log off;
        proxy_pass http://127.0.0.1:8001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_read_timeout 120s;
    }
}
NGINX
sudo nginx -t && sudo systemctl reload nginx
sudo install -d -m 755 /etc/letsencrypt/renewal-hooks/deploy
sudo tee /etc/letsencrypt/renewal-hooks/deploy/reload-panchayat >/dev/null <<'SH'
#!/bin/sh
/usr/sbin/nginx -t && /usr/bin/systemctl reload nginx
SH
sudo chmod 755 /etc/letsencrypt/renewal-hooks/deploy/reload-panchayat
sudo systemctl enable --now certbot.timer
sudo certbot renew --dry-run
```
The app admin remains available at /admin-panel/. Keep /media/ private. Use the authenticated invoice and bylaw download APIs. Review any direct media previews that fail and provide authorised application routes instead of exposing the directory. Restrict access to error logs and redact sensitive URLs before exporting diagnostics.

## 12. Verify each layer before opening access

Use the VPS loopback tests first. Then use a real browser from the allowed IP. A plain HTTP request should redirect to HTTPS. The landing page and stylesheet should return 200. Private media should return 404 and the unauthenticated profile should return 401.
```bash
host=society.example.com
curl -I --resolve "$host:80:127.0.0.1" "http://$host/"
for route in / /welcome/ /login/ /register/ /static/landing/landing.css /media/example.pdf /api/auth/me/; do
  curl --resolve "$host:443:127.0.0.1" -sS -o /dev/null \
    -w "%{http_code} $route\n" "https://$host$route"
done
sudo systemctl is-active nginx mysql redis-server panchayat
sudo systemctl is-enabled nginx mysql redis-server panchayat
sudo journalctl -u panchayat -n 40 --no-pager
```

Use only test users and test societies for the following exercises.

1. **Landing and assets.** Open https://society.example.com/ in a private browser. Confirm fonts, images, role previews and mobile layout. Check DevTools Network for 404s, mixed content and calls to localhost. After login, / resumes the correct dashboard. /welcome/ always shows the public tour.
2. **Admin.** Sign in at /login/ with the account from step 8. Create a society with address, wings and flat count. Assign its secretary and treasurer. Confirm the society becomes active. Configure available services and generate slots.
3. **Accounts.** Register a resident at /register/. Check that the resident cannot sign in until approved. Approve the application and verify the correct flat. Add a guard through the committee workflow. Sign in as each role.
4. **Email.** Request a reset for a second approved mailbox you control. Inspect the recipient, including the To field. Paste the code, set a new password and confirm the previous password and reused code fail. A sent-mail copy in the sender mailbox is normal. Never send a test reset to a real resident.
5. **Finance.** With three eligible test flats, save ₹1,000 for a month. Confirm ₹333.34 + ₹333.33 + ₹333.33. Mark one paid, download its PDF and verify email, references and permissions. A second society must have no access. Save unchanged amounts and confirm no duplicate payment.
6. **Bookings and complaints.** Book, cancel and rebook one slot. Verify the original cancellation cannot free the new reservation. Assign a complaint, change status and confirm the assignee stays. Test a photo and microphone recording over HTTPS.
7. **AI.** Upload a searchable bylaw PDF. Ask a question whose answer is known. Compare it with the source text. Verify a voice transcription and a complaint summary independently. Check API quota and provider model permissions.
8. **Chat and alerts.** Open two authorised accounts in separate browser profiles. DevTools → Network → WS should show status 101 for /ws/chat/ROOM_ID/ and /ws/alerts/ as applicable. Exchange messages. In an isolated staging society only, trigger and resolve a clearly announced drill. Confirm live updates and the 15-second fallback. Polling can mask a failed socket. Never share screenshots containing tokens.
9. **Isolation and durability.** Verify a second test society cannot access the first society's records. Test a visitor check-in and check-out, notice and poll. Reboot staging, reconnect, confirm services auto-start and open an existing PDF.
10. **Operations.** Confirm certificate renewal, disk space, backups and a restore rehearsal before admitting real users. Schedule external HTTPS monitoring for /welcome/ and alert on 5xx rates, failed jobs, certificate expiry and low disk space.

## 13. Promote the approved release and go live

Record the tested commit with git rev-parse HEAD in the staging release directory. Check git status and ensure the application uses reviewed code. Use separate production credentials. Never add .venv, media, staging_checks.py, staticfiles or secrets to Git.

On a clean production VPS repeat steps 2–4. After cloning, replace the staging checkout command with git checkout --detach followed by the approved full SHA. Repeat step 5 using the same architecture, OS and Python minor version. Compare the output of .venv/bin/python -m pip freeze to the staging freeze before release. Review and retest any differences.

Repeat steps 6–12 with new secrets, skipping the staging test database and drills. If transferring data, pause source writes and import the final consistent copy before migration. Configure backups from step 14. Confirm DNS, TLS and administrator access. Change the cloud firewall to allow public TCP 443 only when ready. Keep SSH restricted and databases private. Test from a mobile network, watch logs and keep the old system read-only during the rollback window.


## 14. Automate encrypted backups and rehearse recovery

Use a separate private S3 bucket, or replace the repository with a compatible storage service. Block public access, enable versioning and limit the backup identity to the dedicated bucket. Use separate prefixes and credentials for staging and production. Preserve a recovery copy of the repository password in an independent password manager. Losing it makes the backups unreadable. See [Restic repositories](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html).

Run once. Replace the sample region, bucket and keys in the file. Use a dedicated restricted identity. Keep the repository password outside the backup source.
```bash
sudo apt install -y restic
sudo install -d -m 700 /etc/panchayat-backup
sudo bash -c 'umask 077; openssl rand -hex 32 > /etc/panchayat-backup/password'
sudo install -m 600 /dev/null /etc/panchayat-backup/env
sudoedit /etc/panchayat-backup/env
```
```dotenv
RESTIC_REPOSITORY=s3:s3.ap-south-1.amazonaws.com/your-private-bucket/panchayat-prod
RESTIC_PASSWORD_FILE=/etc/panchayat-backup/password
AWS_ACCESS_KEY_ID=REPLACE_BACKUP_ID
AWS_SECRET_ACCESS_KEY=REPLACE_BACKUP_SECRET
```
Create a root-only helper. Only root should be able to edit the file it sources. Initialise once for a new repository. On a replacement server restore the saved password and credentials instead of creating new ones.
```bash
sudo tee /usr/local/sbin/pbackup-store >/dev/null <<'SH'
#!/bin/bash
set -eua
source /etc/panchayat-backup/env
exec /usr/bin/restic "$@"
SH
sudo chmod 700 /usr/local/sbin/pbackup-store
sudo /usr/local/sbin/pbackup-store init
```
This daily job dumps the MySQL schema and data, saves the release ID and copies private media and configuration to encrypted storage. A live InnoDB dump is consistent within MySQL. For a matching database and file snapshot, also run it during a write pause before releases. Avoid schema changes while dumping.
```bash
sudo tee /usr/local/sbin/panchayat-backup >/dev/null <<'SH'
#!/bin/bash
set -euo pipefail
umask 077
cd /var/backups/panchayat
exec 9>/run/panchayat-backup.lock
flock -n 9
mysqldump --single-transaction --no-tablespaces --set-gtid-purged=OFF \
  --default-character-set=utf8mb4 panchayat | gzip > database.sql.gz.tmp
gzip -t database.sql.gz.tmp
mv database.sql.gz.tmp database.sql.gz
readlink -f /srv/panchayat/current > release.txt
git -c safe.directory="$(cat release.txt)" -C "$(cat release.txt)" rev-parse HEAD >> release.txt
/usr/local/sbin/pbackup-store backup /var/backups/panchayat /srv/panchayat/media \
  /etc/panchayat /etc/nginx/sites-available/panchayat /etc/systemd/system/panchayat.service \
  /usr/local/bin/pmanage /usr/local/sbin/panchayat-backup
SH
sudo chmod 700 /usr/local/sbin/panchayat-backup
sudo /usr/local/sbin/panchayat-backup
sudo /usr/local/sbin/pbackup-store snapshots
sudo /usr/local/sbin/pbackup-store check
```
Confirm the snapshot is listed. Schedule the backup at 02:15 server time. Confirm the server time zone with timedatectl. Configure monitoring to alert if the service fails or the latest successful snapshot is older than 26 hours. Choose retention according to your society's recovery needs and storage budget. Review the dry run before applying any deletion policy.
```bash
sudo tee /etc/systemd/system/panchayat-backup.service >/dev/null <<'UNIT'
[Unit]
Description=Back up Panchayat
After=mysql.service network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/panchayat-backup
UNIT
sudo tee /etc/systemd/system/panchayat-backup.timer >/dev/null <<'UNIT'
[Unit]
Description=Daily Panchayat backup
[Timer]
OnCalendar=*-*-* 02:15:00
Persistent=true
[Install]
WantedBy=timers.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now panchayat-backup.timer
sudo systemctl list-timers panchayat-backup.timer
sudo /usr/local/sbin/pbackup-store forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --dry-run
```
**Restore rehearsal.** Perform on a separate restricted recovery host with sufficient disk, the helper, credentials and repository password. Use a new empty directory and database each time. Do not overwrite production. Replace latest with the intended snapshot ID for a rollback. See [Restic restore guidance](https://restic.readthedocs.io/en/stable/050_restore.html).
```bash
sudo install -d -m 700 /var/restore-panchayat
sudo /usr/local/sbin/pbackup-store restore latest --target /var/restore-panchayat
sudo cat /var/restore-panchayat/var/backups/panchayat/release.txt
sudo mysql -e 'CREATE DATABASE panchayat_restore CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;'
sudo bash -o pipefail -c 'gzip -dc /var/restore-panchayat/var/backups/panchayat/database.sql.gz | mysql panchayat_restore'
sudo mysql panchayat_restore -e 'SELECT COUNT(*) FROM users; SELECT COUNT(*) FROM societies;'
sudo du -sh /var/restore-panchayat/srv/panchayat/media
```
Build the recorded commit on that host. Grant the recovery app user access to panchayat_restore, set DB_NAME accordingly, restore media to the empty private media directory and correct ownership per step 6. Keep email and external integrations isolated. Reapply the appropriate settings, run migration checks, confirm record counts, sign in and open sample PDFs. Record the elapsed recovery time and latest recovered transaction. Protect restored files as carefully as production data.

## 15. Deploy later updates and roll back

Keep r1 intact. Prepare a new release directory with its own virtual environment. The example assumes current points to r1. Substitute your reviewed full Git SHA. First test the exact release in staging and check whether migrations allow a code-only rollback.
```bash
cd /srv/panchayat/releases
git clone https://github.com/Vikash97600/Panchayat-housing-society.git r2
cd r2
git checkout --detach REPLACE_APPROVED_COMMIT
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
pmanage r2 check --deploy
pmanage r2 migrate --plan
sudo install -d -o panchayat -g panchayat -m 755 "$PWD/staticfiles"
pmanage r2 collectstatic --noinput
sudo chmod -R a+rX "$PWD/staticfiles"
readlink -f /srv/panchayat/current
```
Schedule downtime and notify users. Block new requests and pause writes. The following stops the app, so visitors will see an unavailable page unless a maintenance page is configured. Confirm a successful backup and save the snapshot ID before applying migrations. Stop on any error.
```bash
sudo systemctl stop panchayat
sudo /usr/local/sbin/panchayat-backup
sudo /usr/local/sbin/pbackup-store snapshots
```
After backup verification run the deployment. Repeat step 12 and reopen traffic only after smoke tests pass.
```bash
pmanage r2 migrate --noinput
pmanage r2 migrate --check
sudo ln -s /srv/panchayat/releases/r2 /srv/panchayat/next
sudo mv -Tf /srv/panchayat/next /srv/panchayat/current
sudo systemctl start panchayat
sudo systemctl status panchayat --no-pager
```
If the new release fails and the database is compatible with r1, switch back. Verify that r1 still exists and is the intended prior release first.
```bash
sudo systemctl stop panchayat
sudo ln -s /srv/panchayat/releases/r1 /srv/panchayat/previous
sudo mv -Tf /srv/panchayat/previous /srv/panchayat/current
sudo systemctl start panchayat
sudo journalctl -u panchayat -n 40 --no-pager
```
If migrations are incompatible, keep writes paused. Preserve the failed state, restore the pre-release snapshot and matching media to a separate recovery environment as in step 14, validate the old release there and reconcile any newer transactions before switching traffic. A symlink rollback alone cannot reverse database changes. After editing app.env or panchayat/settings.py restart panchayat. After editing a systemd unit run daemon-reload and restart it. For Nginx use nginx -t before reload.

## 16. Troubleshooting checklist

- **502 Bad Gateway** — Check systemctl status panchayat and journalctl -u panchayat. Repeat the direct loopback test in step 9 before changing Nginx.
- **400 or redirect loop** — Compare ALLOWED_HOSTS, DNS and server_name. Confirm Nginx overwrites X-Forwarded-Proto with https. Avoid wildcard hosts.
- **Missing CSS or images** — Check the current symlink, collectstatic output and www-data read permissions. Inspect browser requests and CDN availability.
- **MySQL access denied** — Test mysql -u panchayat -p -h localhost panchayat. Confirm the socket, account host, password and grants. Check import errors for mysqlclient.
- **Chat falls back to polling** — Inspect the 101 handshake, authentication, room access, Redis PONG and upgrade headers. Do not paste full WebSocket URLs into tickets.
- **413 upload error** — Compare the Nginx request limit, Django's 10 MB request settings and actual encoded payload size. Base64 adds overhead.
- **Recovery unavailable or no mail** — Check host, sender, relay credentials, TLS mode, outbound port, active approval and cooldown. Restart the app after edits. Avoid logging reset codes.
- **Invoice or bylaw PDF missing** — Check MEDIA_ROOT, filesystem ownership, migrated media, ReportLab and WeasyPrint. Confirm the user has permission through the API.
- **AI errors** — Check the appropriate provider, model availability, quota and PDF text extraction. Keep keys and private document text out of support requests.
- **Disk or backup issues** — Check df -h, systemctl status panchayat-backup.service and the most recent encrypted snapshot. A successful timer alone does not prove recoverability.
