#!/usr/bin/env bash
# Updates the game server on the VPS to one commit of main. Run by .github/workflows/deploy-server.yml
# on a GitHub runner (needs bash, ssh, curl and node there); DEPLOY.md, "Automatic server updates".
#
#   bash deploy/ci-deploy.sh <full commit sha>
#
# Environment: DEPLOY_HOST, DEPLOY_USER, DEPLOY_SSH_KEY, DEPLOY_KNOWN_HOSTS (repository secrets) and
# HEALTH_URL (the server's /health address).
#
# Order: build the new image while the old server keeps running, wait for matches to end, restart,
# check that /health reports the new commit. Nothing on the server needs sudo.
set -euo pipefail

BUSY_CHECKS=20      # times to wait while rooms are open ...
BUSY_PAUSE=30       # ... this many seconds apart: 10 minutes in all
VERIFY_SECONDS="${VERIFY_SECONDS:-180}" # how long the new server gets to report the new commit
VERIFY_PAUSE=5

error() { echo "::error::$*"; }
notice() { echo "::notice::$*"; }
warning() { echo "::warning::$*"; }

sha="${1:-}"
if ! [[ "$sha" =~ ^[0-9a-f]{40}$ ]]; then
    error "Expected a full 40-character commit SHA, got '$sha'."
    exit 1
fi

# ---- settings -----------------------------------------------------------------------------------------

missing=0
for name in DEPLOY_HOST DEPLOY_USER DEPLOY_SSH_KEY DEPLOY_KNOWN_HOSTS; do
    if [ -z "${!name:-}" ]; then
        error "Secret $name is not set. Add it on GitHub under Settings > Secrets and variables > Actions > Secrets > New repository secret (DEPLOY.md, 'Automatic server updates')."
        missing=1
    fi
done
[ "$missing" -eq 0 ] || exit 1
: "${HEALTH_URL:?HEALTH_URL is not set}"

# ---- ssh ----------------------------------------------------------------------------------------------

ssh_dir=$(mktemp -d)
trap 'rm -rf "$ssh_dir"' EXIT
(
    umask 077
    # Secrets pasted from Windows can carry CR line ends, and ssh refuses a key without a final newline.
    printf '%s\n' "$DEPLOY_SSH_KEY" | tr -d '\r' > "$ssh_dir/key"
    printf '%s\n' "$DEPLOY_KNOWN_HOSTS" | tr -d '\r' > "$ssh_dir/known_hosts"
)
if ! ssh-keygen -y -P '' -f "$ssh_dir/key" > /dev/null 2>&1; then
    error "Secret DEPLOY_SSH_KEY is not a usable private key. Paste the whole file WITHOUT .pub, from the BEGIN line to the END line; the key must have no passphrase."
    exit 1
fi
if ! ssh-keygen -F "$DEPLOY_HOST" -f "$ssh_dir/known_hosts" > /dev/null 2>&1; then
    error "Secret DEPLOY_KNOWN_HOSTS has no line for the address in DEPLOY_HOST. Each line is '<address> ssh-ed25519 <key>', with the address written exactly as in DEPLOY_HOST."
    exit 1
fi

# The server's identity is pinned: only the key in DEPLOY_KNOWN_HOSTS is accepted.
SSH=(ssh
    -i "$ssh_dir/key"
    -o IdentitiesOnly=yes
    -o BatchMode=yes
    -o StrictHostKeyChecking=yes
    -o "UserKnownHostsFile=$ssh_dir/known_hosts"
    -o GlobalKnownHostsFile=/dev/null
    -o ConnectTimeout=20
    -o ServerAliveInterval=30
    -o ServerAliveCountMax=6
    "$DEPLOY_USER@$DEPLOY_HOST")

# ---- /health ------------------------------------------------------------------------------------------

# The server's health answer; fails if the server does not answer.
health() {
    curl -fsS --max-time 10 "$HEALTH_URL" 2> /dev/null
}

# field <json> <name>: prints one field of it; fails if the answer is not JSON.
field() {
    printf '%s' "$1" | node -e '
        const health = JSON.parse(require("fs").readFileSync(0, "utf8"));
        process.stdout.write(String(health[process.argv[1]]));
    ' "$2" 2> /dev/null
}

# Waits while matches are running, for at most BUSY_CHECKS pauses. A server that does not answer is not
# waited for: deploying is how a broken server gets fixed.
wait_for_empty_server() {
    local waited=0 silent=0 body rooms
    while true; do
        if ! body=$(health) || ! rooms=$(field "$body" rooms) || ! [[ "$rooms" =~ ^[0-9]+$ ]]; then
            silent=$((silent + 1))
            if [ "$silent" -ge 3 ]; then
                notice "$HEALTH_URL does not answer with a room count; restarting without waiting."
                return
            fi
            sleep "$VERIFY_PAUSE"
            continue
        fi
        silent=0
        if [ "$rooms" -eq 0 ]; then
            echo "No rooms open."
            return
        fi
        if [ "$waited" -ge "$BUSY_CHECKS" ]; then
            notice "Still $rooms room(s) open after $((BUSY_CHECKS * BUSY_PAUSE / 60)) minutes; deploying anyway. Players in them are disconnected for a few seconds."
            return
        fi
        echo "$rooms room(s) open; checking again in $BUSY_PAUSE s ($((waited + 1))/$BUSY_CHECKS)."
        sleep "$BUSY_PAUSE"
        waited=$((waited + 1))
    done
}

