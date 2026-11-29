import asyncio
import json
import threading
import uuid
from datetime import datetime

import paho.mqtt.client as mqtt
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings

from .weather import WEATHER_CMD, get_weather, save_json

# Every open chat socket in this process. A plain set replaces a channel layer
# because the dev server runs everything in a single process.
connected = set()

# One shared MQTT client per server process, created on the first WebSocket
# connect. Starting it lazily (not in AppConfig.ready()) avoids a second client
# in the autoreloader's parent process and in commands like "manage.py check".
mqtt_client = None
# The server's asyncio loop; paho callbacks run in paho's own thread and must
# hand work over to this loop before touching consumers.
event_loop = None


async def broadcast(text):
    """Send a chat message to every connected browser."""
    # Iterate over a copy: clients may disconnect while we await send().
    for consumer in list(connected):
        await consumer.send(text_data=text)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print(f"MQTT connect failed: {reason_code}", flush=True)
        return
    # Subscribing here (not once at startup) restores the subscription after
    # every automatic reconnect.
    client.subscribe(settings.MQTT_TOPIC)
    print(f"MQTT connected to {settings.MQTT_BROKER}:{settings.MQTT_PORT}, "
          f"subscribed to {settings.MQTT_TOPIC}", flush=True)


def on_message(client, userdata, msg):
    # Runs in paho's thread. "replace" keeps bad bytes from MQTTX from crashing us.
    text = msg.payload.decode("utf-8", errors="replace")
    print(f"[{datetime.now():%H:%M:%S}] {msg.topic}: {text}", flush=True)
    asyncio.run_coroutine_threadsafe(broadcast(text), event_loop)

    command = WEATHER_CMD.match(text)
    if command:
        # The API call takes ~1 s; a separate thread keeps paho's network thread
        # (and so the whole chat) responsive meanwhile.
        threading.Thread(target=handle_weather, args=(command.group(1),)).start()


def handle_weather(city):
    """Answer "/weather <city>": JSON to the weather topic, a readable line to the chat."""
    if not city:
        reply = "weather-bot: usage: /weather <city>"
    else:
        try:
            data = get_weather(city)
        except Exception as error:  # unknown city, network down, unexpected response
            print(f"Weather lookup failed: {error}", flush=True)
            reply = f"weather-bot: could not get weather for {city}"
        else:
            payload = json.dumps(data, ensure_ascii=False)
            print(f"Weather JSON: {payload}", flush=True)
            save_json(data)
            mqtt_client.publish(settings.MQTT_WEATHER_TOPIC, payload)
            reply = (f"weather-bot: {data['city']}, {data['country']}: "
                     f"{data['temperature']}°C, wind {data['wind_speed']} km/h")
    # The reply comes back through the broker like any message, so every client sees it.
    mqtt_client.publish(settings.MQTT_TOPIC, reply)


def start_mqtt():
    """Create and start the shared MQTT client once; called from the event loop."""
    global mqtt_client, event_loop
    if mqtt_client is not None:
        return
    event_loop = asyncio.get_running_loop()
    # A random id: two clients with the same id on a public broker kick each other off.
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"iot-chatroom-{uuid.uuid4().hex[:8]}",
    )
    client.on_connect = on_connect
    client.on_message = on_message
    # connect_async() + loop_start(): the network thread connects in the background
    # and keeps retrying, so an unreachable broker never crashes the server.
    client.connect_async(settings.MQTT_BROKER, settings.MQTT_PORT)
    client.loop_start()
    mqtt_client = client


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        start_mqtt()
        await self.accept()
        connected.add(self)

    async def disconnect(self, code):
        connected.discard(self)

    async def receive(self, text_data=None, bytes_data=None):
        # Publish instead of broadcasting directly: the message reaches browsers
        # only when it comes back from the broker, exactly like MQTTX messages.
        text = (text_data or "").strip()
        if text:
            result = mqtt_client.publish(settings.MQTT_TOPIC, text)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                print(f"MQTT publish failed (not connected?): {text}", flush=True)
