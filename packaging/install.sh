#!/usr/bin/env bash
# DOVIA user-level installer for Linux/macOS (no root required).
# Installs the app into a private venv + launcher; user data (~/.dovia) is NEVER
# deleted on upgrade/uninstall unless --purge-data is explicitly passed.
# Launcher directory is added to the user's shell PATH automatically so `dovia`
# works directly in a new terminal.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WHEEL=""
PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}/dovia"
BIN_DIR="${HOME}/.local/bin"
UNINSTALL=0
PURGE=0
YES=0
LAUNCHER_MARK="# DOVIA_LAUNCHER"
PATH_BLOCK_BEGIN="# >>> DOVIA PATH >>>"
PATH_BLOCK_END="# <<< DOVIA PATH <<<"

usage() {
  cat <<'EOF'
Usage: packaging/install.sh [options]
  --wheel PATH      Install wheel (default: newest dist/dovia-*.whl or project source)
  --prefix DIR      App install dir (default: $XDG_DATA_HOME/dovia or ~/.local/share/dovia)
  --bin-dir DIR     Launcher dir (default: ~/.local/bin); otomatis ditambahkan ke PATH
  --uninstall       Remove app + launcher + PATH block (keeps user data unless --purge-data)
  --purge-data      With --uninstall: also delete DOVIA data dir (asks unless --yes)
  --yes             Non-interactive confirmation for --purge-data
  -h, --help        Show this help
EOF
}

path_contains_dir() {
  case ":$PATH:" in
    *":$1:"*) return 0 ;;
    *) return 1 ;;
  esac
}

escape_single_quoted() {
  local s="$1" escaped
  escaped="${s//\'/\'\\\'\'}"
  printf "'%s'" "$escaped"
}

path_block_lines() {
  local dir="$1" file="$2" q
  q="$(escape_single_quoted "$dir")"
  if [[ "$file" == *"/.config/fish/config.fish" ]]; then
    cat <<EOF
$PATH_BLOCK_BEGIN
if not contains -- $q \$PATH
    set -gx PATH $q \$PATH
end
$PATH_BLOCK_END
EOF
    return 0
  fi
  cat <<EOF
$PATH_BLOCK_BEGIN
case ":\$PATH:" in
  *:$q:*) ;;
  *) PATH=$q:"\$PATH"; export PATH ;;
esac
$PATH_BLOCK_END
EOF
}

upsert_path_block() {
  local file="$1" dir="$2" tmp
  touch "$file"
  if [[ -s "$file" && ! -e "$file.dovia.bak" ]]; then
    cp -p "$file" "$file.dovia.bak"
  fi
  tmp="$(mktemp "${TMPDIR:-/tmp}/dovia-rc.XXXXXX")"
  awk -v b="$PATH_BLOCK_BEGIN" -v e="$PATH_BLOCK_END" '
    $0 == b { skip = 1; next }
    skip && $0 == e { skip = 0; next }
    !skip { print }
  ' "$file" > "$tmp"
  path_block_lines "$dir" "$file" >> "$tmp"
  cat "$tmp" > "$file"
  rm -f "$tmp"
}

remove_path_block() {
  local file="$1" tmp
  [[ -f "$file" ]] || return 0
  grep -Fq "$PATH_BLOCK_BEGIN" "$file" || return 0
  tmp="$(mktemp "${TMPDIR:-/tmp}/dovia-rc.XXXXXX")"
  awk -v b="$PATH_BLOCK_BEGIN" -v e="$PATH_BLOCK_END" '
    $0 == b { skip = 1; next }
    skip && $0 == e { skip = 0; next }
    !skip { print }
  ' "$file" > "$tmp"
  cat "$tmp" > "$file"
  rm -f "$tmp"
}

choose_rc_files() {
  RC_FILES=()
  local shell_name="${SHELL:-}"
  shell_name="${shell_name##*/}"
  case "$shell_name" in
    zsh)
      RC_FILES+=("$HOME/.zshrc")
      if [[ -f "$HOME/.zprofile" ]]; then RC_FILES+=("$HOME/.zprofile"); fi
      ;;
    bash)
      RC_FILES+=("$HOME/.bashrc" "$HOME/.profile")
      if [[ -f "$HOME/.bash_profile" ]]; then RC_FILES+=("$HOME/.bash_profile"); fi
      ;;
    sh|dash|ksh|ash)
      RC_FILES+=("$HOME/.profile")
      ;;
    fish)
      RC_FILES+=("$HOME/.config/fish/config.fish")
      ;;
    *)
      RC_FILES+=("$HOME/.profile")
      if [[ -f "$HOME/.bashrc" ]]; then RC_FILES+=("$HOME/.bashrc"); fi
      if [[ -f "$HOME/.zshrc" ]]; then RC_FILES+=("$HOME/.zshrc"); fi
      ;;
  esac
}

# Internal test seam: allow tests to source PATH helpers without installing.
if [[ "${DOVIA_INSTALLER_LIB_ONLY:-0}" == "1" ]]; then
  return 0 2>/dev/null || exit 0
fi

