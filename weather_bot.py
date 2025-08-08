import asyncio
import logging
import re
import os
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from config import BOT_TOKEN, MESSAGES, ADMIN_USER_ID
from services.weather_service import WeatherService
from database.db import Database
from external_analytics.telegram_analytics import TelegramAnalytics
import threading
import time
from datetime import datetime, timedelta

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)
db = Database()
tg_analytics = TelegramAnalytics()

# Инициализация сервисов
weather_service = WeatherService()

# Словарь для хранения данных пользователей
user_data = {}
# Словарь для хранения уведомлений пользователей
user_notifications = {}
# Словарь для хранения избранных городов пользователей
user_favorites = {}

# Система планировщика задач
class NotificationScheduler:
    def __init__(self):
        self.running = False
        self.scheduler_thread = None
    
    def start(self):
        """Запускает планировщик в отдельном потоке"""
        if not self.running:
            self.running = True
            self.scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            self.scheduler_thread.start()
            logger.info("Планировщик уведомлений запущен")
    
    def stop(self):
        """Останавливает планировщик"""
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join()
            logger.info("Планировщик уведомлений остановлен")
    
    def _scheduler_loop(self):
        """Основной цикл планировщика"""
        logger.info("Планировщик уведомлений запущен")
        
        while self.running:
            try:
                current_time = datetime.now()
                current_time_str = current_time.strftime("%H:%M")
                
                # Логируем для отладки каждые 10 минут
                if current_time.minute % 10 == 0:
                    logger.info(f"Планировщик проверяет уведомления в {current_time_str}")
                
                # Проверяем уведомления для каждого пользователя
                for user_id, notifications in user_notifications.items():
                    # Проверяем обычные уведомления
                    times_to_check = []
                    if isinstance(notifications, list):
                        times_to_check = notifications
                    elif isinstance(notifications, dict) and 'times' in notifications:
                        times_to_check = notifications['times']
                    
                    if current_time_str in times_to_check:
                        logger.info(f"Отправляем уведомление пользователю {user_id} в {current_time_str}")
                        # Создаем задачу для отправки уведомления
                        asyncio.run_coroutine_threadsafe(
                            self._send_notification(user_id),
                            asyncio.get_event_loop()
                        )
                    
                    # Проверяем умные уведомления (каждые 30 минут)
                    if current_time.minute % 30 == 0 and current_time.second < 60:
                        if isinstance(notifications, dict) and 'smart' in notifications and notifications['smart']:
                            logger.info(f"Проверяем умные уведомления для пользователя {user_id}")
                            # Создаем задачу для проверки умных уведомлений
                            asyncio.run_coroutine_threadsafe(
                                self._check_smart_notifications(user_id),
                                asyncio.get_event_loop()
                            )
                
                # Ждем 30 секунд перед следующей проверкой (более точное время)
                time.sleep(30)
                
            except Exception as e:
                logger.error(f"Ошибка в планировщике: {e}")
                time.sleep(30)
    
    async def _send_notification(self, user_id):
        """Отправляет уведомление пользователю"""
        try:
            logger.info(f"Попытка отправить уведомление пользователю {user_id}")
            
            if user_id in user_data:
                data = user_data[user_id]
                
                if data.get('lat') and data.get('lon'):
                    logger.info(f"Получаем погоду по координатам для пользователя {user_id}")
                    success, weather_data = await weather_service.get_weather_by_coords(data['lat'], data['lon'])
                elif data.get('city'):
                    logger.info(f"Получаем погоду для города {data['city']} пользователя {user_id}")
                    success, weather_data = await weather_service.get_weather(data['city'])
                else:
                    logger.warning(f"Нет данных о местоположении для пользователя {user_id}")
                    return
                
                if success:
                    weather_message = weather_service.format_weather_message(weather_data)
                    await bot.send_message(user_id, f"🔔 *Ежедневный прогноз:*\n\n{weather_message}", parse_mode="Markdown")
                    logger.info(f"Уведомление успешно отправлено пользователю {user_id}")
                else:
                    await bot.send_message(user_id, "🔔 Ежедневный прогноз недоступен")
                    logger.warning(f"Не удалось получить погоду для пользователя {user_id}")
            else:
                await bot.send_message(user_id, "🔔 Для получения уведомлений сначала выберите город")
                logger.warning(f"Пользователь {user_id} не найден в данных")
                
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления пользователю {user_id}: {e}")
    
    async def _check_smart_notifications(self, user_id):
        """Проверяет и отправляет умные уведомления"""
        try:
            if user_id not in user_data or user_id not in user_notifications:
                return
            
            data = user_data[user_id]
            notifications = user_notifications[user_id]
            
            if not isinstance(notifications, dict) or 'smart' not in notifications:
                return
            
            # Получаем текущую погоду
            if data.get('lat') and data.get('lon'):
                success, weather_data = await weather_service.get_weather_by_coords(data['lat'], data['lon'])
            elif data.get('city'):
                success, weather_data = await weather_service.get_weather(data['city'])
            else:
                return
            
            if not success:
                return
            
            # Проверяем каждое умное уведомление
            alerts = weather_service.check_weather_alerts(weather_data)
            
            for alert in alerts:
                alert_type = alert['type']
                smart_type = f"smart_{alert_type}"
                
                if smart_type in notifications['smart']:
                    # Отправляем умное уведомление
                    alert_message = f"⚠️ *{alert['title']}*\n{alert['message']}"
                    await bot.send_message(user_id, alert_message, parse_mode="Markdown")
                    
        except Exception as e:
            logger.error(f"Ошибка проверки умных уведомлений для пользователя {user_id}: {e}")

# Создаем экземпляр планировщика
notification_scheduler = NotificationScheduler()

@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    # Логируем старт пользователя (без ожидания ответа)
    try:
        await db.log_user_activity(
            user_id=message.from_user.id,
            action='start',
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name,
        )
    except Exception:
        pass
    # Создаем клавиатуру с кнопками
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    keyboard.add(types.KeyboardButton("📍 Отправить геопозицию", request_location=True))
    keyboard.add(types.KeyboardButton("🏙️ Ввести город вручную"))
    
    start_text = """
🌤️ WeatherPro - Умный погодный помощник

Привет! Я ваш надежный помощник для получения актуальной информации о погоде в любой точке мира.

📝 Как использовать:
• Отправьте название города
• Или используйте команду /weather <город>
• Или отправьте свою геопозицию 📍
• Или нажмите кнопку "Ввести город вручную"

🌍 Примеры:
• Москва
• London
• New York
• /weather Токио

💡 Дополнительные команды:
/help - показать помощь
/about - о боте
    """.strip()
    
    await message.answer(
        start_text,
        reply_markup=keyboard
    )

