@echo off
python -m pytest backend/tests -v --cov=app --cov=workers --cov-report=term-missing
