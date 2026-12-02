.PHONY: install backend frontend repro test-backend

install:
	cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
	cd frontend && npm ci

backend:
	cd backend && ./run.sh

frontend:
	cd frontend && npm run dev

repro:
	cd backend && .venv/bin/python scripts/reproduce_opinion_review.py

test-backend:
	cd backend && .venv/bin/python -m pytest tests/ -q
