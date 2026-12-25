#!/bin/sh
set -eu
mkdir -p /tracking
chown -R 65532:65532 /tracking
exec su-exec 65532:65532 "$@"
