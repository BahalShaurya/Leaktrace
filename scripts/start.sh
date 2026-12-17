# Asks for an account on the first start, then runs the app on http://localhost:8000
set -e
if [ -z "$(python -m api.auth list)" ]; then
  echo; echo "No account yet. Choose a user name and a password (10+ characters; it stays hidden while you type)."
  while read -r -p "User name: " name; do python -m api.auth add "$name" --role both && break; echo "Please try again."; done
  [ -n "$(python -m api.auth list)" ] || exit 1
fi
echo; echo "LeakTrace is starting on http://localhost:8000 - keep this window open. Press Ctrl+C to stop."
exec python -m uvicorn api.main:app --port 8000 --log-level warning