while [[ $# -gt 0 ]]; do
  case "$1" in
    --wheel) WHEEL="$2"; shift 2 ;;
    --prefix) PREFIX="$2"; shift 2 ;;
    --bin-dir) BIN_DIR="$2"; shift 2 ;;
    --uninstall) UNINSTALL=1; shift ;;
    --purge-data) PURGE=1; shift ;;
    --yes) YES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opsi tidak dikenal: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ -d "$BIN_DIR" ]]; then
  BIN_DIR="$(cd "$BIN_DIR" && pwd)"
fi
DATA_DIR="${DOVIA_DATA_DIR:-$HOME/.dovia}"

if [[ "$UNINSTALL" == "1" ]]; then
  launcher="$BIN_DIR/dovia"
  if [[ -f "$launcher" ]] && grep -q "$LAUNCHER_MARK" "$launcher"; then
    rm -f "$launcher"
    echo "Launcher dihapus: $launcher"
  elif [[ -f "$launcher" ]]; then
    echo "Melewati $launcher (bukan launcher DOVIA)."
  fi
  for rc in "$HOME/.profile" "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.zshrc" "$HOME/.zprofile" "$HOME/.config/fish/config.fish"; do
    if [[ -f "$rc" ]] && grep -Fq "$PATH_BLOCK_BEGIN" "$rc"; then
      remove_path_block "$rc"
      echo "Blok PATH dihapus: $rc"
    fi
  done
  if [[ -d "$PREFIX" ]]; then
    rm -rf "$PREFIX"
    echo "Aplikasi dihapus: $PREFIX"
  else
    echo "Direktori aplikasi tidak ditemukan: $PREFIX"
  fi
  if [[ "$PURGE" == "1" ]]; then
    if [[ "$YES" != "1" ]]; then
      read -r -p "Hapus permanen data pengguna di $DATA_DIR? [y/N] " answer
      [[ "$answer" =~ ^[Yy]$ ]] || { echo "Data pengguna dipertahankan."; exit 0; }
    fi
    rm -rf "$DATA_DIR"
    echo "Data pengguna dihapus: $DATA_DIR"
  else
    echo "Data pengguna dipertahankan: $DATA_DIR (gunakan --purge-data untuk menghapus)."
  fi
  exit 0
fi

PYTHON_BIN="${PYTHON:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3.11+ diperlukan (python3 tidak ditemukan)." >&2
  exit 1
fi
"$PYTHON_BIN" - <<'PY' || { echo "Python >= 3.11 diperlukan." >&2; exit 1; }
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY

TARGET=""
if [[ -n "$WHEEL" ]]; then
  TARGET="$(cd "$(dirname "$WHEEL")" && pwd)/$(basename "$WHEEL")"
  [[ -f "$TARGET" ]] || { echo "Wheel tidak ditemukan: $WHEEL" >&2; exit 1; }
else
  shopt -s nullglob
  wheels=("$ROOT"/dist/dovia-*.whl)
  shopt -u nullglob
  if [[ ${#wheels[@]} -gt 0 ]]; then
    TARGET="$(printf '%s\n' "${wheels[@]}" | sort -V | tail -n 1)"
  else
    TARGET="$ROOT"
  fi
fi

mkdir -p "$PREFIX" "$BIN_DIR"
BIN_DIR="$(cd "$BIN_DIR" && pwd)"
if [[ ! -x "$PREFIX/venv/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$PREFIX/venv"
fi
"$PREFIX/venv/bin/python" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
"$PREFIX/venv/bin/python" -m pip install --quiet --upgrade "$TARGET"
# Reinstall the application payload even when the wheel version is unchanged
# (repair/reinstall must refresh bundled frontend and migrations).
"$PREFIX/venv/bin/python" -m pip install --quiet --force-reinstall --no-deps "$TARGET"

launcher="$BIN_DIR/dovia"
if [[ -f "$launcher" ]] && ! grep -q "$LAUNCHER_MARK" "$launcher"; then
  echo "Menolak menimpa launcher non-DOVIA: $launcher" >&2
  exit 1
fi
cat > "$launcher" <<EOF
#!/usr/bin/env bash
$LAUNCHER_MARK
exec "$PREFIX/venv/bin/dovia" "\$@"
EOF
chmod +x "$launcher"

PATH_CONFIGURED=0
PATH_UPDATED_FILES=()
if path_contains_dir "$BIN_DIR"; then
  PATH_CONFIGURED=1
else
  choose_rc_files
  for rc in "${RC_FILES[@]}"; do
    mkdir -p "$(dirname "$rc")"
    upsert_path_block "$rc" "$BIN_DIR"
    PATH_UPDATED_FILES+=("$rc")
  done
fi

echo "DOVIA terpasang."
echo "  App      : $PREFIX"
echo "  Launcher : $launcher"
echo "  Data     : $DATA_DIR (tidak diubah oleh installer)"
if [[ "$PATH_CONFIGURED" == "1" ]]; then
  echo "  PATH     : $BIN_DIR sudah ada di PATH"
  echo "Jalankan : dovia doctor && dovia start"
else
  echo "  PATH     : $BIN_DIR ditambahkan ke ${PATH_UPDATED_FILES[*]}"
  echo "Langkah  : buka terminal baru, atau jalankan: source ${PATH_UPDATED_FILES[0]}"
  echo "Jalankan : dovia doctor && dovia start"
fi
