# 🎰 Casino Telegram Bot

Полноценное казино для Telegram: Telegram-бот + Telegram WebApp (веб-приложение внутри бота)
с кейсами, говнодропом, шестью играми и админ-панелью.

```
🤖 Telegram-бот  ──►  WebApp (HTML/JS)  ──►  FastAPI  ──►  SQLite/PostgreSQL
      │                                             │
      └──────────── aiogram (polling) ◄─────────────┘
```

---

## ✨ Что внутри

### 🎁 Кейсы (gacha)
| Кейс | Цена | Призов |
|---|---|---|
| 🎁 Бесплатный кейс | **0 TON** | 6 предметов, кулдаун **24 ч** |
| 📦 Стартовый | 500 TON | 10 предметов |
| 🥇 Золотой | 5 000 TON | 10 предметов |
| 💿 Платиновый | 25 000 TON | 10 предметов |
| 🔱 Легендарный | 100 000 TON | 10 предметов |

* Шанс каждого предмета **в диапазоне 7–10 %**, сумма по кейсу = ровно 100 %.
* На дне лестницы — **🗑 Говнодроп** (минимальная выплата).
* Бесплатный кейс берёт предмет из **глобального пула говнодропов** — его состав
  редактируется в админке (тиры: trash / common / rare / epic / legend).

### 🎮 Игры (6 штук)

| Игра | Механика | Множители |
|---|---|---|
| 🥛 **Наперстки** | Угадай наперсток с шариком | 2 из 3 → ×1.44 |
| 🦾 **Кран** | Останови стрелку на подарке | до ×3.84, зависит от точности |
| 🎡 **Рулетка** | Число / цвет / чётность / половина стола | 0–36 → ×34.56, 50/50 → ×1.92 |
| 🚀 **Ракетка** | Забери выигрыш до взрыва | ×1.00 … ×1000 |
| 💣 **Минное поле** | 25 плиток, 1–10 мин | ×1.55 … ×570 000 000 |
| ⬆️ **Апгрейдер** | Выбери множитель, рискни всем | ×1.2 … ×50 |

* Все броски считаются **на сервере** (HMAC-SHA256, provably fair) — клиент не может
  подсмотреть поле мин, позицию подарка в кране или точку взрыва ракеты.
* House edge (`HOUSE_EDGE`, по умолчанию 4 %) режется из каждого множителя.

### 🛠 Админ-панель

* Дашборд: пользователи, новые за 24 ч, суммарный баланс, обороты, прибыль казино.
* Поиск пользователей по Telegram ID / @username / имени.
* Начисление и списание TON, бан / разбан с причиной.
* Редактор кейсов: цена, эмодзи, описание, активация, состав и шансы предметов.
* Редактор пула говнодропов: тир, цена, шанс, активность.
* Настройки: house edge, мин/макс ставка, кулдаун бесплатного кейса.
* Ротация server seed для проверки честности.

Команда `/admin` в боте показывает сводку; полная панель — в веб-приложении (вкладка «Админ»).

---

## 🚀 Быстрый старт

### 1. Локально

```bash
git clone <url-репозитория>
cd casino-bot

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # Windows: copy .env.example .env
# отредактируй .env: BOT_TOKEN, ADMIN_IDS, WEBAPP_URL

python -m bot.main
```

Бот и веб-сервер стартуют вместе: бот на long polling, веб на `http://localhost:8080`.

### 2. Получить токен бота

