#!/bin/sh
set -eu
exec python -m bodywise_agent.pipelines.import_data "$@"
