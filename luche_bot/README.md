# 🛍️ LUCHE Bot — Telegram магазин одежды

Telegram-бот интернет-магазина с Web App, интеграцией МойСклад, оплатой и MCP сервером.

---

## 📁 Структура проекта

```
luche_bot/
├── main.py                  # Точка входа (запускает всё)
├── requirements.txt
├── .env.example             # Шаблон конфига
├── luche_bot.service        # Systemd unit для VPS
├── nginx.conf               # Конфиг Nginx
│
├── bot/
│   ├── bot.py               # Инициализация бота
│   └── config.py            # Конфигурация из .env
│
├── handlers/
│   ├── start.py             # /start, главное меню
│   ├── orders.py            # Заказы + FSM ввода данных
│   └── admin.py             # Панель администратора
│
├── services/
│   ├── moysklad_api.py      # МойСклад JSON API v1.2
│   └── sync_service.py      # Фоновая синхронизация
│
├── database/
│   └── models.py            # SQLite: users/products/orders/cart
│
├── webapp/
│   ├── index.html           # Одностраничный магазин
│   ├── style.css            # Telegram-адаптивные стили
│   └── app.js               # Каталог, корзина, checkout
│
├── webapp_server.py         # FastAPI сервер Web App + REST API
│
├── mcp/
│   ├── server.py            # JSON-RPC 2.0 MCP сервер
│   └── tools.py             # Инструменты: товары, заказы
│
└── utils/
    └── keyboards.py         # Inline и Reply клавиатуры
```

---

## ⚡ Быстрый старт (локально)

```bash
# 1. Клонируй/скопируй проект
cd luche_bot

# 2. Создай виртуальное окружение
python3 -m venv venv
source venv/bin/activate        # Linux/Mac
# venv\Scripts\activate         # Windows

# 3. Установи зависимости
pip install -r requirements.txt

# 4. Настрой конфиг
cp .env.example .env
nano .env                       # Заполни все переменные

# 5. Запусти
python main.py
```

---

## 🖥️ Деплой на VPS (Ubuntu 22.04)

### Шаг 1 — Подготовка сервера

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx git
```

### Шаг 2 — Загрузка проекта

```bash
cd /home/ubuntu
git clone https://github.com/your/luche_bot.git   # или scp
cd luche_bot

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Шаг 3 — Конфигурация

```bash
cp .env.example .env
nano .env
```

Заполни обязательные поля:
```
BOT_TOKEN=твой_токен_от_BotFather
ADMIN_ID=твой_telegram_id
MOYSKLAD_API_TOKEN=токен_МойСклад
PAYMENT_PROVIDER_TOKEN=токен_провайдера_платежей
WEBAPP_URL=https://yourdomain.com/webapp
```

### Шаг 4 — Настройка Nginx и HTTPS

```bash
# Копируй конфиг Nginx
sudo cp nginx.conf /etc/nginx/sites-available/luche_bot
sudo ln -s /etc/nginx/sites-available/luche_bot /etc/nginx/sites-enabled/

# Замени yourdomain.com на свой домен
sudo nano /etc/nginx/sites-available/luche_bot

# Проверь конфиг
sudo nginx -t

# Получи SSL-сертификат (Let's Encrypt, БЕСПЛАТНО)
sudo certbot --nginx -d yourdomain.com

# Запусти Nginx
sudo systemctl enable nginx
sudo systemctl restart nginx
```

### Шаг 5 — Systemd сервис (автозапуск)

```bash
# Замени пути в сервисе если нужно
sudo cp luche_bot.service /etc/systemd/system/

sudo systemctl daemon-reload
sudo systemctl enable luche_bot
sudo systemctl start luche_bot

# Проверь статус
sudo systemctl status luche_bot

# Логи в реальном времени
sudo journalctl -u luche_bot -f
```

---

## 🤖 Настройка бота в BotFather

```
1. Открой @BotFather
2. /newbot → введи имя и username
3. Сохрани токен → BOT_TOKEN в .env

4. Настройка Web App:
   /mybots → выбери бота → Bot Settings → Menu Button
   → Set Menu Button URL → https://yourdomain.com/webapp

5. Payments (для оплаты):
   /mybots → выбери бота → Bot Settings → Payments
   → Выбери провайдера (ЮKassa или Stripe)
   → Сохрани токен → PAYMENT_PROVIDER_TOKEN в .env
```

---

