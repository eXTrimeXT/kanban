FROM python:3.11-slim

WORKDIR /app

COPY whl/ ./whl/
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=./whl -r requirements.txt

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
# Добавляем --reload для автоматической перезагрузки
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--reload"]