1. Открой [@BotFather](https://t.me/BotFather) → `/newbot` → дай имя и username.
2. Скопируй токен в `BOT_TOKEN`.
3. Узнай свой Telegram ID через [@userinfobot](https://t.me/userinfobot) → впиши в `ADMIN_IDS`
   (несколько ID — через запятую).

### 3. Включить WebApp

В @BotFather: `/newapp` → выбери бота → укажи **HTTPS-адрес** веб-приложения →
выбери иконку. Бот пришлёт ссылку на приложение.

---

## ☁️ Бесплатный хостинг

Ниже — проверенные варианты с бесплатным тарифом.

| Хостинг | Тариф | Что нужно | Подходит |
|---|---|---|---|
| **Railway** ⭐ | **$5 кредитов/мес, без карты** | `railway init` + `railway up` | Лучший выбор |
| **Fly.io** | Free trial 3 месяца | `fly launch` | Второй вариант |
| **Render** | Free (засыпает после 15 мин) | `render.yaml` уже в репо | Третий вариант |
| **Koyeb / Deno Deploy / Vercel** | Free tier | Docker / Node | Альтернативы |
| **PythonAnywhere** | Free (постоянный процесс, cron) | Загрузить файлы + WSGI | Без контейнеров |

### ⭐ Вариант A — Railway (рекомендую)

Railway даёт **$5/мес бесплатных кредитов, карта не нужна**, 1 vCPU / 0.5 GB RAM,
сервисы просыпаются по запросу.

```bash
npm i -g @railway/cli
railway login
railway init          # выбери "Empty Project"
railway up            # деплой из текущей папки
railway variables set BOT_TOKEN=... ADMIN_IDS=... WEBAPP_URL=https://...
```

В панели Railway: **Settings → Networking → Generate Domain** → получишь
`https://<project>.up.railway.app`. Этот URL впиши в `WEBAPP_URL` (в Railway
переменные меняются → нужен рестарт: `railway up`).

> ⚠️ На Free-тарифе сервис засыпает без трафика. Для Telegram-бота на long polling
> это значит, что бот «отваливается» через несколько минут простоя. Если это критично —
> используй Render/Fly.io с постоянным процессом или внешний пинг (UptimeRobot) на
> `/api/health`.

### Вариант B — Render

В репо уже лежит `render.yaml`:

1. New → Blueprint → укажи репозиторий.
2. Render сам подхватит `render.yaml`, создаст сервис с планом `free`.
3. В Environment впиши `BOT_TOKEN`, `ADMIN_IDS`.
4. После деплоя возьми адрес `https://<name>.onrender.com` → впиши в `WEBAPP_URL`
   и перезапусти сервис (Environment → Save → Restart).

### Вариант C — Fly.io

```bash
curl -L https://fly.io/install.sh | sh
fly auth login
fly launch --no-deploy --copy-config --name casino-bot
fly volumes create casino_data --size 1        # под данные SQLite
fly secrets set BOT_TOKEN=... ADMIN_IDS=...     # потом: fly deploy
```

Для SQLite на Fly монтируй том в `/app/data` (уже настроено в `Dockerfile`).

### 💾 Важно: база данных

По умолчанию **SQLite** в `/app/data/casino.db`.

* На Render/Fly **подключи диск (volume)** на `/app/data`, иначе база
  пересоздаётся при каждом рестарте и все балансы игроков пропадают.
* Для серьёзного продакшена — внешний **PostgreSQL** (Railway/Render дают
  бесплатный PostgreSQL на 5–10 дней, Neon — бесплатный навсегда):

```env
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/dbname
```

и добавь в `requirements.txt`: `asyncpg`.

---

## 🔒 Безопасность

* Все API-запросы веб-приложения подписываются `initData` от Telegram и проверяются
  по HMAC-SHA256 (`bot/core/auth.py`). Подделать нельзя.
* Ставку списывает **сервер**; клиент только рисует анимацию.
* Случайные числа — `secrets` / `random.SystemRandom`, поле мин и позиция подарка
  хранятся только на сервере.
* House edge применяется на сервере к каждому множителю.
* Админские эндпоинты проверяют `ADMIN_IDS` (`bot/app.py → admin_user`).

---

## 🧪 Тесты

```bash
python -m tests.smoke
```

45 проверок: сид данных, шансы 7–10 %, сумма 100 %, кошелёк, кулдаун бесплатного
кейса, все 6 игр, админ-операции, редактор кейсов, HTTP API и авторизация.

---

## 📁 Структура проекта

```
casino-bot/
├── bot/
│   ├── main.py                 # точка входа: бот + веб одновременно
│   ├── app.py                  # FastAPI: REST API + статика WebApp
│   ├── handlers.py             # хендлеры Telegram-бота
│   └── core/
│       ├── config.py           # настройки из .env
│       ├── auth.py             # валидация initData от Telegram
│       ├── db/
│       │   ├── models.py       # таблицы БД
│       │   └── session.py      # async-сессии + сид
│       ├── games/              # 6 игр
│       │   ├── shells.py  crane.py  roulette.py
│       │   └── rocket.py  mines.py  upgrader.py
│       └── services/
│           ├── economy.py      # кошелёк и транзакции
│           ├── cases.py        # кейсы и говнодроп
│           ├── admin.py        # админ-операции
│           ├── fairness.py     # provably fair
│           └── seed_data.py    # стартовые кейсы и дропы
├── webapp/                     # Telegram WebApp (HTML/CSS/JS)
│   ├── index.html
│   ├── css/style.css
│   └── js/{api,cases,games,admin,app}.js
├── tests/smoke.py
├── Dockerfile
├── render.yaml
├── Procfile
├── requirements.txt
└── .env.example
```

---

## ⚙️ Переменные окружения

| Переменная | По умолчанию | Описание |
|---|---|---|
| `BOT_TOKEN` | — | Токен от @BotFather (обязательно) |
| `ADMIN_IDS` | — | Telegram ID админов через запятую |
| `WEBAPP_URL` | — | Публичный HTTPS-адрес приложения |
| `DATABASE_URL` | SQLite в `data/` | Строка подключения к БД |
| `HOST` / `PORT` | `0.0.0.0` / `8080` | Сетевые настройки |
| `START_BALANCE` | `1000` | Стартовый баланс нового игрока |
| `DAILY_BONUS_AMOUNT` | `500` | Размер ежедневного бонуса |
| `FREE_CASE_COOLDOWN_HOURS` | `24` | Кулдаун бесплатного кейса |
| `HOUSE_EDGE` | `0.04` | Процент преимущества казино |
| `MIN_BET` / `MAX_BET` | `10` / `100000` | Лимиты ставки |

---

## 📝 Команды бота

| Команда | Действие |
|---|---|
| `/start` | Открыть казино (WebApp-кнопка) |
| `/balance` | Текущий баланс |
| `/cases` | Список кейсов |
| `/games` | Список игр |
| `/referral` | Реферальная ссылка |
| `/admin` | Сводка админ-панели (для админов) |
| `/give <id> <сумма>` | Начислить TON игроку (для админов) |

---

## ⚠️ Дисклеймер

Проект — техническая демонстрация игровой механики. Перед реальным запуском
с приёмом платежей проверьте требования законодательства о гемблинге в вашей
юрисдикции и подключите лицензированный платёжный провайдер вместо TON-кошельков.