@dp.message_handler(commands=['help'])
async def cmd_help(message: types.Message):
    """Обработчик команды /help"""
    help_text = """
📖 Помощь - WeatherPro

🌤️ Основные команды:
/start - начать работу
/weather <город> - погода в городе
/help - эта справка
/about - о боте

🌍 Как получить погоду:
1. Просто напишите название города
2. Или используйте команду /weather <город>
3. Или отправьте свою геопозицию 📍

🌡️ Информация о погоде:
• Температура (°C)
• Ощущается как
• Влажность (%)
• Давление (мм рт.ст.)
• Ветер (м/с)
• Описание погоды

💡 Совет: Можно писать города на любом языке!
    """.strip()
    
    await message.answer(help_text)

@dp.message_handler(commands=['about'])
async def cmd_about(message: types.Message):
    """Обработчик команды /about"""
    about_text = """
ℹ️ О WeatherPro

🌤️ WeatherPro - ваш надежный помощник для получения актуальной информации о погоде в любой точке мира.

📊 Возможности:
• Погода в реальном времени
• Детальные прогнозы на сегодня (утро, день, вечер, ночь)
• Прогноз на завтра с разделением день/ночь
• Прогноз на 6 дней
• Погода по геопозиции 📍
• Красивое оформление с эмодзи
• Поддержка всех языков

🌍 Покрытие: Все города мира

💡 Наша команда постоянно развивает продукт и добавляет новые функции. Если у вас есть предложения по улучшению или нужна помощь - пишите нам!

💬 Поддержка: @vbatmanov
    """.strip()
    
    await message.answer(about_text)

@dp.message_handler(commands=['stats'])
async def cmd_stats(message: types.Message):
    """Показывает базовую статистику и информацию о боте. Доступно админу, при отсутствии ADMIN_USER_ID — всем."""
    try:
        if ADMIN_USER_ID and ADMIN_USER_ID != 0 and message.from_user.id != ADMIN_USER_ID:
            await message.answer("❌ Команда доступна только администратору")
            return

        stats = await db.get_basic_stats()
        bot_info = await tg_analytics.get_bot_info()

        lines = []
        if bot_info:
            lines.append(f"🤖 Bot: @{bot_info.get('username', '-')}")
        if stats:
            lines.append(f"👥 Всего пользователей: {stats.get('total_users', 0)}")
            lines.append(f"📈 Активные за 24ч: {stats.get('active_users_24h', 0)}")
            lines.append(f"📊 Активные за 7д: {stats.get('active_users_7d', 0)}")
            top_cmds = stats.get('top_commands', [])
            if top_cmds:
                lines.append("\nТоп команд (7д):")
                for row in top_cmds:
                    lines.append(f"- {row['action']}: {row['count']}")
            top_cities = stats.get('top_cities', [])
            if top_cities:
                lines.append("\nТоп городов (7д):")
                for row in top_cities:
                    lines.append(f"- {row['city']}: {row['count']}")
        else:
            lines.append("ℹ️ Статистика недоступна (нет подключения к БД)")

        await message.answer("\n".join(lines) or "Нет данных")
    except Exception as exc:
        logger.error(f"Ошибка /stats: {exc}")
        await message.answer("❌ Не удалось получить статистику")

@dp.message_handler(commands=['test_notification'])
async def cmd_test_notification(message: types.Message):
    """Тестовая команда для проверки уведомлений"""
    user_id = message.from_user.id
    
    if user_id in user_data:
        # Добавляем тестовое уведомление на текущее время + 1 минуту
        current_time = datetime.now() + timedelta(minutes=1)
        test_time = current_time.strftime("%H:%M")
        
        if user_id not in user_notifications:
            user_notifications[user_id] = {'times': [], 'smart': []}
        
        if isinstance(user_notifications[user_id], list):
            old_times = user_notifications[user_id]
            user_notifications[user_id] = {'times': old_times, 'smart': []}
        
        if test_time not in user_notifications[user_id]['times']:
            user_notifications[user_id]['times'].append(test_time)
            await message.answer(f"✅ Тестовое уведомление добавлено на {test_time}\n\nПроверьте, придет ли уведомление через минуту!")
        else:
            await message.answer(f"⚠️ Тестовое уведомление на {test_time} уже существует")
    else:
        await message.answer("❌ Сначала выберите город или отправьте геопозицию")

@dp.message_handler(commands=['my_notifications'])
async def cmd_my_notifications(message: types.Message):
    """Команда для просмотра текущих уведомлений"""
    user_id = message.from_user.id
    
    if user_id in user_notifications:
        notifications = user_notifications[user_id]
        
        message_text = "📋 *Ваши уведомления:*\n\n"
        
        # Обычные уведомления
        times_to_show = []
        if isinstance(notifications, list):
            times_to_show = notifications
        elif isinstance(notifications, dict) and 'times' in notifications:
            times_to_show = notifications['times']
        
        if times_to_show:
            message_text += "⏰ *Обычные уведомления:*\n"
            for time in times_to_show:
                message_text += f"• {time}\n"
        else:
            message_text += "⏰ Обычные уведомления: не настроены\n"
        
        # Умные уведомления
        if isinstance(notifications, dict) and 'smart' in notifications and notifications['smart']:
            message_text += "\n🔔 *Умные уведомления:*\n"
            for smart_type in notifications['smart']:
                if smart_type == 'smart_rain':
                    message_text += "• 🌧️ О дожде\n"
                elif smart_type == 'smart_heat':
                    message_text += "• 🔥 О жаре\n"
                elif smart_type == 'smart_cold':
                    message_text += "• ❄️ О холоде\n"
                elif smart_type == 'smart_wind':
                    message_text += "• 💨 О ветре\n"
                elif smart_type == 'smart_storm':
                    message_text += "• ⛈️ О грозе\n"
                elif smart_type == 'smart_fog':
                    message_text += "• 🌫️ О тумане\n"
        else:
            message_text += "\n🔔 Умные уведомления: не настроены\n"
        
        await message.answer(message_text, parse_mode="Markdown")
    else:
        await message.answer("🔕 У вас нет настроенных уведомлений")

@dp.message_handler(commands=['current_city'])
async def cmd_current_city(message: types.Message):
    """Команда для просмотра текущего активного города"""
    user_id = message.from_user.id
    
    if user_id in user_data:
        data = user_data[user_id]
        
        if data.get('city'):
            # Проверяем, есть ли этот город в избранном
            is_favorite = False
            if user_id in user_favorites and data['city'] in user_favorites[user_id]:
                is_favorite = "⭐ В избранном"
            else:
                is_favorite = "📌 Не в избранном"
            
            await message.answer(
                f"📍 *Текущий активный город:* {data['city']}\n"
                f"📊 *Статус:* {is_favorite}\n\n"
                f"💡 Все функции бота (погода, прогнозы, рекомендации) работают для этого города",
                parse_mode="Markdown"
            )
        elif data.get('lat') and data.get('lon'):
            await message.answer(
                "📍 *Текущее местоположение:* по геопозиции\n\n"
                "💡 Все функции бота работают для вашего текущего местоположения",
                parse_mode="Markdown"
            )
        else:
            await message.answer("❌ Город не выбран. Отправьте геопозицию или введите название города")
    else:
        await message.answer("❌ Город не выбран. Отправьте геопозицию или введите название города")

