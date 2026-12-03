.PHONY: setup seed train dev-backend dev-frontend test lint docker-up docker-down

setup:
	cd backend && pip install -r requirements.txt
	cd frontend && npm install

train:
	python ml/train.py

seed:
	python scripts/seed.py

dev-backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev -- --host 0.0.0.0 --port 5173

test:
	cd backend && pytest -v
	cd frontend && npm run test

lint:
	cd backend && ruff check .
	cd frontend && npm run lint

docker-up:
	docker compose up --build

docker-down:
	docker compose down
