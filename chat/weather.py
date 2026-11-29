"""Current weather from the Open-Meteo API (free, no API key).

Used by the chat's "/weather <city>" command, and also runs on its own:
    python -m chat.weather Vilnius
"""
import json
import re
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

# Matches "name: /weather Vilnius" (browser) and a bare "/weather Vilnius" (MQTTX).
# [^:]* stops the optional "name:" prefix at the first colon; group 1 is the city or
# None. "/weatherman" and the bot's own "weather-bot: ..." replies don't match.
WEATHER_CMD = re.compile(r"^(?:[^:]*:\s*)?/weather(?:\s+(.+?))?\s*$", re.IGNORECASE)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_json(url, params):
    with urlopen(f"{url}?{urlencode(params)}", timeout=10) as response:
        return json.load(response)


def get_weather(city):
    """Return the current weather for a city name as a dict."""
    # Open-Meteo needs coordinates, so first turn the city name into a location.
    places = fetch_json(GEOCODING_URL, {"name": city, "count": 1}).get("results")
    if not places:
        raise ValueError(f"city not found: {city}")
    place = places[0]

    current = fetch_json(FORECAST_URL, {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "current": "temperature_2m,wind_speed_10m",
        "timezone": "auto",  # report time in the city's local time, not GMT
    })["current"]

    return {
        "city": place["name"],
        "country": place.get("country_code", ""),
        "temperature": current["temperature_2m"],   # °C
        "wind_speed": current["wind_speed_10m"],    # km/h
        "time": current["time"],                    # local time of the reading
    }


def save_json(data, path="output.json"):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    data = get_weather(" ".join(sys.argv[1:]) or "Vilnius")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    save_json(data)
