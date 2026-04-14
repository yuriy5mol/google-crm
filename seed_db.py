import requests
import random
try:
    from faker import Faker
except ImportError:
    print("Библиотека faker не установлена. Запустите: pip install faker")
    exit(1)

fake = Faker('ru_RU')

API_URL = "http://127.0.0.1:8000"
NUM_CLIENTS = 1000
NUM_DEALS = 1000
NUM_TASKS = 1000

def seed_data():
    print(f"Ожидание бэкенда по адресу {API_URL}...")
    try:
        # Быстрая проверка, жив ли сервер
        requests.get(f"{API_URL}/clients/")
    except Exception:
        print("Ошибка: Бэкенд недоступен! Убедитесь что Docker запущен.")
        return

    print(f"Создание {NUM_CLIENTS} клиентов...")
    client_ids = []
    for _ in range(NUM_CLIENTS):
        client_data = {
            "name": fake.name(),
            "phone": fake.phone_number(),
            "email": fake.email(),
            "status": "active"
        }
        resp = requests.post(f"{API_URL}/clients/", json=client_data)
        if resp.status_code == 200:
            client_ids.append(resp.json()['id'])
    
    if not client_ids:
        print("Ошибка: Клиенты не создались")
        return

    print(f"Создано {len(client_ids)} клиентов. Создание {NUM_DEALS} сделок...")
    deal_ids = []
    statuses = ["new", "won", "lost"]
    for _ in range(NUM_DEALS):
        deal_data = {
            # Catch_phrase генерирует случайную фразу, отлично подходящую для названия бизнес-задачи/сделки
            "title": f"Поставка {fake.word()}",
            "amount": round(random.uniform(5000.0, 1500000.0), 2),
            "client_id": random.choice(client_ids),
            "status": random.choice(statuses)
        }
        resp = requests.post(f"{API_URL}/deals/", json=deal_data)
        if resp.status_code == 200:
            deal_ids.append(resp.json()['id'])

    print(f"Создано {len(deal_ids)} сделок. Создание {NUM_TASKS} задач...")
    for _ in range(NUM_TASKS):
        task_data = {
            "title": fake.sentence(nb_words=4),
            # Описание не во всех задачах обязательно, но мы сделаем
            "is_done": random.choice([0, 1]),
            "client_id": random.choice(client_ids),
            # Вероятность 70%, что задача привязана и к сделке, и к клиенту
            "deal_id": random.choice(deal_ids) if random.random() > 0.3 else None
        }
        requests.post(f"{API_URL}/tasks/", json=task_data)

    print("✅ Генерация тестовых данных (1000/1000/1000) успешно завершена!")

if __name__ == "__main__":
    seed_data()