@dp.message_handler(commands=['weather'])
async def cmd_weather(message: types.Message):
    """Обработчик команды /weather <город>"""
    # Получаем название города из команды
    args = message.get_args()
    if not args:
        await message.answer(MESSAGES['enter_city'])
        return
    
    city = args.strip()
    await process_weather_request(message, city)

@dp.message_handler(commands=['location'])
async def cmd_location(message: types.Message):
    """Обработчик команды /location - запрос геопозиции"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    keyboard.add(types.KeyboardButton("📍 Отправить геопозицию", request_location=True))
    
    await message.answer(
        MESSAGES['location_request'],
        reply_markup=keyboard
    )

@dp.message_handler(content_types=['location'])
async def handle_location(message: types.Message):
    """Обработчик геопозиции"""
    location = message.location
    
    # Сохраняем данные пользователя
    user_id = message.from_user.id
    if user_id not in user_data:
        user_data[user_id] = {}
    
    user_data[user_id].update({
        'lat': location.latitude,
        'lon': location.longitude,
        'city': None
    })
    
    await process_location_weather(message, location.latitude, location.longitude)

@dp.message_handler(lambda message: message.text == "🌤️ Погода сейчас")
async def handle_current_weather(message: types.Message):
    """Обработчик кнопки 'Погода сейчас'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        
        if data.get('lat') and data.get('lon'):
            await process_location_weather(message, data['lat'], data['lon'])
        elif data.get('city'):
            await process_weather_request(message, data['city'])
        else:
            await message.answer("❌ Сначала отправьте геопозицию или выберите город.")
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "📅 Прогноз на сегодня")
async def handle_today_forecast(message: types.Message):
    """Обработчик кнопки 'Прогноз на сегодня'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        current_city = data.get('city')
        await message.answer(f"🔍 Запрашиваю прогноз для города: {current_city}")
        
        processing_msg = await message.answer("⏳ Получаю прогноз на сегодня...")
        
        try:
            if data.get('lat') and data.get('lon'):
                success, forecast_data = await weather_service.get_forecast_by_coords(data['lat'], data['lon'])
            elif data.get('city'):
                success, forecast_data = await weather_service.get_forecast(data['city'])
            else:
                await message.answer("❌ Сначала отправьте геопозицию или выберите город.")
                return
            
            if success:
                forecast_message = weather_service.format_today_forecast(forecast_data)
                await message.answer(forecast_message, parse_mode="Markdown")
            else:
                await message.answer(forecast_data)  # forecast_data содержит сообщение об ошибке
                
        except Exception as e:
            logger.error(f"Ошибка получения прогноза на сегодня: {e}")
            await message.answer("❌ Ошибка получения прогноза")
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "⏰ Почасовой прогноз")
async def handle_hourly_forecast(message: types.Message):
    """Обработчик кнопки 'Почасовой прогноз'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        processing_msg = await message.answer("⏳ Получаю почасовой прогноз...")
        
        try:
            if data.get('lat') and data.get('lon'):
                success, forecast_data = await weather_service.get_hourly_forecast_by_coords(data['lat'], data['lon'])
            elif data.get('city'):
                success, forecast_data = await weather_service.get_hourly_forecast(data['city'])
            else:
                await message.answer("❌ Сначала отправьте геопозицию или выберите город.")
                return
            
            if success:
                forecast_message = weather_service.format_hourly_forecast(forecast_data)
                await message.answer(forecast_message, parse_mode="Markdown")
            else:
                await message.answer(forecast_data)  # forecast_data содержит сообщение об ошибке
                
        except Exception as e:
            logger.error(f"Ошибка получения почасового прогноза: {e}")
            await message.answer(MESSAGES['weather_error'])
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "🌅 Погода завтра")
async def handle_tomorrow_weather(message: types.Message):
    """Обработчик кнопки 'Погода завтра'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        processing_msg = await message.answer("⏳ Получаю прогноз на завтра...")
        
        try:
            if data.get('lat') and data.get('lon'):
                success, forecast_data = await weather_service.get_forecast_by_coords(data['lat'], data['lon'])
            elif data.get('city'):
                success, forecast_data = await weather_service.get_forecast(data['city'])
            else:
                await message.answer("❌ Сначала отправьте геопозицию или выберите город.")
                return
            
            if success:
                forecast_message = weather_service.format_tomorrow_forecast(forecast_data)
                await message.answer(forecast_message, parse_mode="Markdown")
            else:
                await message.answer(forecast_data)  # forecast_data содержит сообщение об ошибке
                
        except Exception as e:
            logger.error(f"Ошибка получения прогноза на завтра: {e}")
            await message.answer(MESSAGES['weather_error'])
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "📅 Прогноз на 6 дней")
async def handle_week_weather(message: types.Message):
    """Обработчик кнопки 'Прогноз на 6 дней'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        processing_msg = await message.answer("⏳ Получаю прогноз на 6 дней...")
        
        try:
            if data.get('lat') and data.get('lon'):
                success, forecast_data = await weather_service.get_forecast_by_coords(data['lat'], data['lon'])
            elif data.get('city'):
                success, forecast_data = await weather_service.get_forecast(data['city'])
            else:
                await message.answer("❌ Сначала отправьте геопозицию или выберите город.")
                return
            
            if success:
                forecast_message = weather_service.format_week_forecast(forecast_data)
                await message.answer(forecast_message, parse_mode="Markdown")
            else:
                await message.answer(forecast_data)  # forecast_data содержит сообщение об ошибке
                
        except Exception as e:
            logger.error(f"Ошибка получения прогноза на 6 дней: {e}")
            await message.answer(MESSAGES['weather_error'])
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "⭐ Избранные города")
async def handle_favorites(message: types.Message):
    """Обработчик кнопки 'Избранные города'"""
    user_id = message.from_user.id
    
    if user_id not in user_favorites or not user_favorites[user_id]:
        # Если нет избранных городов, показываем кнопку для добавления
        keyboard = types.InlineKeyboardMarkup()
        keyboard.add(types.InlineKeyboardButton("➕ Добавить новый город в избранное", callback_data="add_new_favorite"))
        
        await message.answer("⭐ У вас пока нет избранных городов.\n\nДобавить город в избранное можно после получения погоды - нажмите кнопку '⭐ Добавить в избранное'", reply_markup=keyboard)
        return
    
    favorites = user_favorites[user_id]
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    # Получаем текущий активный город
    current_city = None
    if user_id in user_data:
        current_city = user_data[user_id].get('city')
    
    for city in favorites:
        # Показываем галочку для активного города
        if city == current_city:
            keyboard.add(types.InlineKeyboardButton(f"✅ {city} (активный)", callback_data=f"favorite_{city}"))
        else:
            keyboard.add(types.InlineKeyboardButton(f"🌤️ {city}", callback_data=f"favorite_{city}"))
    
    # Добавляем кнопки управления
    keyboard.add(types.InlineKeyboardButton("➕ Добавить новый город в избранное", callback_data="add_new_favorite"))
    keyboard.add(types.InlineKeyboardButton("🗑️ Очистить избранное", callback_data="favorites_clear"))
    
    # Формируем сообщение с информацией о текущем активном городе
    message_text = "⭐ Ваши избранные города:"
    if current_city:
        message_text += f"\n\n📍 Текущий активный город: *{current_city}*"
        message_text += "\n💡 Выберите город, чтобы сделать его активным"
    else:
        message_text += "\n\n💡 Выберите город, чтобы сделать его активным"
    
    await message.answer(message_text, reply_markup=keyboard, parse_mode="Markdown")

