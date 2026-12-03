#!/bin/sh
# Link the global skills library into installed agents' discovery directories.
exec python3 -B "$(dirname "$0")/propagate_skills.py" "$@"
