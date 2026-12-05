#!/bin/bash
# Oracle: apply the reference implementation.
set -e
cd /app
git apply --whitespace=nowarn /solution/solution.patch