@dp.message_handler(lambda message: message.text == "🔔 Мои уведомления")
async def handle_notifications(message: types.Message):
    """Обработчик кнопки 'Мои уведомления'"""
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    # Умные уведомления
    keyboard.row(
        types.InlineKeyboardButton("🌧️ О дожде", callback_data="smart_rain"),
        types.InlineKeyboardButton("🔥 О жаре", callback_data="smart_heat")
    )
    keyboard.row(
        types.InlineKeyboardButton("❄️ О холоде", callback_data="smart_cold"),
        types.InlineKeyboardButton("💨 О ветре", callback_data="smart_wind")
    )
    keyboard.row(
        types.InlineKeyboardButton("⛈️ О грозе", callback_data="smart_storm"),
        types.InlineKeyboardButton("🌫️ О тумане", callback_data="smart_fog")
    )
    
    # Обычные уведомления
    keyboard.row(types.InlineKeyboardButton("⏰ Обычные уведомления", callback_data="regular_notifications"))
    keyboard.row(types.InlineKeyboardButton("📋 Мои настройки", callback_data="notification_settings"))
    keyboard.row(types.InlineKeyboardButton("🔕 Отключить все", callback_data="notify_off"))
    
    await message.answer("🔔 *Умные уведомления*\n\nВыберите тип уведомлений:", reply_markup=keyboard, parse_mode="Markdown")

@dp.message_handler(lambda message: message.text == "💡 Рекомендации")
async def handle_recommendations(message: types.Message):
    """Обработчик кнопки 'Рекомендации'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        
        if data.get('lat') and data.get('lon'):
            success, weather_data = await weather_service.get_weather_by_coords(data['lat'], data['lon'])
        elif data.get('city'):
            success, weather_data = await weather_service.get_weather(data['city'])
        else:
            await message.answer("❌ Сначала отправьте геопозицию или выберите город.")
            return
        
        if success:
            temp = weather_data['main']['temp']
            weather_main = weather_data['weather'][0]['main']
            wind_speed = weather_data['wind']['speed']
            
            # Получаем рекомендации
            clothing = weather_service.get_clothing_recommendation(temp, weather_main)
            activity = weather_service.get_activity_recommendation(temp, weather_main, wind_speed)
            
            # Проверяем погодные предупреждения
            alerts = weather_service.check_weather_alerts(weather_data)
            alerts_text = weather_service.format_weather_alerts(alerts)
            
            recommendations = f"""
💡 *Персональные рекомендации*

👕 *Что надеть:*
{clothing}

🏃 *Чем заняться:*
{activity}

{alerts_text}
            """.strip()
            
            await message.answer(recommendations, parse_mode="Markdown")
        else:
            await message.answer(weather_data)  # weather_data содержит сообщение об ошибке
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "🌍 Изменить место")
async def handle_change_location(message: types.Message):
    """Обработчик кнопки 'Изменить место'"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    keyboard.add(types.KeyboardButton("📍 Моя геолокация", request_location=True))
    keyboard.add(types.KeyboardButton("🏙️ Ввести город вручную"))
    keyboard.add(types.KeyboardButton("🔙 Назад"))
    
    await message.answer("🌍 Выберите способ изменения местоположения:", reply_markup=keyboard)

@dp.message_handler(lambda message: message.text == "🏙️ Ввести город вручную")
async def handle_manual_city(message: types.Message):
    """Обработчик кнопки 'Ввести город вручную'"""
    await message.answer("🏙️ Введите название города:")

