#!/bin/bash
# Script to generate Software Bill of Materials (SBOM) for SESTRAV
# Target: docs/sbom.json and docs/DEPENDENCY_LICENSES.md

set -e

DOCS_DIR="$(dirname "$0")/../docs"
mkdir -p "$DOCS_DIR"

echo "Generating Software Bill of Materials (SBOM)..."

# Option 1: Use syft if available
if command -v syft &> /dev/null; then
    echo "Found syft. Generating SBOM in SPDX format..."
    syft dir:. -o spdx-json="$DOCS_DIR/sbom.json"
    echo "SPDX SBOM saved to $DOCS_DIR/sbom.json"
else
    # Lists the environment of the `python` on PATH: install environments/requirements.lock
    # into it first, or take the `python-sbom` artifact of the security workflow instead.
    echo "syft not found. Listing the installed packages with tools/write_sbom.py..."
    python "$(dirname "$0")/../tools/write_sbom.py" \
        --json "$DOCS_DIR/sbom.json" --markdown "$DOCS_DIR/DEPENDENCY_LICENSES.md"
fi

echo "SBOM generation run complete."
