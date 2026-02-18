# 🚀 Review Response AI — Полный гайд по запуску

## Содержание

1. Подготовка (5 мин)
2. База данных — Supabase (10 мин)
3. API ключи — Anthropic + OpenAI (10 мин)
4. Google Cloud — OAuth (15 мин)
5. Деплой бэкенда — Railway (10 мин)
6. Деплой фронтенда — Vercel (10 мин)
7. Тестирование (5 мин)
8. Первый пользователь (5 мин)

**Общее время: ~70 минут**

---

## 1. Подготовка

### Что тебе нужно:
- Email для регистрации на сервисах
- Банковская карта (не списывают деньги, нужна для верификации)
- GitHub аккаунт (бесплатный)

### Загрузи код на GitHub:

1. Зайди на https://github.com → **New repository**
2. Название: `review-response-ai`
3. **Private** → Create repository
4. Загрузи файлы:
   - Создай две папки: `frontend/` и `backend/`
   - Загрузи все файлы из скачанных архивов в соответствующие папки
   - Или используй GitHub Desktop для удобства

---

## 2. База данных — Supabase (бесплатно)

### Почему Supabase:
- Бесплатный PostgreSQL (500 MB, достаточно для MVP)
- Хостинг в Европе (ближе к KZ)
- Автоматические бэкапы

### Шаги:

1. Зайди на https://supabase.com → **Start your project**
2. Войди через GitHub
3. **New Project:**
   - Organization: твоя (создастся автоматически)
   - Name: `review-response-ai`
   - Database Password: **придумай надёжный пароль и ЗАПИШИ ЕГО**
   - Region: `West EU (Ireland)` — ближайший к KZ из доступных
   - Plan: Free
4. Жди ~2 минуты пока создастся
5. Зайди в **Settings → Database**
6. Скопируй **Connection string** (URI):
   ```
   postgresql://postgres.[project-ref]:[password]@aws-0-eu-west-1.pooler.supabase.com:6543/postgres
   ```
7. **ВАЖНО:** Замени `[password]` на твой пароль
8. **ВАЖНО:** Замени `postgresql://` на `postgresql+asyncpg://` (нужно для FastAPI)
9. Итого твой DATABASE_URL будет:
   ```
   postgresql+asyncpg://postgres.[ref]:[password]@aws-0-eu-west-1.pooler.supabase.com:6543/postgres
   ```

**📝 Запиши:** DATABASE_URL = `postgresql+asyncpg://...`

---

## 3. API ключи

### 3a. Anthropic (Claude) — основной AI

1. Зайди на https://console.anthropic.com
2. Зарегистрируйся или войди
3. **Settings → API Keys → Create Key**
4. Название: `review-response-ai`
5. Скопируй ключ (начинается с `sk-ant-...`)
6. **Billing → Add payment method** → добавь карту
7. Установи лимит: $10/month (этого хватит на ~10,000 ответов)

**📝 Запиши:** ANTHROPIC_API_KEY = `sk-ant-...`

### 3b. OpenAI — запасной AI

1. Зайди на https://platform.openai.com
2. Зарегистрируйся или войди
3. **API Keys → Create new secret key**
4. Название: `review-response-ai`
5. Скопируй ключ (начинается с `sk-...`)
6. **Settings → Billing → Add payment method** → добавь карту
7. Установи лимит: $5/month

**📝 Запиши:** OPENAI_API_KEY = `sk-...`

---

## 4. Google Cloud — OAuth для Google Business Profile

### Это самый сложный шаг, но он нужен для синхронизации отзывов.

1. Зайди на https://console.cloud.google.com
2. Войди через Google аккаунт
3. **Создай проект:**
   - Кликни на выпадающее меню проектов (вверху слева)
   - **New Project**
   - Name: `Review Response AI`
   - Create

4. **Включи API:**
   - В меню слева: **APIs & Services → Library**
   - Найди и включи (нажми Enable):
     - `Google My Business API` (или `Business Profile API`)
     - `Google My Business Account Management API`

