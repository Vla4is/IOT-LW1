# IoT Chat Room

A minimal chat room built with Django for a university IoT assignment. Django serves the
page over HTTP, the browser chats over a WebSocket, and every message travels through the
public HiveMQ MQTT broker. The server prints each message in its terminal, and MQTTX can
join the same chat.

## Architecture

```
browser --WebSocket--> Django (Channels consumer) --publish--> broker.hivemq.com
                                                                  |  topic: vilniustech-iot/chatroom
MQTTX  <---------------publish / subscribe----------------------->|
                                                                  v
browser <--WebSocket-- Django (prints message) <------subscribe---+
```

- **Django 5 + Daphne** serve the page and handle WebSockets via `python manage.py runserver`.
- **Channels 4** provides the WebSocket consumer (no channel layer and no database).
- **paho-mqtt 2** makes Django an MQTT client; messages are plain text `name: text`.
- Broker, port and topic are set in `config/settings.py` and can be overridden with the
  `MQTT_BROKER`, `MQTT_PORT` and `MQTT_TOPIC` environment variables.

## Installation (Windows, PowerShell, Python 3.12)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If `Activate.ps1` is blocked, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

## Running

```powershell
python manage.py runserver
```

Open http://127.0.0.1:8000/ in one or more browser tabs; the status line shows whether the
WebSocket is connected. The server connects to the broker on the first WebSocket connection
and prints every chat message, e.g.
`[15:07:36] vilniustech-iot/chatroom: Alice: hello`.

To join from MQTTX, connect to `broker.hivemq.com:1883` (no auth), subscribe to
`vilniustech-iot/chatroom` and publish plain-text messages such as `Bob: hi`.

Notes: the broker is public, so anyone using the same topic shows up in the chat. Only
`localhost` / `127.0.0.1` are in `ALLOWED_HOSTS`.
