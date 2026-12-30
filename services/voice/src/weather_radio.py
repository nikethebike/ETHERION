"""Model-based, spoken weather bulletins. No generated forecasts or emergency alerts."""
import asyncio
import logging
import math
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

from aiohttp import ClientError, web

from .orbit import center, public_json

SOURCE = "https://open-meteo.com/en/docs"
FORECAST = "https://api.open-meteo.com/v1/forecast"
WARNINGS = "https://meteoinfo.ru/hazardsbull/"
REFRESH = 900
MAX_AGE = 3600


def number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return value
    return None


def signed(value):
    n = round(value)
    return ("минус " if n < 0 else "") + str(abs(n))


def condition(code):
    if code == 0:
        return "ясно"
    if code in (1, 2, 3):
        return ("преимущественно ясно", "переменная облачность", "пасмурно")[int(code)-1]
    if code in (45, 48):
        return "туман"
    if code in (51, 53, 55, 56, 57):
        return "морось, местами возможен гололёд" if code in (56, 57) else "морось"
    if code in (61, 63, 65, 80, 81, 82):
        return "дождь"
    if code in (66, 67):
        return "ледяной дождь"
    if code in (71, 73, 75, 77, 85, 86):
        return "снег"
    if code in (95, 96, 99):
        return "гроза; это прогноз модели, не официальное предупреждение"
    return None


def bulletin(data, now):
    if not isinstance(data, dict) or not isinstance(data.get("current"), dict):
        raise ValueError("Invalid weather response")
    current = data["current"]
    stamp = number(current.get("time"))
    if stamp is None or not now-MAX_AGE <= stamp <= now+900:
        raise ValueError("Missing or stale weather timestamp")
    updated = datetime.fromtimestamp(stamp, timezone.utc)
    parts = [f"Расчётная сводка Open-Meteo на {updated:%d.%m.%Y}, {updated:%H:%M} по всемирному времени."]
    temp = number(current.get("temperature_2m"))
    feels = number(current.get("apparent_temperature"))
    wind = number(current.get("wind_speed_10m"))
    humidity = number(current.get("relative_humidity_2m"))
    sky = condition(number(current.get("weather_code")))
    if all(v is None for v in (temp, feels, wind, humidity, sky)):
        raise ValueError("Missing weather data")
    if sky is not None:
        parts.append(f"Погодные условия: {sky}.")
    if temp is not None:
        parts.append(f"Температура воздуха: {signed(temp)} градусов Цельсия.")
    if feels is not None:
        parts.append(f"По ощущениям: {signed(feels)} градусов.")
    if wind is not None and wind >= 0:
        parts.append(f"Скорость ветра: {round(wind)} метров в секунду.")
    if humidity is not None and 0 <= humidity <= 100:
        parts.append(f"Влажность: {round(humidity)} процентов.")
    daily = data.get("daily") if isinstance(data.get("daily"), dict) else {}
    dates = daily.get("time") or []
    mins, maxs = daily.get("temperature_2m_min") or [], daily.get("temperature_2m_max") or []
    if len(dates) > 1 and len(mins) > 1 and len(maxs) > 1:
        low, high = number(mins[1]), number(maxs[1])
        if low is not None and high is not None and low <= high:
            parts.append(f"Прогноз на завтра: от {signed(low)} до {signed(high)} градусов.")
    parts.append("Официальные штормовые предупреждения этим эфиром не проверяются.")
    fields = {"Погода сейчас": " · ".join(filter(None, (sky, f"{temp:g} °C" if temp is not None else ""))),
              "Расчёт погоды": updated.strftime("%d.%m.%Y %H:%M UTC")}
    if wind is not None and wind >= 0:
        fields["Ветер"] = f"{wind:g} м/с"
    if humidity is not None and 0 <= humidity <= 100:
        fields["Влажность"] = f"{humidity:g} %"
    return {"fields": fields, "text": " ".join(parts), "observedAt": int(stamp)*1000,
            "source": SOURCE, "warnings": WARNINGS, "refreshSeconds": REFRESH}


def weather_radio_handler():
    cache = {}
    lock = asyncio.Lock()

    async def get(request):
        lat, lon = center(request)
        key = round(lat, 3), round(lon, 3)
        async with lock:
            now = int(time.time())
            for k, (expiry, _) in list(cache.items()):
                if expiry <= now:
                    del cache[k]
            if key not in cache:
                try:
                    query = urlencode({
                        "latitude": key[0], "longitude": key[1],
                        "timezone": "auto", "timeformat": "unixtime",
                        "wind_speed_unit": "ms", "temperature_unit": "celsius",
                        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
                        "daily": "temperature_2m_min,temperature_2m_max", "forecast_days": 2,
                    })
                    data = await public_json(FORECAST+"?"+query, {})
                    now = int(time.time())
                    result = bulletin(data, now)
                except (KeyError, TypeError, ValueError, OSError, ClientError, asyncio.TimeoutError):
                    logging.warning("Weather radio: provider unavailable")
                    raise web.HTTPBadGateway(text="Weather data unavailable") from None
                if len(cache) >= 64:
                    cache.pop(next(iter(cache)))
                expires = min(now+REFRESH, result["observedAt"]//1000+MAX_AGE)
                cache[key] = (expires, result)
            return web.json_response(cache[key][1])

    return get
