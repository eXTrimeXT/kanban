docker run --rm -v "${PWD}:/app" -w /app python:3.11-slim pip download -r requirements.txt -d ./whl --only-binary=:all: --platform manylinux2014_x86_64 --python-version 311 --implementation cp

Скачивание пакетов