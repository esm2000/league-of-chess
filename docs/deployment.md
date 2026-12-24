# Deployment

How League of Chess runs on a single server with Docker Compose.

## What runs

| Service | Image | Reachable from outside | Purpose |
|---|---|---|---|
| `caddy` | built from `frontend/` | yes: ports 80 and 443 | Serves the React build and proxies `/api/*` to the backend. Gets HTTPS certificates automatically once a domain is set. |
| `backend` | built from `backend/` | no | FastAPI app and the CPU player. |
| `mongo` | `mongo:7` | no | Database, with a username and password. |

`docker-compose.yml` is the production stack. `docker-compose.dev.yml` is for local
development only (MongoDB without a password, bound to `127.0.0.1`).

Two more services, `test` and `mongo-test`, exist only for the test run during a
deploy. They are not started by `docker compose up`.

## Deploying: `scripts/deploy.sh`

Always deploy with the script, not with a bare `docker compose up`:

```bash
./scripts/deploy.sh          # build the images on the server, test, then start
./scripts/deploy.sh pull     # pull prebuilt images from the registry, test, then start
```

It does three things in order:

1. Gets the images (builds them, or pulls them with `pull`).
2. Runs the backend tests on the server, against a throwaway in-memory database, and
   prints the results. The real database and the running site are not touched.
3. Only if every test passed, starts or replaces the services.

If a test fails, the script stops with `Tests FAILED: nothing was deployed` and whatever
was running keeps running. The test run takes a few minutes on a 1 vCPU server.

To do the same from your own machine in one step, without logging in to the server:

```bash
./scripts/redeploy-prod.sh
```

It connects over SSH (using `PROD_SSH` from your local `.env`), switches the server to
the latest `main`, and runs `./scripts/deploy.sh` there.

Why a script and not a test step inside `docker compose up`: when Compose itself waits
on a test container, it has already removed the old backend by the time the tests
fail, so a failed test means an outage.

## Firewall first

Docker publishes container ports by writing its own firewall rules, which **bypass
`ufw`**. Use the hosting provider's firewall (for DigitalOcean: Networking, Firewalls)
and attach it to the server:

| Inbound rule | Port | Source |
|---|---|---|
| SSH | 22 | your IP if it is stable, otherwise all |
| HTTP | 80 | all |
| HTTPS | 443 (TCP and UDP) | all |

Everything else stays closed. Check from your own machine, not from the server:

```bash
nc -vz -w 3 <server-ip> 27017   # must fail (timeout or refused)
nc -vz -w 3 <server-ip> 8080    # must fail
nc -vz -w 3 <server-ip> 80      # must succeed once the stack is up
```

## First deploy

On the server, in the cloned repository:

```bash
cd ~/league-of-chess
git checkout main
git pull

cp .env.example .env
nano .env
```

In `.env`, set `MONGO_ROOT_PASSWORD` to a long random value made of letters and digits
(it is placed inside a connection URI, so avoid symbols). This prints one:

```bash
openssl rand -hex 24
```

Lock the file down, then start the stack:

```bash
chmod 600 .env
./scripts/deploy.sh
```

The script ends by listing the services: all three should show `running` (mongo
`healthy`). Open `http://<server-ip>`.

The first build takes a few minutes, then the tests take a few more. After the deploy
workflow below is set up, the server pulls prebuilt images and no longer builds
anything itself.

### If MongoDB was started before with different or no credentials

The username and password are only applied when the database volume is empty. A
volume created earlier (for example by an older compose file without a password) has
no users, so the backend cannot log in. If the data is disposable, wipe it:

```bash
docker compose down -v      # deletes the database volume
./scripts/deploy.sh
```

## Day-to-day commands

```bash
docker compose ps                      # what is running
docker compose logs -f backend         # follow backend logs (Ctrl+C to stop following)
docker compose logs --tail 50 caddy    # recent proxy logs
docker compose restart backend         # restart one service
docker compose down                    # stop everything, keep the data
```

Open a MongoDB shell (the credentials are read inside the container):

```bash
docker compose exec mongo sh -c 'mongosh -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin game_db'
```

## Automatic deploys (GitHub Actions)

