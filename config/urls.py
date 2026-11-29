"""HTTP routes. WebSocket routes live in config/asgi.py."""
from django.urls import path

from chat import views

urlpatterns = [
    path("", views.index),
]
