#!/bin/sh
# Starts a service image the way production does and waits until it is healthy.
# Usage: start_image.sh <image> <port> <health path>
set -eu

image=$1 port=$2 health=$3
name="check-$port"

# Throwaway values with the right shape. Nothing here opens a real service.
fernet_key=$(head -c 32 /dev/urandom | base64 | tr '+/' '-_')
random_key() { head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'; }

docker rm --force "$name" > /dev/null 2>&1 || true
docker run --detach --name "$name" --publish "$port:$port" --memory 512m \
    --env PORT="$port" \
    --env FLASK_CONFIG=production \
    --env SECRET_KEY="$(random_key)" \
    --env JWT_SECRET_KEY="$(random_key)" \
    --env ENCRYPTION_KEY="$fernet_key" \
    --env SUPABASE_URL=https://example.supabase.co \
    --env SUPABASE_SERVICE_KEY=example.service.key \
    --env ML_SERVICE_URL=https://ml.example.com \
    --env ML_API_KEY="$(random_key)" \
    --env CORS_ORIGINS=https://example.com \
    "$image" > /dev/null

attempt=0
until curl --fail --silent --max-time 5 "http://localhost:$port$health"; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 45 ] || [ "$(docker inspect --format '{{.State.Running}}' "$name")" != true ]; then
        echo "The image did not become healthy. Its output:" >&2
        docker logs "$name" >&2
        docker rm --force "$name" > /dev/null
        exit 1
    fi
    sleep 2
done
echo
echo "Healthy after about $((attempt * 2)) seconds"
docker rm --force "$name" > /dev/null
