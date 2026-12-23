# Finds or creates the Python environment, then runs the given command in the project folder.  Used by the .bat files (through WSL) and on Linux.
set -e
cd "$(dirname "$0")/.."
if [ -z "$LEAKTRACE_VENV" ] && [ -f .venv/leaktrace.sh ]; then
  source .venv/leaktrace.sh
  export LEAKTRACE_VENV="${LEAKTRACE_VENV:-$PWD/.venv/linux/env}"      # leaktrace.sh may point at a faster copy
fi
if [ -n "$LEAKTRACE_VENV" ]; then V="$LEAKTRACE_VENV"; elif [ -x "$HOME/leaktrace/.venv/bin/python" ]; then V="$HOME/leaktrace/.venv"; else V="$HOME/.leaktrace-venv"; fi
missing=""; command -v tesseract >/dev/null || missing="tesseract-ocr"
tesseract --list-langs 2>/dev/null | grep -qx hin || missing="$missing tesseract-ocr-hin"
fc-list | grep -q "Liberation Serif" || missing="$missing fonts-liberation"; fc-list | grep -q "FreeSerif" || missing="$missing fonts-freefont-ttf"
ldconfig -p | grep -q libpangoft2 || missing="$missing libpangoft2-1.0-0 libpango-1.0-0"
if [ -n "$missing" ]; then echo "Some system packages are missing. In Ubuntu, run:"; echo "  sudo apt install python3-venv $missing"; exit 1; fi
if [ ! -x "$V/bin/python" ]; then echo "First start: setting up Python packages (a few minutes)..."; python3 -m venv "$V"; "$V/bin/pip" install -q -r requirements.txt; fi
export PYTHONPATH=. PATH="$V/bin:$PATH"
exec "$@"
