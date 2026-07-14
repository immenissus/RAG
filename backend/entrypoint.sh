#!/bin/sh
# Fix volume permissions then start the app
chown appuser:appuser /data/pdfs 2>/dev/null || true
exec gosu appuser uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
