"""Django settings for the IoT chat room."""
import os

# Development-only key; this project is never deployed.
SECRET_KEY = "django-insecure-iot-chatroom-dev-key"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

INSTALLED_APPS = [
    # Must be first: replaces runserver with an ASGI (WebSocket-capable) one.
    "daphne",
    "channels",
    "chat",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,  # finds chat/templates/
    },
]

# Daphne's runserver uses this instead of WSGI.
ASGI_APPLICATION = "config.asgi.application"

# No models, sessions or auth are used, so no database is needed.
DATABASES = {}

# MQTT connection; environment variables override the defaults.
MQTT_BROKER = os.environ.get("MQTT_BROKER", "broker.hivemq.com")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_TOPIC = os.environ.get("MQTT_TOPIC", "vilniustech-iot/chatroom")
# Task 2: "/weather <city>" results are published here as JSON.
MQTT_WEATHER_TOPIC = os.environ.get("MQTT_WEATHER_TOPIC", "vilniustech-iot/weather")
