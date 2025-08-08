# 🌤️ Погодный бот для Telegram

Простой и удобный бот для получения информации о погоде в любом городе мира.

## ✨ Возможности

- 🌍 Погода в любом городе мира
- 🌡️ Температура в градусах Цельсия
- 💧 Влажность и давление
- 🌪️ Скорость ветра
- ☁️ Описание погоды
- 🌍 Поддержка всех языков
- ⚡ Быстрый ответ

## 🚀 Установка

### 1. Клонируйте репозиторий
```bash
git clone <repository-url>
cd weather-bot
```

### 2. Создайте виртуальное окружение
```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows
```

### 3. Установите зависимости
```bash
pip install -r requirements.txt
```

### 4. Настройте переменные окружения

Скопируйте `env_example.txt` в `.env` и заполните:

```bash
cp env_example.txt .env
```

Отредактируйте `.env`:
```
BOT_TOKEN=your_bot_token_here
WEATHER_API_KEY=your_openweathermap_api_key_here
```

### 5. Получите API ключи

#### Telegram Bot Token:
1. Найдите @BotFather в Telegram
2. Отправьте `/newbot`
3. Следуйте инструкциям
4. Скопируйте токен в `.env`

#### OpenWeatherMap API Key:
1. Зарегистрируйтесь на [OpenWeatherMap](https://openweathermap.org/api)
2. Получите бесплатный API ключ
3. Скопируйте ключ в `.env`

### 6. Запустите бота
```bash
python weather_bot.py
```

## 📝 Использование

### Команды бота:
- `/start` - начать работу
- `/help` - показать помощь
- `/about` - о боте
- `/weather <город>` - погода в городе

### Примеры:
- Просто напишите: `Москва`
- Или используйте команду: `/weather London`
- Поддерживаются города на любом языке

## 🔧 Технологии

- **Python 3.7+**
- **aiogram 2.25.2** - Telegram Bot API
- **aiohttp** - асинхронные HTTP запросы
- **OpenWeatherMap API** - данные о погоде

## 📁 Структура проекта

```
weather-bot/
├── weather_bot.py      # Основной файл бота
├── weather_service.py  # Сервис для работы с погодой
├── config.py          # Конфигурация и сообщения
├── requirements.txt   # Зависимости
├── .env              # Переменные окружения
├── env_example.txt   # Пример .env файла
└── README.md         # Документация
```

## 🛠️ Разработка

### Добавление новых функций:
1. Создайте новый обработчик в `weather_bot.py`
2. Добавьте сообщения в `config.py`
3. При необходимости расширьте `weather_service.py`

### Логирование:
Бот использует стандартное логирование Python. Логи выводятся в консоль.

## 📄 Лицензия

MIT License

## 🤝 Поддержка

Если у вас есть вопросы или предложения, создайте issue в репозитории.

---

**Приятного использования! 🌤️** 