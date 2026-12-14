#!/usr/bin/env bash
# A local Redis that behaves like an S3M streaming cluster: the user may run ONLY stream commands
# (X*) and PING. Use it to rehearse the lessons offline, before touching the real service.
#
#   scripts/local_redis.sh start     # starts it on 127.0.0.1:6390, writes .local/valkey-local.json
#   scripts/local_redis.sh stop
#   scripts/local_redis.sh status
#
# Then, in every terminal:
#   export S3M_CONFIG_DIR="$PWD/.local"     # so  --cluster local  finds .local/valkey-local.json
#   export STREAM_CLUSTER=local
#
# Needs redis-server (macOS: brew install redis;  Debian/Ubuntu: apt install redis-server).
# The password below protects nothing: the server only listens on 127.0.0.1.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DIR="$ROOT/.local"
PORT=${LOCAL_REDIS_PORT:-6390}
PIDFILE="$DIR/redis.pid"
case "${1:-}" in
  start)
    command -v redis-server >/dev/null || { echo "redis-server not found (brew install redis)" >&2; exit 1; }
    mkdir -p "$DIR"
    [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null && { echo "already running (pid $(cat "$PIDFILE"))"; exit 0; }
    cat > "$DIR/users.acl" <<ACL
user default off
user tutorial on >tutorialpass ~* &* -@all +@stream +ping +auth +hello +client|setinfo +client|setname
ACL
    redis-server --port "$PORT" --bind 127.0.0.1 --save "" --appendonly no --aclfile "$DIR/users.acl" \
      --daemonize yes --pidfile "$PIDFILE" --logfile "$DIR/redis.log" --dir "$DIR" >/dev/null
    (umask 077; printf '{"url": "redis://tutorial:tutorialpass@127.0.0.1:%s", "username": "tutorial"}\n' "$PORT" > "$DIR/valkey-local.json")
    sleep 0.5
    echo "local Redis (stream commands only) on 127.0.0.1:$PORT; credentials in .local/valkey-local.json"
    echo "  export S3M_CONFIG_DIR=\"$DIR\"; export STREAM_CLUSTER=local"
    ;;
  stop)
    [ -f "$PIDFILE" ] && kill "$(cat "$PIDFILE")" && echo stopped || echo "not running"
    ;;
  status)
    [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null && echo "running (pid $(cat "$PIDFILE")) on port $PORT" || echo "not running"
    ;;
  *) echo "usage: scripts/local_redis.sh start|stop|status" >&2; exit 1 ;;
esac