5. **Настрой OAuth Consent Screen:**
   - **APIs & Services → OAuth consent screen**
   - User Type: **External** → Create
   - App name: `Review Response AI`
   - User support email: твой email
   - Developer contact email: твой email
   - → Save and Continue
   - **Scopes:** Add → найди `business.manage` → Add → Save
   - **Test users:** Add → добавь свой email → Save
   - → Back to Dashboard

6. **Создай OAuth Credentials:**
   - **APIs & Services → Credentials**
   - **Create Credentials → OAuth client ID**
   - Application type: **Web application**
   - Name: `Review Response AI Web`
   - **Authorized redirect URIs:** добавь:
     - `http://localhost:8000/api/integrations/google/callback` (для локальной разработки)
     - `https://YOUR-RAILWAY-DOMAIN.railway.app/api/integrations/google/callback` (добавишь позже после деплоя)
   - Create

7. Скопируй **Client ID** и **Client Secret**

**📝 Запиши:**
- GOOGLE_CLIENT_ID = `xxxxx.apps.googleusercontent.com`
- GOOGLE_CLIENT_SECRET = `GOCSPX-xxxxx`

---

## 5. Деплой бэкенда — Railway

### Почему Railway:
- $5/month бесплатных кредитов (хватит на MVP)
- Простой деплой из GitHub
- Автоматический HTTPS

### Шаги:

1. Зайди на https://railway.app → **Login with GitHub**
2. **New Project → Deploy from GitHub repo**
3. Выбери свой репозиторий `review-response-ai`
4. **Settings:**
   - Root Directory: `/backend`
   - Build Command: оставь пустым (возьмёт из Dockerfile)

5. **Variables → Add Variable (добавь ВСЕ по одной):**

| Variable | Value |
|----------|-------|
| `DATABASE_URL` | Твой Supabase URL из шага 2 |
| `SECRET_KEY` | Случайная строка 32+ символов (например: `myapp-secret-key-2024-change-me-now-abc123`) |
| `ANTHROPIC_API_KEY` | Ключ из шага 3a |
| `OPENAI_API_KEY` | Ключ из шага 3b |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-20250514` |
| `OPENAI_MODEL` | `gpt-4` |
| `GOOGLE_CLIENT_ID` | Из шага 4 |
| `GOOGLE_CLIENT_SECRET` | Из шага 4 |
| `ENCRYPTION_KEY` | Случайная строка 32+ символов |
| `CORS_ORIGINS` | `["https://YOUR-VERCEL-DOMAIN.vercel.app","http://localhost:3000"]` |
| `GOOGLE_REDIRECT_URI` | `https://YOUR-RAILWAY-DOMAIN.railway.app/api/integrations/google/callback` |
| `PORT` | `8000` |

6. **Settings → Networking → Generate Domain**
7. Скопируй домен (например: `review-response-ai-production.up.railway.app`)
8. Обнови GOOGLE_REDIRECT_URI в Variables с правильным доменом
9. Railway автоматически задеплоит

10. **Проверь:** Открой `https://YOUR-DOMAIN.railway.app/api/health`
    - Должен показать: `{"status":"healthy","version":"1.0.0"}`

11. **Проверь Swagger:** `https://YOUR-DOMAIN.railway.app/docs`
    - Откроется интерактивная документация API

**📝 Запиши:** BACKEND_URL = `https://xxxxx.railway.app`

---

## 6. Деплой фронтенда — Vercel

### Шаги:

1. Зайди на https://vercel.com → **Login with GitHub**
2. **Add New → Project**
3. Выбери репозиторий `review-response-ai`
4. **Configure:**
   - Root Directory: `frontend`
   - Framework: Vite
   - Build Command: `npm run build`
   - Output Directory: `dist`

5. **Environment Variables:**

| Variable | Value |
|----------|-------|
| `VITE_API_URL` | `https://YOUR-RAILWAY-DOMAIN.railway.app/api` |

6. **Deploy**

7. Скопируй домен (например: `review-response-ai.vercel.app`)

8. **ВАЖНО:** Вернись в Railway и обнови CORS_ORIGINS:
   ```
   ["https://review-response-ai.vercel.app","http://localhost:3000"]
   ```

