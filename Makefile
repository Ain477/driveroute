# Local quality gates. There is no CI service, so run `make check` before pushing.
.PHONY: check

check:
	.venv/bin/ruff check .
	.venv/bin/mypy fuel config
	.venv/bin/python -m pytest -q
	DJANGO_DEBUG=0 .venv/bin/python manage.py check --deploy
	npm run check
	npm run ui:typecheck
	npm run lint:js
	npx vitest run --config frontend/vite.config.ts frontend --coverage