`.github/workflows/deploy.yml` runs the tests on every pull request. On a push to
`main` it also builds both images, pushes them to GitHub Container Registry (GHCR),
and, if enabled, connects to the server and runs `./scripts/deploy.sh pull`, so the
tests run once in GitHub Actions and once more on the server before the restart.

One-time setup:

1. **Create a deploy key** on your own machine (not the server). It has no passphrase
   because a workflow cannot type one:

   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/league_of_chess_deploy -N "" -C "github-actions-deploy"
   ```

2. **Allow that key on the server:**

   ```bash
   ssh-copy-id -i ~/.ssh/league_of_chess_deploy.pub <user>@<server-ip>
   ```

3. **Record the server's host key**, so the workflow only ever connects to the real
   server:

   ```bash
   ssh-keyscan -t ed25519 <server-ip>
   ```

4. **Add repository secrets** (GitHub: Settings, Secrets and variables, Actions,
   Secrets):

   | Secret | Value |
   |---|---|
   | `DEPLOY_HOST` | the server's IP or domain |
   | `DEPLOY_USER` | the SSH user |
   | `DEPLOY_SSH_KEY` | the full contents of `~/.ssh/league_of_chess_deploy` (the private key) |
   | `DEPLOY_KNOWN_HOSTS` | the line printed by `ssh-keyscan` |

5. **Turn deploys on** (same page, Variables tab): add `DEPLOY_ENABLED` with the value
   `true`. Until this exists the workflow only tests and builds. If the repository is
   not at `~/league-of-chess` on the server, also add `DEPLOY_PATH`.

The SSH user must be able to run `docker` without `sudo` (be in the `docker` group).

To roll back, set `IMAGE_TAG=<commit sha>` in the server's `.env` and run
`./scripts/deploy.sh pull`. Every build is also tagged with its
commit SHA.

## Backups

`scripts/backup-mongo.sh` writes a compressed dump of `game_db` to
`~/backups/league-of-chess` and deletes local dumps older than 7 days. If
`BACKUP_REMOTE` is set in `.env` it also copies each dump off the server with
[rclone](https://rclone.org), which works with DigitalOcean Spaces, Backblaze B2 and S3.

Try it once by hand:

```bash
cd ~/league-of-chess
./scripts/backup-mongo.sh
ls -lh ~/backups/league-of-chess
```

Off-server copies (a backup that lives only on the server is lost with the server):

```bash
sudo apt install rclone
rclone config            # create a remote, for example named "spaces"
```

Then add `BACKUP_REMOTE=spaces:<bucket>/league-of-chess` to `.env`.

Run it every night at 03:15 server time:

```bash
mkdir -p ~/backups/league-of-chess
crontab -e
```

and add this line:

```
15 3 * * * cd $HOME/league-of-chess && ./scripts/backup-mongo.sh >> $HOME/backups/league-of-chess/backup.log 2>&1
```

Restore a dump (this replaces the current games):

```bash
docker compose exec -T mongo sh -c 'mongorestore -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --drop --archive --gzip' < ~/backups/league-of-chess/<file>.archive.gz
```

## Looking into production bug reports

The database is not reachable from outside the server, on purpose. To inspect it, copy
it to your own machine:

```bash
./scripts/pull-prod-data.sh
```

Run this on your own machine, not the server. It needs `PROD_SSH=<user>@<server-ip>` in
your local `.env`, an SSH key that can log in, and a local MongoDB on port 27017. It
dumps `game_db` on the server (the password is read inside the server's container and
never leaves it) and loads the dump into a local database called `prod_copy`, replacing
the previous copy. Nothing on the server is changed.

## Adding a domain

1. Buy a domain and add two `A` records pointing at the server's IP: one for `@` and
   one for `www`.
2. Wait until `dig +short <domain>` prints the server's IP.
3. In the server's `.env`, set `SITE_ADDRESS=<domain>, www.<domain>`.
4. Apply it: `docker compose up -d` (a setting change, not a new version, so no test run is needed).

Caddy then requests certificates and redirects HTTP to HTTPS on its own. Ports 80 and
443 must both be open in the firewall for that to work.
