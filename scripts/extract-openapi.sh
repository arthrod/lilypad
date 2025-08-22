#!/bin/bash
set -e

echo "Starting development server..."
bun run dev &
SERVER_PID=$!

echo "Waiting for server to be ready..."
for i in {1..30}; do
  if curl -s http://localhost:3000/health > /dev/null 2>&1; then
    echo "Server is ready!"
    break
  fi
  if [ $i -eq 30 ]; then
    echo "Server failed to start after 30 seconds"
    kill $SERVER_PID 2>/dev/null || true
    exit 1
  fi
  sleep 1
done

echo "Extracting OpenAPI specification..."
curl -s http://localhost:3000/openapi.json | npx prettier --parser json > sdks/fern/openapi.json

echo "Stopping server..."
kill $SERVER_PID 2>/dev/null || true

echo "OpenAPI extraction complete!"