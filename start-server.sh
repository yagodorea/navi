#!/bin/sh

source backend/venv/bin/activate

cd backend/src && python3.11 -m navi.main --mode service --port 8000