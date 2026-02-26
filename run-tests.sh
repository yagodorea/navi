#!/bin/sh

source backend/venv/bin/activate

PYTHONPATH=backend/src python3.11 -m pytest backend/tests/