# ---- on the server ------------------------------------------------------------------------------------

# Each remote script is one function called on its last line, so bash has read all of it before any command
# runs: a command that reads standard input cannot swallow the rest. The sha was checked above.

build_image() {
    "${SSH[@]}" "bash -s -- $sha" << 'REMOTE'
set -euo pipefail
main() {
    local sha="$1" before
    # $USER stays literal: GitHub masks secrets in logs, so a printed user name would show as ***.
    local fix="Do the one-time fix in DEPLOY.md, 'Automatic server updates' step 1. On the server: sudo chown -R \$USER:\$USER ~/.docker ; sudo usermod -aG docker \$USER ; then log out and back in."
    if [ -d "$HOME/.docker" ] && [ -n "$(find "$HOME/.docker" ! -user "$(id -un)" -print -quit 2>&1)" ]; then
        echo "::error::Files in ~/.docker belong to another user, so Docker cannot build without sudo. $fix"
        exit 1
    fi
    if ! docker info > /dev/null 2>&1; then
        echo "::error::This user cannot use Docker without sudo (or Docker is not running). $fix"
        exit 1
    fi
    cd "$HOME/stillblade"
    before=$(git rev-parse HEAD)
    git switch main
    GIT_TERMINAL_PROMPT=0 git pull --ff-only
    if [ "$(git rev-parse HEAD)" != "$sha" ]; then
        echo "::error::After git pull the server is at $(git rev-parse HEAD), not $sha. If main received a newer commit just now, its own deploy follows; otherwise check ~/stillblade on the server."
        exit 1
    fi
    # Only the game container is rebuilt and restarted; say so when a change needs more than that.
    if ! git diff --quiet "$before" "$sha" -- deploy/Caddyfile deploy/docker-compose.yml; then
        echo "::warning::deploy/Caddyfile or deploy/docker-compose.yml changed. Settings for Caddy are not applied automatically: on the server, in ~/stillblade/deploy, run: docker compose up -d && docker compose restart caddy"
    fi
    cd deploy
    SB_COMMIT="$sha" docker compose build game < /dev/null
}
main "$@"
REMOTE
}

restart_game() {
    "${SSH[@]}" "bash -s -- $sha" << 'REMOTE'
set -euo pipefail
main() {
    local sha="$1"
    cd "$HOME/stillblade"
    if [ "$(git rev-parse HEAD)" != "$sha" ]; then
        echo "::error::The checkout on the server changed while this deploy was waiting (now $(git rev-parse HEAD)). Not restarting."
        exit 1
    fi
    cd deploy
    # The image is already built, so this only replaces the running container.
    SB_COMMIT="$sha" docker compose up -d --build game < /dev/null
    docker compose ps < /dev/null
}
main "$@"
REMOTE
}

# The repository is public, and so are its Actions logs: players' feedback and error reports stay out.
show_server_log() {
    echo "== docker compose logs --tail 100 game"
    "${SSH[@]}" 'cd "$HOME/stillblade/deploy" && docker compose logs --tail 100 game 2>&1 | sed "/\[report\]/d"' < /dev/null ||
        warning "Could not read the server's log."
}

verify() {
    local end=$((SECONDS + VERIFY_SECONDS)) body commit='' ok=''
    while true; do
        if body=$(health) && commit=$(field "$body" commit) && ok=$(field "$body" ok) &&
            [ "$commit" = "$sha" ] && [ "$ok" = "true" ]; then
            echo "The server is healthy and runs $sha."
            if [ "$(field "$body" persistence)" != "ok" ]; then
                warning "The server reports that it cannot save data (persistence is not 'ok'). See DEPLOY.md, 'The data folder'."
            fi
            return 0
        fi
        [ "$SECONDS" -lt "$end" ] || break
        sleep "$VERIFY_PAUSE"
    done
    error "After $VERIFY_SECONDS s, $HEALTH_URL does not report ok with commit $sha (last seen: commit '${commit:-none}', ok '${ok:-none}')."
    return 1
}

# ---- the deploy ---------------------------------------------------------------------------------------

echo "== Pull $sha and build it (the old server keeps running)"
build_image

echo "== Wait for matches to end"
wait_for_empty_server

echo "== Restart the game server"
if ! restart_game; then
    show_server_log
    exit 1
fi

echo "== Check the new server"
if ! verify; then
    show_server_log
    exit 1
fi

# Every deploy leaves the previous image behind; a small VPS disk fills up without this.
"${SSH[@]}" 'docker image prune -f' < /dev/null || warning "Old Docker images were not cleaned up."