@dp.message_handler(lambda message: message.text == "📍 Моя геолокация")
async def handle_my_location(message: types.Message):
    """Обработчик кнопки 'Моя геолокация'"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    keyboard.add(types.KeyboardButton("📍 Отправить геопозицию", request_location=True))
    
    await message.answer(
        "📍 Отправьте свою геопозицию, чтобы узнать погоду в вашем месте!",
        reply_markup=keyboard
    )

@dp.message_handler(lambda message: message.text == "🔙 Назад")
async def handle_back(message: types.Message):
    """Обработчик кнопки 'Назад'"""
    await show_main_menu(message)

@dp.callback_query_handler(lambda c: c.data.startswith('notify_'))
async def handle_notification_callback(callback_query: types.CallbackQuery):
    """Обработчик callback для уведомлений"""
    data = callback_query.data
    user_id = callback_query.from_user.id
    
    if data == "notify_off":
        # Отключаем все уведомления
        if user_id in user_notifications:
            del user_notifications[user_id]
        await callback_query.message.answer("🔕 Уведомления отключены.")
    
    elif data == "notify_custom":
        # Запрашиваем ручной ввод времени
        await callback_query.message.answer("⏰ Введите время в формате ЧЧ:ММ (например, 14:30):")
    
    elif data == "notify_list":
        # Показываем список уведомлений
        if user_id in user_notifications and user_notifications[user_id]:
            notifications = user_notifications[user_id]
            message = "🔔 *Ваши уведомления:*\n\n"
            
            if isinstance(notifications, list):
                for time in notifications:
                    message += f"⏰ {time}\n"
            elif isinstance(notifications, dict) and 'times' in notifications:
                for time in notifications['times']:
                    message += f"⏰ {time}\n"
            else:
                message += "Нет уведомлений"
                
            await callback_query.message.answer(message, parse_mode="Markdown")
        else:
            await callback_query.message.answer("🔕 У вас нет активных уведомлений.")
    
    else:
        # Добавляем уведомление на выбранное время
        time = data.replace('notify_', '')
        
        if user_id not in user_notifications:
            user_notifications[user_id] = {'times': [], 'smart': []}
        
        # Если user_notifications[user_id] является списком, преобразуем его
        if isinstance(user_notifications[user_id], list):
            old_times = user_notifications[user_id]
            user_notifications[user_id] = {'times': old_times, 'smart': []}
        
        # Убеждаемся, что есть ключ 'times'
        if 'times' not in user_notifications[user_id]:
            user_notifications[user_id]['times'] = []
        
        if time not in user_notifications[user_id]['times']:
            user_notifications[user_id]['times'].append(time)
            await callback_query.message.answer(f"✅ Уведомление добавлено на {time}")
        else:
            await callback_query.message.answer(f"⚠️ Уведомление на {time} уже существует")
    
    await callback_query.answer()

@dp.callback_query_handler(lambda c: c.data.startswith('smart_'))
async def handle_smart_notifications(callback_query: types.CallbackQuery):
    """Обработчик умных уведомлений"""
    data = callback_query.data
    user_id = callback_query.from_user.id
    
    notification_types = {
        'smart_rain': {'icon': '🌧️', 'name': 'Уведомления о дожде', 'desc': 'Получайте предупреждения о дожде, снеге и других осадках'},
        'smart_heat': {'icon': '🔥', 'name': 'Уведомления о жаре', 'desc': 'Предупреждения о высокой температуре'},
        'smart_cold': {'icon': '❄️', 'name': 'Уведомления о холоде', 'desc': 'Предупреждения о низкой температуре'},
        'smart_wind': {'icon': '💨', 'name': 'Уведомления о ветре', 'desc': 'Предупреждения о сильном ветре'},
        'smart_storm': {'icon': '⛈️', 'name': 'Уведомления о грозе', 'desc': 'Предупреждения о грозе и шторме'},
        'smart_fog': {'icon': '🌫️', 'name': 'Уведомления о тумане', 'desc': 'Предупреждения о тумане и плохой видимости'}
    }
    
    if data in notification_types:
        notification = notification_types[data]
        
        # Инициализируем структуру данных пользователя
        if user_id not in user_notifications:
            user_notifications[user_id] = {}
        
        # Если user_notifications[user_id] является списком, преобразуем его в словарь
        if isinstance(user_notifications[user_id], list):
            old_times = user_notifications[user_id]
            user_notifications[user_id] = {'times': old_times, 'smart': []}
        
        # Убеждаемся, что есть ключ 'smart'
        if 'smart' not in user_notifications[user_id]:
            user_notifications[user_id]['smart'] = []
        
        if data not in user_notifications[user_id]['smart']:
            user_notifications[user_id]['smart'].append(data)
            await callback_query.message.answer(f"✅ {notification['icon']} {notification['name']} включены!")
        else:
            await callback_query.message.answer(f"⚠️ {notification['icon']} {notification['name']} уже включены")
    
    await callback_query.answer()

@dp.callback_query_handler(lambda c: c.data == "regular_notifications")
async def handle_regular_notifications(callback_query: types.CallbackQuery):
    """Обработчик обычных уведомлений"""
    keyboard = types.InlineKeyboardMarkup(row_width=4)
    
    # Добавляем кнопки для каждого часа
    hours = []
    for hour in range(24):
        time_str = f"{hour:02d}:00"
        hours.append(types.InlineKeyboardButton(f"⏰ {time_str}", callback_data=f"notify_{time_str}"))
    
    # Разбиваем на строки по 4 кнопки
    for i in range(0, len(hours), 4):
        keyboard.row(*hours[i:i+4])
    
    # Добавляем кнопки для ручного ввода и просмотра
    keyboard.row(
        types.InlineKeyboardButton("✏️ Ввести время", callback_data="notify_custom"),
        types.InlineKeyboardButton("📋 Мои уведомления", callback_data="notify_list")
    )
    keyboard.row(types.InlineKeyboardButton("🔕 Отключить все", callback_data="notify_off"))
    keyboard.row(types.InlineKeyboardButton("🔙 Назад", callback_data="back_to_notifications"))
    
    await callback_query.message.edit_text(
        "⏰ *Обычные уведомления*\n\nВыберите время для ежедневных прогнозов:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

@dp.callback_query_handler(lambda c: c.data == "notification_settings")
async def handle_notification_settings(callback_query: types.CallbackQuery):
    """Обработчик настроек уведомлений"""
    user_id = callback_query.from_user.id
    
    settings_text = "📋 *Ваши настройки уведомлений:*\n\n"
    
    if user_id in user_notifications:
        settings = user_notifications[user_id]
        
        # Обрабатываем умные уведомления
        if isinstance(settings, dict) and 'smart' in settings and settings['smart']:
            settings_text += "🔔 *Умные уведомления:*\n"
            for smart_type in settings['smart']:
                if smart_type == 'smart_rain':
                    settings_text += "🌧️ О дожде\n"
                elif smart_type == 'smart_heat':
                    settings_text += "🔥 О жаре\n"
                elif smart_type == 'smart_cold':
                    settings_text += "❄️ О холоде\n"
                elif smart_type == 'smart_wind':
                    settings_text += "💨 О ветре\n"
                elif smart_type == 'smart_storm':
                    settings_text += "⛈️ О грозе\n"
                elif smart_type == 'smart_fog':
                    settings_text += "🌫️ О тумане\n"
            settings_text += "\n"
        
        # Обрабатываем обычные уведомления
        if isinstance(settings, list) and settings:
            settings_text += "⏰ *Обычные уведомления:*\n"
            for time in settings:
                settings_text += f"⏰ {time}\n"
        elif isinstance(settings, dict) and 'times' in settings and settings['times']:
            settings_text += "⏰ *Обычные уведомления:*\n"
            for time in settings['times']:
                settings_text += f"⏰ {time}\n"
        else:
            settings_text += "⏰ Обычные уведомления: не настроены\n"
    else:
        settings_text += "🔕 Уведомления не настроены"
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton("🔙 Назад", callback_data="back_to_notifications"))
    
    await callback_query.message.edit_text(settings_text, reply_markup=keyboard, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "back_to_notifications")
async def handle_back_to_notifications(callback_query: types.CallbackQuery):
    """Возврат к меню уведомлений"""
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    # Умные уведомления
    keyboard.row(
        types.InlineKeyboardButton("🌧️ О дожде", callback_data="smart_rain"),
        types.InlineKeyboardButton("🔥 О жаре", callback_data="smart_heat")
    )
    keyboard.row(
        types.InlineKeyboardButton("❄️ О холоде", callback_data="smart_cold"),
        types.InlineKeyboardButton("💨 О ветре", callback_data="smart_wind")
    )
    keyboard.row(
        types.InlineKeyboardButton("⛈️ О грозе", callback_data="smart_storm"),
        types.InlineKeyboardButton("🌫️ О тумане", callback_data="smart_fog")
    )
    
    # Обычные уведомления
    keyboard.row(types.InlineKeyboardButton("⏰ Обычные уведомления", callback_data="regular_notifications"))
    keyboard.row(types.InlineKeyboardButton("📋 Мои настройки", callback_data="notification_settings"))
    keyboard.row(types.InlineKeyboardButton("🔕 Отключить все", callback_data="notify_off"))
    
    await callback_query.message.edit_text(
        "🔔 *Умные уведомления*\n\nВыберите тип уведомлений:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

@dp.callback_query_handler(lambda c: c.data.startswith('favorite_') or c.data == "favorites_clear")
async def handle_favorite_callback(callback_query: types.CallbackQuery):
    """Обработчик callback для избранных городов"""
    data = callback_query.data
    user_id = callback_query.from_user.id
    
    if data == "favorites_clear":
        # Очищаем избранное
        if user_id in user_favorites:
            del user_favorites[user_id]
        await callback_query.message.answer("🗑️ Избранные города очищены")
    
    elif data.startswith("favorite_"):
        # Выбираем город из избранного и делаем его активным
        city = data.replace('favorite_', '')
        
        # Обновляем активный город пользователя
        if user_id not in user_data:
            user_data[user_id] = {}
        
        user_data[user_id].update({
            'city': city,
            'lat': None,
            'lon': None
        })
        
        # Показываем подтверждение
        await callback_query.message.answer(f"✅ Активный город изменен на: *{city}*", parse_mode="Markdown")
        
        # Обновляем сообщение с избранными городами
        await update_favorites_message(callback_query.message, user_id)
        
        # Показываем главное меню
        await show_main_menu(callback_query.message)
    
    await callback_query.answer()

@dp.callback_query_handler(lambda c: c.data == "add_new_favorite")
async def handle_add_new_favorite(callback_query: types.CallbackQuery):
    """Обработчик добавления нового города в избранное"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    keyboard.add(types.KeyboardButton("📍 Моя геолокация", request_location=True))
    keyboard.add(types.KeyboardButton("🏙️ Ввести город вручную"))
    keyboard.add(types.KeyboardButton("🔙 Назад"))
    
    await callback_query.message.answer(
        "➕ *Добавить новый город в избранное*\n\n"
        "Выберите способ добавления города:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
    
    await callback_query.answer()

@dp.callback_query_handler(lambda c: c.data == "add_to_favorites")
async def handle_add_to_favorites(callback_query: types.CallbackQuery):
    """Обработчик добавления города в избранное"""
    user_id = callback_query.from_user.id
    
    if user_id in user_data:
        data = user_data[user_id]
        
        # Получаем название города
        city_name = data.get('city')
        
        if city_name:
            if user_id not in user_favorites:
                user_favorites[user_id] = []
            
            if city_name not in user_favorites[user_id]:
                user_favorites[user_id].append(city_name)
                await callback_query.answer(f"⭐ '{city_name}' добавлен в избранное!")
            else:
                await callback_query.answer(f"⚠️ '{city_name}' уже в избранном")
        else:
            await callback_query.answer("❌ Сначала выберите город или отправьте геопозицию")
    else:
        await callback_query.answer("❌ Сначала выберите город")

@dp.message_handler(lambda message: re.match(r'^\d{1,2}:\d{2}$', message.text))
async def handle_custom_time(message: types.Message):
    """Обработчик ручного ввода времени"""
    time_str = message.text.strip()
    
    # Проверяем формат времени
    if not re.match(r'^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$', time_str):
        await message.answer("❌ Неверный формат времени. Используйте формат ЧЧ:ММ (например, 14:30)")
        return
    
    user_id = message.from_user.id
    if user_id not in user_notifications:
        user_notifications[user_id] = {'times': [], 'smart': []}
    
    # Если user_notifications[user_id] является списком, преобразуем его
    if isinstance(user_notifications[user_id], list):
        old_times = user_notifications[user_id]
        user_notifications[user_id] = {'times': old_times, 'smart': []}
    
    # Убеждаемся, что есть ключ 'times'
    if 'times' not in user_notifications[user_id]:
        user_notifications[user_id]['times'] = []
    
    if time_str not in user_notifications[user_id]['times']:
        user_notifications[user_id]['times'].append(time_str)
        await message.answer(f"✅ Уведомление добавлено на {time_str}")
    else:
        await message.answer(f"⚠️ Уведомление на {time_str} уже существует")

@dp.message_handler(lambda message: message.text and not message.text.startswith('/') and not message.text in [
    "🌤️ Погода сейчас", "📅 Прогноз на сегодня", "⏰ Почасовой прогноз", "🌅 Погода завтра", "📅 Прогноз на 6 дней", 
    "⭐ Избранные города", "💡 Рекомендации", "🌞 UV индекс", "🌬️ Качество воздуха", "📊 Детальная информация",
    "🔔 Мои уведомления", "🌍 Изменить место", "📍 Моя геолокация", 
    "🏙️ Ввести город вручную", "🔙 Назад"
] and not re.match(r'^\d{1,2}:\d{2}$', message.text))
async def handle_city_message(message: types.Message):
    """Обработчик текстовых сообщений (названия городов)"""
    city = message.text.strip()
    
    # Сохраняем город в данных пользователя
    user_id = message.from_user.id
    if user_id not in user_data:
        user_data[user_id] = {}
    
    user_data[user_id].update({
        'city': city,
        'lat': None,
        'lon': None
    })

    # Логируем поиск города
    try:
        await db.log_user_activity(
            user_id=user_id,
            action='city_search',
            city=city,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name,
        )
    except Exception:
        pass
    
    await process_weather_request(message, city)

@dp.message_handler(lambda message: message.text == "🌞 UV индекс")
async def handle_uv_index(message: types.Message):
    """Обработчик кнопки 'UV индекс'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        
        if data.get('lat') and data.get('lon'):
            # Есть координаты - используем их
            lat, lon = data['lat'], data['lon']
        elif data.get('city'):
            # Есть только город - получаем координаты
            processing_msg = await message.answer("⏳ Получаю координаты города...")
            try:
                success, coords_data = await weather_service.get_coordinates_by_city(data['city'])
                if success:
                    lat, lon = coords_data['lat'], coords_data['lon']
                    try:
                        await bot.delete_message(message.chat.id, processing_msg.message_id)
                    except:
                        pass
                else:
                    await message.answer(coords_data)  # coords_data содержит сообщение об ошибке
                    return
            except Exception as e:
                logger.error(f"Ошибка получения координат: {e}")
                await message.answer("❌ Ошибка получения координат")
                return
        else:
            await message.answer("❌ Для получения UV индекса нужна геопозиция или город. Отправьте геопозицию или выберите город.")
            return
        
        # Получаем UV индекс
        processing_msg = await message.answer("⏳ Получаю UV индекс...")
        try:
            success, uv_data = await weather_service.get_uv_index(lat, lon)
            
            if success:
                uv_message = weather_service.format_uv_index(uv_data)
                await message.answer(uv_message, parse_mode="Markdown")
            else:
                await message.answer(uv_data)  # uv_data содержит сообщение об ошибке
                
        except Exception as e:
            logger.error(f"Ошибка получения UV индекса: {e}")
            await message.answer("❌ Ошибка получения UV индекса")
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "🌬️ Качество воздуха")
async def handle_air_quality(message: types.Message):
    """Обработчик кнопки 'Качество воздуха'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        
        if data.get('lat') and data.get('lon'):
            # Есть координаты - используем их
            lat, lon = data['lat'], data['lon']
        elif data.get('city'):
            # Есть только город - получаем координаты
            processing_msg = await message.answer("⏳ Получаю координаты города...")
            try:
                success, coords_data = await weather_service.get_coordinates_by_city(data['city'])
                if success:
                    lat, lon = coords_data['lat'], coords_data['lon']
                    try:
                        await bot.delete_message(message.chat.id, processing_msg.message_id)
                    except:
                        pass
                else:
                    await message.answer(coords_data)  # coords_data содержит сообщение об ошибке
                    return
            except Exception as e:
                logger.error(f"Ошибка получения координат: {e}")
                await message.answer("❌ Ошибка получения координат")
                return
        else:
            await message.answer("❌ Для получения качества воздуха нужна геопозиция или город. Отправьте геопозицию или выберите город.")
            return
        
        # Получаем качество воздуха
        processing_msg = await message.answer("⏳ Получаю данные о качестве воздуха...")
        try:
            success, air_data = await weather_service.get_air_quality(lat, lon)
            
            if success:
                air_message = weather_service.format_air_quality(air_data)
                await message.answer(air_message, parse_mode="Markdown")
            else:
                await message.answer(air_data)  # air_data содержит сообщение об ошибке
                
        except Exception as e:
            logger.error(f"Ошибка получения качества воздуха: {e}")
            await message.answer("❌ Ошибка получения качества воздуха")
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

@dp.message_handler(lambda message: message.text == "📊 Детальная информация")
async def handle_detailed_info(message: types.Message):
    """Обработчик кнопки 'Детальная информация'"""
    user_id = message.from_user.id
    if user_id in user_data:
        data = user_data[user_id]
        
        if data.get('lat') and data.get('lon'):
            # Есть координаты - используем их
            lat, lon = data['lat'], data['lon']
        elif data.get('city'):
            # Есть только город - получаем координаты
            processing_msg = await message.answer("⏳ Получаю координаты города...")
            try:
                success, coords_data = await weather_service.get_coordinates_by_city(data['city'])
                if success:
                    lat, lon = coords_data['lat'], coords_data['lon']
                    try:
                        await bot.delete_message(message.chat.id, processing_msg.message_id)
                    except:
                        pass
                else:
                    await message.answer(coords_data)  # coords_data содержит сообщение об ошибке
                    return
            except Exception as e:
                logger.error(f"Ошибка получения координат: {e}")
                await message.answer("❌ Ошибка получения координат")
                return
        else:
            await message.answer("❌ Для получения детальной информации нужна геопозиция или город. Отправьте геопозицию или выберите город.")
            return
        
        # Получаем детальную информацию
        processing_msg = await message.answer("⏳ Получаю детальную информацию...")
        try:
            # Получаем все данные
            weather_success, weather_data = await weather_service.get_weather_by_coords(lat, lon)
            uv_success, uv_data = await weather_service.get_uv_index(lat, lon)
            air_success, air_data = await weather_service.get_air_quality(lat, lon)
            
            detailed_message = "📊 *Детальная информация о погоде*\n\n"
            
            if weather_success and weather_data:
                try:
                    temp = weather_data.get('main', {}).get('temp', 0)
                    weather_main = weather_data.get('weather', [{}])[0].get('main', 'Unknown')
                    wind_speed = weather_data.get('wind', {}).get('speed', 0)
                    
                    # Добавляем рекомендации
                    clothing = weather_service.get_clothing_recommendation(temp, weather_main)
                    activity = weather_service.get_activity_recommendation(temp, weather_main, wind_speed)
                    
                    detailed_message += f"🌡️ *Температура:* {round(temp)}°C\n"
                    detailed_message += f"💨 *Ветер:* {round(wind_speed)} м/с\n\n"
                    detailed_message += f"👕 *Рекомендации по одежде:*\n{clothing}\n\n"
                    detailed_message += f"🏃 *Рекомендации по активности:*\n{activity}\n\n"
                except Exception as e:
                    logger.error(f"Ошибка обработки данных погоды: {e}")
                    detailed_message += "❌ Ошибка получения данных о погоде\n\n"
            
            if uv_success and uv_data:
                try:
                    uv_value = uv_data.get('value', 0)
                    uv_tips = weather_service.get_uv_protection_tips(uv_value)
                    detailed_message += f"🌞 *UV индекс:* {uv_value}\n{uv_tips}\n\n"
                except Exception as e:
                    logger.error(f"Ошибка обработки UV данных: {e}")
                    detailed_message += "❌ Ошибка получения UV индекса\n\n"
            
            if air_success and air_data:
                try:
                    aqi = air_data.get('list', [{}])[0].get('main', {}).get('aqi', 0)
                    air_tips = weather_service.get_air_quality_tips(aqi)
                    detailed_message += f"🌬️ *Качество воздуха:* {aqi}/5\n{air_tips}\n\n"
                except Exception as e:
                    logger.error(f"Ошибка обработки данных качества воздуха: {e}")
                    detailed_message += "❌ Ошибка получения данных о качестве воздуха\n\n"
            
            if not weather_success and not uv_success and not air_success:
                detailed_message += "❌ Не удалось получить данные"
            elif detailed_message == "📊 *Детальная информация о погоде*\n\n":
                detailed_message += "⚠️ Частично удалось получить данные"
            
            await message.answer(detailed_message, parse_mode="Markdown")
            
        except Exception as e:
            logger.error(f"Ошибка получения детальной информации: {e}")
            await message.answer("❌ Ошибка получения детальной информации")
        finally:
            try:
                await bot.delete_message(message.chat.id, processing_msg.message_id)
            except:
                pass
    else:
        await message.answer("❌ Сначала отправьте геопозицию или выберите город.")

async def show_main_menu(message: types.Message):
    """Показывает главное меню с кнопками"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row("🌤️ Погода сейчас", "📅 Прогноз на сегодня")
    keyboard.row("⏰ Почасовой прогноз", "🌅 Погода завтра")
    keyboard.row("📅 Прогноз на 6 дней", "⭐ Избранные города")
    keyboard.row("💡 Рекомендации", "🌞 UV индекс")
    keyboard.row("🌬️ Качество воздуха", "📊 Детальная информация")
    keyboard.row("🔔 Мои уведомления", "🌍 Изменить место")
    
    await message.answer("📍 Выберите действие:", reply_markup=keyboard, parse_mode="Markdown")

async def show_main_menu_after_weather(message: types.Message):
    """Показывает главное меню после получения погоды"""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row("🌤️ Погода сейчас", "📅 Прогноз на сегодня")
    keyboard.row("⏰ Почасовой прогноз", "🌅 Погода завтра")
    keyboard.row("📅 Прогноз на 6 дней", "⭐ Избранные города")
    keyboard.row("💡 Рекомендации", "🌞 UV индекс")
    keyboard.row("🌬️ Качество воздуха", "📊 Детальная информация")
    keyboard.row("🔔 Мои уведомления", "🌍 Изменить место")
    
    await message.answer("📍 Погода получена! Выберите действие:", reply_markup=keyboard, parse_mode="Markdown")

async def show_weather_menu(message: types.Message):
    """Показывает меню после получения погоды с кнопкой добавления в избранное"""
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton("⭐ Добавить в избранное", callback_data="add_to_favorites"))
    
    await message.answer("💡 Хотите добавить этот город в избранное?", reply_markup=keyboard)

async def update_favorites_message(message: types.Message, user_id: int):
    """Обновляет сообщение с избранными городами"""
    if user_id not in user_favorites or not user_favorites[user_id]:
        return
    
    favorites = user_favorites[user_id]
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    # Получаем текущий активный город
    current_city = None
    if user_id in user_data:
        current_city = user_data[user_id].get('city')
    
    for city in favorites:
        # Показываем галочку для активного города
        if city == current_city:
            keyboard.add(types.InlineKeyboardButton(f"✅ {city} (активный)", callback_data=f"favorite_{city}"))
        else:
            keyboard.add(types.InlineKeyboardButton(f"🌤️ {city}", callback_data=f"favorite_{city}"))
    
    # Добавляем кнопки управления
    keyboard.add(types.InlineKeyboardButton("➕ Добавить новый город в избранное", callback_data="add_new_favorite"))
    keyboard.add(types.InlineKeyboardButton("🗑️ Очистить избранное", callback_data="favorites_clear"))
    
    # Формируем сообщение с информацией о текущем активном городе
    message_text = "⭐ Ваши избранные города:"
    if current_city:
        message_text += f"\n\n📍 Текущий активный город: *{current_city}*"
        message_text += "\n💡 Выберите город, чтобы сделать его активным"
    else:
        message_text += "\n\n💡 Выберите город, чтобы сделать его активным"
    
    try:
        await message.edit_text(message_text, reply_markup=keyboard, parse_mode="Markdown")
    except:
        # Если не удалось обновить, отправляем новое сообщение
        await message.answer(message_text, reply_markup=keyboard, parse_mode="Markdown")

async def process_weather_request(message: types.Message, city: str):
    """Обрабатывает запрос на получение погоды"""
    # Отправляем сообщение о начале обработки
    processing_msg = await message.answer("⏳ Получаю погоду...")
    
    try:
        # Получаем погоду
        success, data = await weather_service.get_weather(city)
        
        if success:
            # Сохраняем город как текущий активный город
            user_id = message.from_user.id
            if user_id not in user_data:
                user_data[user_id] = {}
            
            user_data[user_id].update({
                'city': city,
                'lat': None,
                'lon': None
            })
            
            # Форматируем и отправляем результат
            weather_message = weather_service.format_weather_message(data)
            await message.answer(weather_message, parse_mode="Markdown")
            
            # Показываем главное меню
            await show_main_menu_after_weather(message)
            
            # Показываем кнопку добавления в избранное
            await show_weather_menu(message)
        else:
            # Отправляем сообщение об ошибке
            await message.answer(data)  # data содержит сообщение об ошибке
    
    except Exception as e:
        logger.error(f"Ошибка обработки запроса погоды: {e}")
        await message.answer("❌ Ошибка получения погоды")
    
    finally:
        # Удаляем сообщение о обработке
        try:
            await bot.delete_message(message.chat.id, processing_msg.message_id)
        except:
            pass

async def process_location_weather(message: types.Message, lat: float, lon: float):
    """Обрабатывает запрос на получение погоды по геопозиции"""
    # Отправляем сообщение о начале обработки
    processing_msg = await message.answer("⏳ Получаю погоду по геопозиции...")
    
    try:
        # Получаем погоду по координатам
        success, data = await weather_service.get_weather_by_coords(lat, lon)
        
        if success:
            # Сохраняем название города в данных пользователя
            user_id = message.from_user.id
            if user_id not in user_data:
                user_data[user_id] = {}
            
            user_data[user_id].update({
                'city': data['name'],
                'lat': lat,
                'lon': lon
            })
            
            # Форматируем и отправляем результат
            weather_message = weather_service.format_weather_message(data)
            await message.answer(weather_message, parse_mode="Markdown")
            
            # Показываем главное меню
            await show_main_menu_after_weather(message)
            
            # Показываем кнопку добавления в избранное
            await show_weather_menu(message)
        else:
            # Отправляем сообщение об ошибке
            await message.answer(data)  # data содержит сообщение об ошибке
    
    except Exception as e:
        logger.error(f"Ошибка обработки запроса погоды по геопозиции: {e}")
        await message.answer("❌ Ошибка получения погоды")
    
    finally:
        # Удаляем сообщение о обработке
        try:
            await bot.delete_message(message.chat.id, processing_msg.message_id)
        except:
            pass

async def main():
    """Главная функция"""
    logger.info("Запуск погодного бота...")

    # Подключаем базу данных
    await db.connect()
    # На всякий случай отключаем вебхук, чтобы исключить конфликт с long-polling
    try:
        await bot.delete_webhook(drop_pending_updates=True)
    except Exception as exc:
        logger.warning(f"Не удалось удалить вебхук: {exc}")
    
    # Запускаем планировщик уведомлений
    notification_scheduler.start()
    
    try:
        await dp.start_polling()
    except KeyboardInterrupt:
        logger.info("Бот остановлен")
        notification_scheduler.stop()
    except Exception as e:
        logger.error(f"Ошибка запуска бота: {e}")
        notification_scheduler.stop()

if __name__ == '__main__':
    asyncio.run(main()) 