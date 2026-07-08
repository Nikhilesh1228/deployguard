# Contributing

1. Create a focused branch from `main`.
2. Install development dependencies with `python -m pip install -e ".[dev]"`.
3. Run `ruff check .`, `ruff format --check .`, `mypy app`, and `pytest`.
4. Add tests for behavioral changes and keep coverage at or above 85%.
5. Use a clear commit message and open a pull request describing risk and validation.

API changes should preserve backward compatibility or include a migration note.
Database model changes must include an Alembic migration.