9. Вернись в Google Cloud Console и добавь redirect URI:
   ```
   https://YOUR-RAILWAY-DOMAIN.railway.app/api/integrations/google/callback
   ```

**📝 Запиши:** FRONTEND_URL = `https://xxxxx.vercel.app`

---

## 7. Тестирование

### Быстрая проверка (в браузере):

1. Открой `BACKEND_URL/api/health` → должен показать `{"status":"healthy"}`
2. Открой `BACKEND_URL/docs` → должна открыться Swagger документация
3. Открой `FRONTEND_URL` → должна открыться страница логина

### Полный E2E тест (в терминале):

```bash
pip install httpx
python test_e2e.py https://YOUR-RAILWAY-DOMAIN.railway.app
```

Скрипт автоматически проверит:
- ✓ API доступен
- ✓ Регистрация работает
- ✓ Логин работает
- ✓ Создание бизнеса
- ✓ Создание отзывов
- ✓ Фильтрация и поиск
- ✓ AI генерация ответов
- ✓ Публикация ответов
- ✓ Аналитика
- ✓ Google OAuth URL

### Ручной тест полного флоу:

1. Открой фронтенд → Зарегистрируйся
2. Пройди онбординг
3. Создай бизнес (через API или фронтенд)
4. Добавь тестовый отзыв
5. Нажми "Сгенерировать ответ" → выбери вариант → опубликуй
6. Проверь что отзыв помечен как "С ответом"

---

## 8. Первый реальный пользователь

### Подключи свой ресторан:

1. Войди в приложение
2. Настройки → Интеграции → Подключить Google
3. Авторизуйся через Google (должен быть доступ к Google Business Profile)
4. Выбери свой бизнес
5. Нажми "Синхронизировать"
6. Отзывы появятся в списке

### Пригласи бета-тестеров:

Отправь ссылку на фронтенд 5-10 рестораторам в Алматы. Они смогут:
- Зарегистрироваться
- Подключить свой Google Business
- Начать генерировать AI-ответы

---

## 📋 Чеклист перед запуском

- [ ] Supabase: база данных создана, URL записан
- [ ] Anthropic: API ключ получен, биллинг настроен
- [ ] OpenAI: API ключ получен, биллинг настроен
- [ ] Google Cloud: проект создан, OAuth настроен
- [ ] Railway: бэкенд задеплоен, `/api/health` отвечает
- [ ] Vercel: фронтенд задеплоен, страница открывается
- [ ] CORS: фронтенд домен добавлен в CORS_ORIGINS
- [ ] Google: redirect URI обновлён с Railway доменом
- [ ] E2E тест: все проверки пройдены
- [ ] Первый пользователь: регистрация + AI генерация работает

---

## 💰 Стоимость содержания

| Сервис | План | Стоимость |
|--------|------|-----------|
| Supabase | Free | $0/мес |
| Railway | Starter | ~$5/мес (есть кредиты) |
| Vercel | Free | $0/мес |
| Anthropic | Pay-as-you-go | ~$2-5/мес (10-50 пользователей) |
| OpenAI | Pay-as-you-go | ~$1-3/мес |
| Google Cloud | Free tier | $0/мес |
| **Итого** | | **~$5-10/мес** |

---

## 🆘 Частые проблемы

### "API unhealthy" или 502 ошибка
- Проверь логи в Railway → Deployments → View Logs
- Скорее всего проблема с DATABASE_URL (опечатка или неправильный формат)

### "CORS error" в консоли браузера
- Проверь что домен фронтенда добавлен в CORS_ORIGINS в Railway

### "AI generation failed"
- Проверь что ANTHROPIC_API_KEY и OPENAI_API_KEY правильные
- Проверь что на аккаунтах есть баланс/биллинг

### "Google OAuth не работает"
- Проверь что redirect URI совпадает точно (включая https и /api/...)
- Убедись что API включены в Google Cloud Console
- Проверь что твой email добавлен в Test Users

### Таблицы не создаются
- FastAPI автоматически создаёт таблицы при первом запуске
- Если не создались — проверь DATABASE_URL и формат (нужен `postgresql+asyncpg://`)
