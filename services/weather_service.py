import aiohttp
import asyncio
from config import WEATHER_API_KEY, MESSAGES
from datetime import datetime, timedelta

class WeatherService:
    def __init__(self):
        self.api_key = WEATHER_API_KEY
        self.base_url = "http://api.openweathermap.org/data/2.5" # Changed to base URL for different endpoints

    async def get_weather(self, city: str) -> tuple:
        try:
            params = {
                'q': city,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/weather", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    elif response.status == 404:
                        return False, MESSAGES['weather_not_found'].format(city=city)
                    else:
                        return False, MESSAGES['weather_error']
        except Exception as e:
            print(f"Ошибка получения погоды: {e}")
            return False, MESSAGES['weather_error']

    async def get_weather_by_coords(self, lat: float, lon: float) -> tuple:
        try:
            params = {
                'lat': lat,
                'lon': lon,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/weather", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    else:
                        return False, MESSAGES['weather_error']
        except Exception as e:
            print(f"Ошибка получения погоды по координатам: {e}")
            return False, MESSAGES['weather_error']

    async def get_forecast(self, city: str) -> tuple:
        try:
            params = {
                'q': city,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/forecast", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    elif response.status == 404:
                        return False, MESSAGES['weather_not_found'].format(city=city)
                    else:
                        return False, MESSAGES['weather_error']
        except Exception as e:
            print(f"Ошибка получения прогноза: {e}")
            return False, MESSAGES['weather_error']

    async def get_forecast_by_coords(self, lat: float, lon: float) -> tuple:
        try:
            params = {
                'lat': lat,
                'lon': lon,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/forecast", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    else:
                        return False, MESSAGES['weather_error']
        except Exception as e:
            print(f"Ошибка получения прогноза по координатам: {e}")
            return False, MESSAGES['weather_error']

    async def get_hourly_forecast(self, city: str) -> tuple:
        """Получает почасовой прогноз на 24 часа"""
        try:
            params = {
                'q': city,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/forecast", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    elif response.status == 404:
                        return False, MESSAGES['weather_not_found'].format(city=city)
                    else:
                        return False, MESSAGES['weather_error']
        except Exception as e:
            print(f"Ошибка получения почасового прогноза: {e}")
            return False, MESSAGES['weather_error']

    async def get_hourly_forecast_by_coords(self, lat: float, lon: float) -> tuple:
        """Получает почасовой прогноз по координатам"""
        try:
            params = {
                'lat': lat,
                'lon': lon,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/forecast", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    else:
                        return False, MESSAGES['weather_error']
        except Exception as e:
            print(f"Ошибка получения почасового прогноза по координатам: {e}")
            return False, MESSAGES['weather_error']

    def format_weather_message(self, data: dict) -> str:
        """
        Форматирует сообщение о текущей погоде с красивым оформлением
        """
        try:
            city_name = data['name']
            country = data['sys']['country']
            temp = round(data['main']['temp'])
            feels_like = round(data['main']['feels_like'])
            humidity = data['main']['humidity']
            pressure = round(data['main']['pressure'] * 0.750062)
            wind_speed = round(data['wind']['speed'])
            description = data['weather'][0]['description'].capitalize()
            weather_icon = self.get_weather_icon(data['weather'][0]['main'])

            message = f"""
{weather_icon} *Погода в {city_name}, {country}*

🌡️ *Температура:* {temp}°C
🌡️ *Ощущается как:* {feels_like}°C
💧 *Влажность:* {humidity}%
🌪️ *Ветер:* {wind_speed} м/с
🌡️ *Давление:* {pressure} мм рт.ст.

☁️ *Описание:* {description}

🕐 *Обновлено:* {self.get_current_time()}
            """.strip()
            return message
        except Exception as e:
            print(f"Ошибка форматирования погоды: {e}")
            return "❌ Ошибка форматирования данных о погоде"

    def format_hourly_forecast(self, data: dict) -> str:
        """
        Форматирует почасовой прогноз на 24 часа
        """
        try:
            from datetime import datetime
            
            city_name = data['city']['name']
            country = data['city']['country']
            
            message = f"""
⏰ *Почасовой прогноз на 24 часа*
📍 *Место:* {city_name}, {country}

            """.strip()
            
            # Берем прогнозы на следующие 24 часа (8 прогнозов по 3 часа)
            hourly_forecasts = data['list'][:8]
            
            for i, forecast in enumerate(hourly_forecasts):
                forecast_time = datetime.fromtimestamp(forecast['dt'])
                time_str = forecast_time.strftime("%H:%M")
                temp = round(forecast['main']['temp'])
                weather_icon = self.get_weather_icon(forecast['weather'][0]['main'])
                description = forecast['weather'][0]['description'].capitalize()
                wind_speed = round(forecast['wind']['speed'])
                
                message += f"\n{time_str} | {weather_icon} {temp}°C | 💨 {wind_speed} м/с | {description}"
            
            return message
            
        except Exception as e:
            print(f"Ошибка форматирования почасового прогноза: {e}")
            return "❌ Ошибка форматирования почасового прогноза"

    def format_today_forecast(self, data: dict) -> str:
        """
        Форматирует детальный прогноз на сегодня с красивым оформлением
        """
        try:
            from datetime import datetime, timedelta
            
            city_name = data['city']['name']
            country = data['city']['country']
            
            # Группируем прогнозы по времени суток
            morning_forecasts = []  # 06:00 - 11:59
            afternoon_forecasts = []  # 12:00 - 17:59
            evening_forecasts = []  # 18:00 - 23:59
            night_forecasts = []  # 00:00 - 05:59
            
            for item in data['list']:
                forecast_time = datetime.fromtimestamp(item['dt'])
                hour = forecast_time.hour
                
                if 6 <= hour < 12:
                    morning_forecasts.append(item)
                elif 12 <= hour < 18:
                    afternoon_forecasts.append(item)
                elif 18 <= hour < 24:
                    evening_forecasts.append(item)
                else:
                    night_forecasts.append(item)
            
            # Получаем средние значения для каждого времени суток
            def get_average_forecast(forecasts):
                if not forecasts:
                    return None
                
                avg_temp = sum(f['main']['temp'] for f in forecasts) / len(forecasts)
                avg_humidity = sum(f['main']['humidity'] for f in forecasts) / len(forecasts)
                avg_wind = sum(f['wind']['speed'] for f in forecasts) / len(forecasts)
                
                # Берем самое частое описание погоды
                weather_counts = {}
                for f in forecasts:
                    desc = f['weather'][0]['description']
                    weather_counts[desc] = weather_counts.get(desc, 0) + 1
                
                most_common_weather = max(weather_counts.items(), key=lambda x: x[1])[0]
                weather_main = forecasts[0]['weather'][0]['main']
                
                return {
                    'temp': round(avg_temp),
                    'humidity': round(avg_humidity),
                    'wind_speed': round(avg_wind, 1),
                    'description': most_common_weather.capitalize(),
                    'main': weather_main
                }
            
            message = f"""
🌍 *{city_name}*
🧭 *Сейчас {round(data['list'][0]['main']['temp'])}°С*
☁️ *{data['list'][0]['weather'][0]['description'].capitalize()}*
💨 *Ветер:* {round(data['list'][0]['wind']['speed'])} м/с
💧 *{data['list'][0]['main']['humidity']}%* | 🌡 *{round(data['list'][0]['main']['pressure'] * 0.750062)} мм рт. ст.*

⏳ *Прогноз на сегодня:*
            """.strip()
            
            # Добавляем прогнозы по времени суток
            if morning_forecasts:
                morning = get_average_forecast(morning_forecasts)
                if morning:
                    icon = self.get_weather_icon(morning['main'])
                    message += f"\n🌅 *Утром:* {morning['temp']}°С ({icon}{morning['description']})"
            
            if afternoon_forecasts:
                afternoon = get_average_forecast(afternoon_forecasts)
                if afternoon:
                    icon = self.get_weather_icon(afternoon['main'])
                    message += f"\n☀️ *Днём:* {afternoon['temp']}°С ({icon}{afternoon['description']})"
            
            if evening_forecasts:
                evening = get_average_forecast(evening_forecasts)
                if evening:
                    icon = self.get_weather_icon(evening['main'])
                    message += f"\n🌙 *Вечером:* {evening['temp']}°С ({icon}{evening['description']})"
            
            if night_forecasts:
                night = get_average_forecast(night_forecasts)
                if night:
                    icon = self.get_weather_icon(night['main'])
                    message += f"\n🌃 *Ночью:* {night['temp']}°С ({icon}{night['description']})"
            
            return message
            
        except Exception as e:
            print(f"Ошибка форматирования прогноза на сегодня: {e}")
            return "❌ Ошибка форматирования прогноза на сегодня"

    def format_tomorrow_forecast(self, data: dict) -> str:
        """
        Форматирует детальный прогноз на завтра с красивым оформлением
        """
        try:
            from datetime import datetime, timedelta
            
            # Получаем завтрашнюю дату
            tomorrow = datetime.now() + timedelta(days=1)
            tomorrow_date = tomorrow.strftime("%d.%m.%Y")
            
            city_name = data['city']['name']
            country = data['city']['country']
            
            # Фильтруем прогнозы на завтра
            tomorrow_forecasts = []
            for item in data['list']:
                forecast_time = datetime.fromtimestamp(item['dt'])
                if forecast_time.date() == tomorrow.date():
                    tomorrow_forecasts.append(item)
            
            if not tomorrow_forecasts:
                return "❌ Прогноз на завтра недоступен"
            
            # Группируем по времени суток
            day_forecasts = []  # 06:00 - 17:59
            night_forecasts = []  # 18:00 - 05:59
            
            for item in tomorrow_forecasts:
                forecast_time = datetime.fromtimestamp(item['dt'])
                hour = forecast_time.hour
                
                if 6 <= hour < 18:
                    day_forecasts.append(item)
                else:
                    night_forecasts.append(item)
            
            def get_average_forecast(forecasts):
                if not forecasts:
                    return None
                
                avg_temp = sum(f['main']['temp'] for f in forecasts) / len(forecasts)
                avg_humidity = sum(f['main']['humidity'] for f in forecasts) / len(forecasts)
                avg_wind = sum(f['wind']['speed'] for f in forecasts) / len(forecasts)
                avg_pressure = sum(f['main']['pressure'] for f in forecasts) / len(forecasts)
                
                # Берем самое частое описание погоды
                weather_counts = {}
                for f in forecasts:
                    desc = f['weather'][0]['description']
                    weather_counts[desc] = weather_counts.get(desc, 0) + 1
                
                most_common_weather = max(weather_counts.items(), key=lambda x: x[1])[0]
                weather_main = forecasts[0]['weather'][0]['main']
                
                return {
                    'temp': round(avg_temp),
                    'humidity': round(avg_humidity),
                    'wind_speed': round(avg_wind, 2),
                    'pressure': round(avg_pressure * 0.750062),
                    'description': most_common_weather.capitalize(),
                    'main': weather_main
                }
            
            message = f"""
🌤️ *Погода завтра ({tomorrow_date}):*
📍 *Место:* {city_name}, {country}

            """.strip()
            
            # Прогноз на день
            if day_forecasts:
                day = get_average_forecast(day_forecasts)
                if day:
                    icon = self.get_weather_icon(day['main'])
                    message += f"\n☀️ *Днём {day['temp']}°С*"
                    message += f"\n{icon} *{day['description']}*"
            
            # Прогноз на ночь
            if night_forecasts:
                night = get_average_forecast(night_forecasts)
                if night:
                    icon = self.get_weather_icon(night['main'])
                    message += f"\n\n🌃 *Ночью {night['temp']}°С*"
                    message += f"\n{icon} *{night['description']}*"
            
            # Общие параметры (берем средние за день)
            if day_forecasts or night_forecasts:
                all_forecasts = day_forecasts + night_forecasts
                avg_wind = sum(f['wind']['speed'] for f in all_forecasts) / len(all_forecasts)
                avg_humidity = sum(f['main']['humidity'] for f in all_forecasts) / len(all_forecasts)
                avg_pressure = sum(f['main']['pressure'] for f in all_forecasts) / len(all_forecasts)
                
                message += f"\n\n💨 *Скорость ветра:* {round(avg_wind, 2)} м/с"
                message += f"\n💧 *Влажность:* {round(avg_humidity)}%"
                message += f"\n🌡 *Давление:* {round(avg_pressure * 0.750062)} мм рт. ст."
            
            return message
            
        except Exception as e:
            print(f"Ошибка форматирования прогноза на завтра: {e}")
            return "❌ Ошибка форматирования прогноза на завтра"

    def format_week_forecast(self, data: dict) -> str:
        """
        Форматирует прогноз на 6 дней с красивым оформлением
        """
        try:
            from datetime import datetime, timedelta
            
            city_name = data['city']['name']
            country = data['city']['country']
            
            # Группируем прогнозы по дням
            daily_forecasts = {}
            for item in data['list']:
                forecast_time = datetime.fromtimestamp(item['dt'])
                date_key = forecast_time.strftime("%Y-%m-%d")
                
                if date_key not in daily_forecasts:
                    daily_forecasts[date_key] = []
                daily_forecasts[date_key].append(item)
            
            message = f"""
📅 *Прогноз на 6 дней*
📍 *Место:* {city_name}, {country}

            """.strip()
            
            # Показываем прогноз на 6 дней
            for i in range(6):
                forecast_date = datetime.now() + timedelta(days=i)
                date_key = forecast_date.strftime("%Y-%m-%d")
                date_display = forecast_date.strftime("%d.%m")
                
                if date_key in daily_forecasts:
                    # Берем прогноз на 12:00 или первый доступный
                    day_forecast = None
                    for item in daily_forecasts[date_key]:
                        item_time = datetime.fromtimestamp(item['dt'])
                        if item_time.hour == 12:
                            day_forecast = item
                            break
                    
                    if not day_forecast and daily_forecasts[date_key]:
                        day_forecast = daily_forecasts[date_key][0]
                    
                    if day_forecast:
                        temp = round(day_forecast['main']['temp'])
                        weather_icon = self.get_weather_icon(day_forecast['weather'][0]['main'])
                        description = day_forecast['weather'][0]['description'].capitalize()
                        
                        message += f"\n{weather_icon} *{date_display}:* {temp}°C, {description}"
                    else:
                        message += f"\n❓ *{date_display}:* Нет данных"
                else:
                    message += f"\n❓ *{date_display}:* Нет данных"
            
            return message.strip()
            
        except Exception as e:
            print(f"Ошибка форматирования прогноза на 6 дней: {e}")
            return "❌ Ошибка форматирования прогноза на 6 дней"

    def get_weather_icon(self, weather_main: str) -> str:
        icons = {
            'Clear': '☀️', 'Clouds': '☁️', 'Rain': '🌧️', 'Drizzle': '🌦️',
            'Thunderstorm': '⛈️', 'Snow': '❄️', 'Mist': '🌫️', 'Fog': '🌫️',
            'Smoke': '🌫️', 'Haze': '🌫️', 'Dust': '🌫️', 'Sand': '🌫️',
            'Ash': '🌫️', 'Squall': '💨', 'Tornado': '🌪️'
        }
        return icons.get(weather_main, '🌤️')

    def get_current_time(self) -> str:
        from datetime import datetime
        now = datetime.now()
        return now.strftime("%H:%M") 

    def check_weather_alerts(self, data: dict) -> list:
        """
        Проверяет погодные условия для умных уведомлений
        Возвращает список предупреждений
        """
        alerts = []
        
        try:
            temp = data['main']['temp']
            humidity = data['main']['humidity']
            wind_speed = data['wind']['speed']
            weather_main = data['weather'][0]['main']
            weather_desc = data['weather'][0]['description'].lower()
            
            # Проверка экстремальных температур
            if temp >= 30:
                alerts.append({
                    'type': 'heat',
                    'icon': '🔥',
                    'title': 'Жаркая погода',
                    'message': f'Температура {round(temp)}°C - не забудьте головной убор и воду!'
                })
            elif temp <= -10:
                alerts.append({
                    'type': 'cold',
                    'icon': '❄️',
                    'title': 'Холодная погода',
                    'message': f'Температура {round(temp)}°C - одевайтесь теплее!'
                })
            
            # Проверка осадков
            if weather_main in ['Rain', 'Drizzle', 'Thunderstorm']:
                alerts.append({
                    'type': 'rain',
                    'icon': '🌧️',
                    'title': 'Ожидаются осадки',
                    'message': f'Возьмите зонт! {data["weather"][0]["description"].capitalize()}'
                })
            elif weather_main == 'Snow':
                alerts.append({
                    'type': 'snow',
                    'icon': '❄️',
                    'title': 'Ожидается снег',
                    'message': f'Одевайтесь теплее! {data["weather"][0]["description"].capitalize()}'
                })
            
            # Проверка сильного ветра
            if wind_speed >= 10:
                alerts.append({
                    'type': 'wind',
                    'icon': '💨',
                    'title': 'Сильный ветер',
                    'message': f'Ветер {round(wind_speed)} м/с - будьте осторожны!'
                })
            
            # Проверка высокой влажности
            if humidity >= 80:
                alerts.append({
                    'type': 'humidity',
                    'icon': '💧',
                    'title': 'Высокая влажность',
                    'message': f'Влажность {humidity}% - может быть душно'
                })
            
            # Проверка тумана
            if weather_main in ['Mist', 'Fog', 'Haze']:
                alerts.append({
                    'type': 'fog',
                    'icon': '🌫️',
                    'title': 'Туман',
                    'message': f'Ограниченная видимость - будьте осторожны на дороге'
                })
            
            # Проверка грозы
            if weather_main == 'Thunderstorm':
                alerts.append({
                    'type': 'storm',
                    'icon': '⛈️',
                    'title': 'Гроза',
                    'message': 'Ожидается гроза - избегайте открытых мест!'
                })
            
        except Exception as e:
            print(f"Ошибка проверки погодных предупреждений: {e}")
        
        return alerts

    def format_weather_alerts(self, alerts: list) -> str:
        """
        Форматирует список погодных предупреждений
        """
        if not alerts:
            return "✅ Погодных предупреждений нет"
        
        message = "⚠️ *Погодные предупреждения:*\n\n"
        
        for alert in alerts:
            message += f"{alert['icon']} *{alert['title']}*\n{alert['message']}\n\n"
        
        return message.strip()

    def get_clothing_recommendation(self, temp: float, weather_main: str) -> str:
        """
        Рекомендации по одежде
        """
        if temp >= 25:
            base = "👕 Легкая одежда (футболка, шорты)"
        elif temp >= 15:
            base = "👔 Легкая куртка или джинсы"
        elif temp >= 5:
            base = "🧥 Куртка или пальто"
        elif temp >= -5:
            base = "🧤 Теплая куртка, шапка, перчатки"
        else:
            base = "🧥 Теплая зимняя одежда"
        
        if weather_main in ['Rain', 'Drizzle', 'Thunderstorm']:
            base += "\n☔ Не забудьте зонт!"
        elif weather_main == 'Snow':
            base += "\n❄️ Теплая обувь"
        elif weather_main in ['Mist', 'Fog']:
            base += "\n👁️ Очки для защиты от влаги"
        
        return base

    def get_activity_recommendation(self, temp: float, weather_main: str, wind_speed: float) -> str:
        """
        Рекомендации по активности
        """
        if weather_main in ['Rain', 'Thunderstorm', 'Snow']:
            return "🏠 Лучше остаться дома или выбрать крытые места"
        
        if temp >= 25 and wind_speed < 5:
            return "🏊 Отличная погода для купания и отдыха на природе"
        elif temp >= 15 and wind_speed < 8:
            return "🚶 Хорошая погода для прогулок и активного отдыха"
        elif temp >= 5 and wind_speed < 10:
            return "🏃 Подходящая погода для спорта на улице"
        else:
            return "🏠 Лучше выбрать занятия в помещении" 

    async def get_uv_index(self, lat: float, lon: float) -> tuple:
        """Получает UV индекс по координатам"""
        try:
            params = {
                'lat': lat,
                'lon': lon,
                'appid': self.api_key,
                'units': 'metric'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/uvi", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    else:
                        return False, "❌ Не удалось получить UV индекс"
        except Exception as e:
            print(f"Ошибка получения UV индекса: {e}")
            return False, "❌ Ошибка получения UV индекса"

    async def get_coordinates_by_city(self, city: str) -> tuple:
        """Получает координаты по названию города"""
        try:
            params = {
                'q': city,
                'appid': self.api_key,
                'units': 'metric',
                'lang': 'ru'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/weather", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, {
                            'lat': data['coord']['lat'],
                            'lon': data['coord']['lon']
                        }
                    elif response.status == 404:
                        return False, f"❌ Город '{city}' не найден"
                    else:
                        return False, "❌ Ошибка получения координат"
        except Exception as e:
            print(f"Ошибка получения координат: {e}")
            return False, "❌ Ошибка получения координат"

    async def get_air_quality(self, lat: float, lon: float) -> tuple:
        """Получает качество воздуха по координатам"""
        try:
            params = {
                'lat': lat,
                'lon': lon,
                'appid': self.api_key,
                'units': 'metric'
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/air_pollution", params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return True, data
                    else:
                        return False, "❌ Не удалось получить данные о качестве воздуха"
        except Exception as e:
            print(f"Ошибка получения качества воздуха: {e}")
            return False, "❌ Ошибка получения качества воздуха"

    def format_uv_index(self, data: dict) -> str:
        """
        Форматирует UV индекс
        """
        try:
            uv_value = data['value']
            
            # Определяем уровень UV индекса
            if uv_value <= 2:
                level = "Низкий"
                icon = "🟢"
                protection = "Защита не требуется"
            elif uv_value <= 5:
                level = "Умеренный"
                icon = "🟡"
                protection = "Используйте солнцезащитный крем"
            elif uv_value <= 7:
                level = "Высокий"
                icon = "🟠"
                protection = "Ограничьте пребывание на солнце"
            elif uv_value <= 10:
                level = "Очень высокий"
                icon = "🔴"
                protection = "Избегайте пребывания на солнце"
            else:
                level = "Экстремальный"
                icon = "🟣"
                protection = "Оставайтесь в помещении"
            
            message = f"""
🌞 *UV индекс*

{icon} *Уровень:* {level}
📊 *Значение:* {uv_value}
🛡️ *Защита:* {protection}

💡 *Рекомендации:*
• Используйте солнцезащитный крем SPF 30+
• Носите головной убор и солнцезащитные очки
• Избегайте солнца с 10:00 до 16:00
            """.strip()
            
            return message
            
        except Exception as e:
            print(f"Ошибка форматирования UV индекса: {e}")
            return "❌ Ошибка форматирования UV индекса"

    def format_air_quality(self, data: dict) -> str:
        """
        Форматирует качество воздуха
        """
        try:
            aqi = data['list'][0]['main']['aqi']
            components = data['list'][0]['components']
            
            # Определяем качество воздуха
            if aqi == 1:
                quality = "Хорошее"
                icon = "🟢"
                description = "Воздух чистый, безопасен для всех"
            elif aqi == 2:
                quality = "Удовлетворительное"
                icon = "🟡"
                description = "Воздух приемлемый для большинства людей"
            elif aqi == 3:
                quality = "Умеренное"
                icon = "🟠"
                description = "Может влиять на чувствительных людей"
            elif aqi == 4:
                quality = "Плохое"
                icon = "🔴"
                description = "Вредно для здоровья, избегайте длительного пребывания на улице"
            else:
                quality = "Очень плохое"
                icon = "🟣"
                description = "Опасно для здоровья, оставайтесь в помещении"
            
            # Получаем основные загрязнители
            co = components.get('co', 0)  # Угарный газ
            no2 = components.get('no2', 0)  # Диоксид азота
            o3 = components.get('o3', 0)  # Озон
            pm10 = components.get('pm10', 0)  # Твердые частицы PM10
            pm2_5 = components.get('pm2_5', 0)  # Твердые частицы PM2.5
            
            message = f"""
🌬️ *Качество воздуха*

{icon} *Уровень:* {quality}
📊 *Индекс AQI:* {aqi}/5
📝 *Описание:* {description}

📈 *Загрязнители:*
• CO (угарный газ): {co} μg/m³
• NO₂ (диоксид азота): {no2} μg/m³
• O₃ (озон): {o3} μg/m³
• PM10 (частицы): {pm10} μg/m³
• PM2.5 (мелкие частицы): {pm2_5} μg/m³

💡 *Рекомендации:*
• При плохом качестве воздуха используйте маску
• Проветривайте помещение в часы с хорошим качеством воздуха
• Избегайте интенсивных физических нагрузок на улице
            """.strip()
            
            return message
            
        except Exception as e:
            print(f"Ошибка форматирования качества воздуха: {e}")
            return "❌ Ошибка форматирования качества воздуха"

    def get_uv_protection_tips(self, uv_value: float) -> str:
        """
        Возвращает советы по защите от UV излучения
        """
        if uv_value <= 2:
            return "🟢 Защита не требуется, но можно использовать легкий крем"
        elif uv_value <= 5:
            return "🟡 Используйте солнцезащитный крем SPF 15-30"
        elif uv_value <= 7:
            return "🟠 Используйте солнцезащитный крем SPF 30-50, носите головной убор"
        elif uv_value <= 10:
            return "🔴 Используйте солнцезащитный крем SPF 50+, ограничьте пребывание на солнце"
        else:
            return "🟣 Избегайте пребывания на солнце, используйте максимальную защиту"

    def get_air_quality_tips(self, aqi: int) -> str:
        """
        Возвращает советы по качеству воздуха
        """
        if aqi == 1:
            return "🟢 Отличное качество воздуха - можно заниматься любыми видами активности"
        elif aqi == 2:
            return "🟡 Хорошее качество воздуха - подходит для большинства людей"
        elif aqi == 3:
            return "🟠 Умеренное качество - чувствительным людям лучше остаться дома"
        elif aqi == 4:
            return "🔴 Плохое качество - избегайте длительного пребывания на улице"
        else:
            return "🟣 Очень плохое качество - оставайтесь в помещении" 