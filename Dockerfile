FROM python:3.13-slim

# Установка переменных окружения
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

WORKDIR /code

# Установка зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код проекта (при локальной разработке с docker-compose он будет перекрываться Volume)
COPY . .

# Запуск FastAPI через uvicorn с поддержкой горячей перезагрузки
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
