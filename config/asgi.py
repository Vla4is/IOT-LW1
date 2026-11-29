"""ASGI entry point: plain Django for HTTP, Channels for WebSockets."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Must run before importing consumers: it sets up Django's app registry.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402
from django.urls import path  # noqa: E402

from chat.consumers import ChatConsumer  # noqa: E402

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    # Rejects WebSocket handshakes from pages on hosts not in ALLOWED_HOSTS.
    "websocket": AllowedHostsOriginValidator(
        URLRouter([path("ws/chat/", ChatConsumer.as_asgi())])
    ),
})
