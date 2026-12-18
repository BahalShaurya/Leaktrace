# Creates the default account on the first start, then runs the app on http://localhost:8000
set -e
python -m api.auth default      # creates admin / 1234 only when there is no account yet
echo; echo "LeakTrace is starting on http://localhost:8000 - keep this window open. Press Ctrl+C to stop."
exec python -m uvicorn api.main:app --port 8000 --log-level warning
