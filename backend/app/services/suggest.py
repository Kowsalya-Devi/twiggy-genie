"""Suggestion chips based on the time of day and the live weather (bonus feature)."""
import time
from datetime import datetime, timedelta, timezone

import httpx

from app.cities import CITY_CENTERS

IST = timezone(timedelta(hours=5, minutes=30))
CACHE_SECONDS = 1800
_weather_cache: dict[str, tuple[float, dict]] = {}   # city -> (when we fetched it, weather)


def meal_of_the_day(hour: int) -> str:
    if 5 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 16:
        return "lunch"
    if 16 <= hour < 19:
        return "snacks"
    if 19 <= hour < 23:
        return "dinner"
    return "late-night"


IDEAS = {
    "breakfast": ["Masala dosa for breakfast", "Idli sambar under ₹200"],
    "lunch": ["A filling thali for lunch", "Something light and healthy"],
    "snacks": ["Pav bhaji or chaat for a snack", "Something sweet under ₹200"],
    "dinner": ["Biryani for dinner", "Dal makhani and jeera rice"],
    "late-night": ["Something quick, in 30 minutes", "A late-night dessert"],
}


def get_weather(city: str) -> dict | None:
    """Current weather from Open-Meteo (free, no key). None if it is slow or down."""
    cached = _weather_cache.get(city)
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]
    if city not in CITY_CENTERS:
        return None
    lat, lng = CITY_CENTERS[city]
    try:
        reply = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lng, "current": "temperature_2m,rain"},
            timeout=3,
        )
        now = reply.raise_for_status().json()["current"]
        weather = {"temperature": round(now["temperature_2m"]), "raining": now["rain"] > 0}
    except (httpx.HTTPError, KeyError, ValueError):
        return None      # suggestions still work without the weather
    _weather_cache[city] = (time.time(), weather)
    return weather


def suggestions(city: str) -> dict:
    meal = meal_of_the_day(datetime.now(IST).hour)
    weather = get_weather(city)
    ideas = list(IDEAS[meal])
    if weather and weather["raining"]:
        ideas.insert(0, "It's raining: something hot and spicy")
    elif weather and weather["temperature"] >= 32:
        ideas.insert(0, f"It's {weather['temperature']}°C: something light and mild")
    elif weather and weather["temperature"] <= 18:
        ideas.insert(0, f"It's {weather['temperature']}°C: something warm and comforting")
    return {"meal": meal, "weather": weather, "ideas": ideas[:3]}
