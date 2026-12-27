#!/usr/bin/env bash
# macOS .pkg builder (run on macOS with PyInstaller + pkgbuild/productbuild).
# Not exercised in Linux CI; documented in docs/release-checklist.md.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VENV="build/macos-venv"
if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet -e ".[dev]" pyinstaller
VERSION="$("$VENV/bin/python" -c 'import dovia; print(dovia.__version__)')"
"$VENV/bin/pyinstaller" packaging/dovia.spec --noconfirm --distpath dist/native --workpath build/pyinstaller
STAGE="$(mktemp -d)"
mkdir -p "$STAGE/usr/local/bin"
cp dist/native/dovia "$STAGE/usr/local/bin/dovia"
chmod +x "$STAGE/usr/local/bin/dovia"
pkgbuild --root "$STAGE" --identifier "local.dovia.cli" --version "$VERSION" \
  --install-location "/" "dist/dovia-${VERSION}-macos.pkg"
echo "Built dist/dovia-${VERSION}-macos.pkg (sign with: productsign --sign 'Developer ID Installer: ...')"
