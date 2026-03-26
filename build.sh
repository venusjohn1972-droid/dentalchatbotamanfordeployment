#!/bin/bash
set -e

echo "Installing dependencies from pyproject.toml..."
pip install --upgrade pip setuptools wheel

echo "Installing project in editable mode..."
pip install -e .

echo "Installing production server..."
pip install gunicorn>=21.2.0

echo "Build complete!"
