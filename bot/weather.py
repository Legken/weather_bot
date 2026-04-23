import requests


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def geocode_city(query):
    response = requests.get(
        GEOCODING_URL,
        params={
            "name": query,
            "count": 1,
            "language": "ru",
            "format": "json",
        },
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    results = data.get("results") or []
    if not results:
        return None

    result = results[0]
    parts = [result.get("name"), result.get("admin1"), result.get("country")]
    label = ", ".join(part for part in parts if part)
    return {
        "name": label,
        "latitude": result["latitude"],
        "longitude": result["longitude"],
        "source": "city",
    }


def get_weather(latitude, longitude):
    response = requests.get(
        FORECAST_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,precipitation,weather_code,wind_speed_10m",
            "hourly": "precipitation_probability",
            "forecast_days": 1,
            "timezone": "auto",
        },
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()

    current = data.get("current", {})
    hourly = data.get("hourly", {})
    current_time = current.get("time")
    probability = 0

    hourly_times = hourly.get("time") or []
    hourly_probabilities = hourly.get("precipitation_probability") or []
    if current_time in hourly_times:
        index = hourly_times.index(current_time)
        if index < len(hourly_probabilities):
            probability = hourly_probabilities[index] or 0

    weather_code = current.get("weather_code", -1)
    precipitation = current.get("precipitation", 0) or 0
    temperature = current.get("temperature_2m")
    wind_speed = current.get("wind_speed_10m")

    return {
        "temperature": temperature,
        "precipitation": precipitation,
        "precipitation_probability": probability,
        "weather_code": weather_code,
        "wind_speed": wind_speed,
        "description": weather_code_to_text(weather_code),
        "is_wet": is_wet_weather(weather_code, precipitation, probability),
    }


def weather_code_to_text(code):
    descriptions = {
        0: "ясно",
        1: "преимущественно ясно",
        2: "переменная облачность",
        3: "пасмурно",
        45: "туман",
        48: "изморозь",
        51: "слабая морось",
        53: "морось",
        55: "сильная морось",
        61: "слабый дождь",
        63: "дождь",
        65: "сильный дождь",
        66: "ледяной дождь",
        67: "сильный ледяной дождь",
        71: "слабый снег",
        73: "снег",
        75: "сильный снег",
        77: "снежные зерна",
        80: "ливень",
        81: "ливень",
        82: "сильный ливень",
        85: "снегопад",
        86: "сильный снегопад",
        95: "гроза",
        96: "гроза с градом",
        99: "сильная гроза с градом",
    }
    return descriptions.get(code, "неизвестно")


def is_wet_weather(code, precipitation, probability):
    wet_codes = {
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        71, 73, 75, 77,
        80, 81, 82, 85, 86,
        95, 96, 99,
    }
    return code in wet_codes or precipitation > 0 or probability >= 40