## 💳 Настройка платежей

### ЮKassa (для РФ)
```
1. Зарегистрируйся на yookassa.ru
2. В BotFather: /mybots → Payments → ЮKassa
3. Введи ShopID и SecretKey
4. Скопируй токен в PAYMENT_PROVIDER_TOKEN
```

### Stripe (международный)
```
1. Зарегистрируйся на stripe.com
2. В BotFather: /mybots → Payments → Stripe TEST / Stripe LIVE
3. Скопируй токен в PAYMENT_PROVIDER_TOKEN
```

---

## 🏪 Настройка МойСклад

```
1. Войди в МойСклад → Настройки → Доступ → API
2. Создай токен → скопируй в MOYSKLAD_API_TOKEN
3. Опционально: Настройки → Юридические лица → скопируй ID → MOYSKLAD_ORG_ID
```

---

## 🔌 MCP API (JSON-RPC 2.0)

Сервер доступен на `http://your-server:8080/mcp`

### Пример запроса

```bash
# Получить список инструментов
curl -X POST http://localhost:8080/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"mcp.list_tools","id":1}'

# Запустить синхронизацию
curl -X POST http://localhost:8080/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "mcp.call_tool",
    "params": {"name": "sync_products", "parameters": {}},
    "id": 2
  }'

# Получить заказы
curl -X POST http://localhost:8080/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "mcp.call_tool",
    "params": {"name": "get_orders", "parameters": {"status": "new", "limit": 10}},
    "id": 3
  }'
```

### Доступные инструменты

| Инструмент | Описание |
|---|---|
| `get_products_from_moysklad` | Товары напрямую из МойСклад API |
| `sync_products` | Запустить синхронизацию |
| `get_products` | Товары из локальной БД |
| `get_orders` | Список заказов (фильтр по статусу) |
| `get_order` | Детали заказа по ID |
| `create_order` | Создать заказ вручную |

---

## 📱 REST API Web App

| Метод | URL | Описание |
|---|---|---|
| GET | `/api/products` | Все товары |
| GET | `/api/products?category=Худи` | Товары по категории |
| GET | `/api/products?in_stock=true` | Только в наличии |
| GET | `/api/products/{id}` | Конкретный товар |
| GET | `/health` | Проверка работы сервера |

---

## 🗺️ Команды бота

| Команда | Описание |
|---|---|
| `/start` | Главное меню с кнопкой каталога |
| `/admin` | Панель администратора (только ADMIN_ID) |

### Админ-панель
- **📋 Заказы** — просмотр и изменение статусов
- **📦 Товары** — статистика каталога
- **🔄 Синхронизация** — ручной запуск синхронизации с МойСклад
- **📊 Статистика** — выручка, пользователи, заказы
- **✉️ Написать клиенту** — отправить сообщение из заказа

---

## 🔍 Диагностика

```bash
# Проверить статус
sudo systemctl status luche_bot

# Логи бота
sudo journalctl -u luche_bot -n 100

# Логи в файле
tail -f /home/ubuntu/luche_bot/luche_bot.log

# Тест Web App API
curl https://yourdomain.com/api/products

# Тест MCP
curl http://localhost:8080/health

# Проверить БД
sqlite3 luche.db "SELECT COUNT(*) FROM products;"
sqlite3 luche.db "SELECT * FROM orders ORDER BY id DESC LIMIT 5;"
```

---

## 🔒 Безопасность

- MCP сервер (порт 8080) не должен быть публично доступен. Закрой его файрволом:
  ```bash
  sudo ufw allow 80/tcp
  sudo ufw allow 443/tcp
  sudo ufw allow 22/tcp
  sudo ufw deny 8080/tcp
  sudo ufw deny 8000/tcp
  sudo ufw enable
  ```
- Никогда не коммить `.env` файл в git (он уже в `.gitignore`)
- Регулярно обновляй токены МойСклад и Telegram

---

## 📦 Зависимости

```
aiogram==3.4.1        — Telegram Bot API фреймворк
aiohttp==3.9.3        — HTTP клиент (МойСклад API)
aiosqlite==0.20.0     — Асинхронный SQLite
python-dotenv==1.0.1  — Загрузка .env
fastapi==0.110.0      — Web App + MCP сервер
uvicorn==0.27.1       — ASGI сервер
aiofiles==23.2.1      — Асинхронная работа с файлами
pydantic==2.6.3       — Валидация данных
```
