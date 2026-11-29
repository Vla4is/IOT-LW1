# CLAUDE.md — iot-chatroom

> **Claude: keep this file up to date yourself.** After every step (or any change to the
> architecture, file layout, commands or decisions), update the relevant sections below,
> especially "Status" and "Next steps". Keep it short and accurate; it describes what IS,
> with planned items clearly marked as planned.

## Assignment (university IoT homework)
1. Basic Django web server.
2. Django server + WebSocket usage example.
3. Django-based "MQTT server" that prints messages sent by MQTTX.

Task 2 (PLANNED, see "Task 2 plan"): small Python app that calls a web API, outputs the
data as JSON, saves it to `output.json` and pushes it to an MQTT topic. Implemented as a
`/weather <city>` chat command on top of Task 1, plus a standalone CLI.

## Concept
One chat room page covers all three:
- Django serves the page over HTTP (1).
- The page chats over a WebSocket (2).
- Django is an MQTT **client** (Django can't be a broker) connected to the public HiveMQ
  broker. Every chat message goes through MQTT, is printed in the server terminal, and
  MQTTX can join the chat (3).

Message flow (implemented):
```
browser --WS--> ChatConsumer --publish--> HiveMQ topic --subscribe--> Django MQTT client
                                              ^                         |  print() to terminal
MQTTX --publish/subscribe---------------------+                         v
                                                       broadcast to all connected WS consumers
```
Every message (browser or MQTTX) is published to MQTT and only shown in browsers when it
comes back from the broker, so all clients see the same stream.

## Fixed decisions (do not change; if one is technically wrong, tell the user first)
- Stack: Django 5, Channels 4, Daphne, paho-mqtt 2.x (`CallbackAPIVersion.VERSION2`). Nothing else.
  Task 2 uses only the standard library on top (`urllib`, `json`, `re`, `threading`).
- Broker `broker.hivemq.com`, port `1883`, no auth, topic `vilniustech-iot/chatroom`.
  Defined in `config/settings.py` as `MQTT_BROKER`, `MQTT_PORT`, `MQTT_TOPIC`,
  overridable by environment variables of the same name.
- Messages are plain text: `name: text`.
- `daphne` first in `INSTALLED_APPS` so `python manage.py runserver` serves WebSockets.
- No models, admin, migrations, tests, `wsgi.py`, `routing.py`, Redis or channel layer.
  No database (`DATABASES = {}`).
- Small, readable code; short comments explaining WHY; no unrequested features.
- All code comments and docs in English.

## Layout
```
IOT-LW1/ (repo root)
  CLAUDE.md, README.md, manage.py, requirements.txt, .gitignore
  .venv/                      local virtualenv (git-ignored, not relocatable)
  config/settings.py          apps, ASGI_APPLICATION, DATABASES = {}, MQTT_* settings
  config/urls.py              HTTP routes: "/" -> chat.views.index
  config/asgi.py              ProtocolTypeRouter: http -> Django, websocket -> /ws/chat/ ChatConsumer
                              (wrapped in AllowedHostsOriginValidator)
  chat/__init__.py, apps.py
  chat/views.py               index(): renders the chat page
  chat/consumers.py           ChatConsumer, `connected` set, broadcast(), shared paho client
                              (start_mqtt, on_connect, on_message), handle_weather (Task 2)
  chat/weather.py             Task 2: WEATHER_CMD regex, get_weather() via Open-Meteo,
                              save_json(); CLI `python -m chat.weather <city>`
  chat/templates/chat/index.html  chat page + inline JS: connects via location.host, sends
                              "name: text" on submit (button/Enter), renders with textContent,
                              #status shows Connected/Disconnected, Send disabled when offline
```

## Design notes (all implemented)
- WebSocket URL routing lives directly in `config/asgi.py` (`routing.py` is not allowed);
  `get_asgi_application()` runs before importing consumers (app registry).
- No channel layer: broadcasting uses an in-memory set of connected consumers in a single
  server process. Fine for the dev server.
- ONE paho client per server process, started lazily by `start_mqtt()` in
  `ChatConsumer.connect()` (not `AppConfig.ready()`, which also runs in the autoreloader
  parent and in `manage.py check`). It saves the running asyncio loop at that moment.
- Random `client_id` (`iot-chatroom-<8 hex>`), `connect_async()` + `loop_start()`:
  background connect with auto-retry, so an unreachable broker never crashes the server
  (publish then just prints "MQTT publish failed").
- `on_connect` subscribes, so the subscription is restored after every reconnect.
- `receive()` only publishes; browsers get messages when they come back from the broker.
- `on_message` (paho thread): decode UTF-8 `errors="replace"`, print
  `[HH:MM:SS] topic: payload`, then `asyncio.run_coroutine_threadsafe(broadcast(...))`.
  Each message is printed exactly once and shown in all tabs.
- Note: the HiveMQ broker is public, so anyone publishing to the topic appears in the chat.

## Environment & commands (Windows, PowerShell, Python 3.12)
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py check
python manage.py runserver        # Daphne ASGI server on http://127.0.0.1:8000/
```
Installed and verified: Django 5.2.19, channels 4.3.2, daphne 4.2.3, paho-mqtt 2.2.0.

## Workflow with the user
Work in steps. In each step: implement only that step, run it, verify it yourself, show the
result and exact test commands, then STOP and wait for "continue".

## Status
- [x] Step 1: venv, requirements, .gitignore, skeleton (config + chat app). Verified
  `runserver` starts "ASGI/Daphne" with no errors.
- [x] Step 2 (requirement 1): view at `/` renders `chat/index.html` (name field, message
  input, Send button, message list). No JS. Verified `GET /` returns 200 text/html.
- [x] Step 3 (requirement 2): WebSocket at `/ws/chat/`. Verified with a temporary
  WebsocketCommunicator script (2 clients, one sends, both receive; bad Origin rejected) and
  a raw handshake against the live server (101 for 127.0.0.1 Origin, 403 for foreign Origin).
- [x] Step 4 (requirement 3): MQTT. Verified live: a separate paho client's message was
  printed once by the server and reached a WebSocket client; a WebSocket message came back
  through MQTT (also seen on the broker); with an unreachable broker the server stayed up.
- [x] README.md: intro, architecture, install, run, MQTTX. In sync with step 4.

- [x] Page JS verified in headless Edge (status "Connected", Send enabled).
- [x] Final review. Applied (user OK): removed unused BASE_DIR, default TEMPLATES DIRS/OPTIONS,
  unused URL name, db.sqlite3/.env from .gitignore; single `text` variable in receive().
  Re-verified live MQTT round trip.

## Task 2 plan (PLANNED, not implemented; keep it VERY simple)
Flow: chat message `/weather Vilnius` (browser or MQTTX) -> broker -> Django `on_message`
detects it -> Open-Meteo API -> print JSON + save `output.json` -> publish JSON to
`vilniustech-iot/weather` -> publish a readable `weather-bot: ...` line to the chat topic.

- New `chat/weather.py`:
  - `WEATHER_CMD = re.compile(r"^(?:[^:]*:\s*)?/weather(?:\s+(.+?))?\s*$", re.IGNORECASE)`
    (user chose regex over string handling). Matches `name: /weather X` and bare
    `/weather X`; group 1 is the city or None; `/weatherman` and `weather-bot: ...` don't match.
  - `get_weather(city) -> dict` with `urllib`, no API key: geocoding
    `geocoding-api.open-meteo.com/v1/search?name=<city>&count=1`, then
    `api.open-meteo.com/v1/forecast?latitude=..&longitude=..&current=temperature_2m,wind_speed_10m`.
    Returns `{city, country, temperature, wind_speed, time}`; raises if city not found.
  - `__main__`: `python -m chat.weather Vilnius` prints JSON and writes `output.json`
    (the standalone "small python application" for grading).
- `chat/consumers.py`: in `on_message`, if `WEATHER_CMD` matches, run `handle_weather(city)`
  in a new thread (don't block paho's network thread). It calls `get_weather`, prints the
  JSON, overwrites `output.json`, publishes the JSON to the weather topic and a chat line
  `weather-bot: Vilnius, LT: 3.2°C, wind 4.1 km/h`. No city -> `weather-bot: usage:
  /weather <city>`; any error -> `weather-bot: could not get weather for <city>`.
- `config/settings.py`: `MQTT_WEATHER_TOPIC = "vilniustech-iot/weather"` (env-overridable).
- `requirements.txt` unchanged.

Steps:
- [x] T2 step 1: `chat/weather.py` done (`fetch_json`, `get_weather`, `save_json`,
  `timezone=auto` so `time` is the city's local time; CLI defaults to Vilnius). Verified:
  Vilnius and "New York" print JSON + write `output.json` (in the CWD); unknown city
  raises ValueError; regex tested on 8 sample messages, all as expected.
- [x] T2 step 2: `on_message` matches `WEATHER_CMD` and starts `handle_weather` in a
  thread; `MQTT_WEATHER_TOPIC` added to settings. Verified with a scratchpad script
  (WebsocketCommunicator + separate paho client, throwaway topics): WS and MQTTX-style
  commands, no city -> usage, unknown city -> error reply, JSON on the weather topic,
  replies reached the WebSocket, `output.json` written. Note: `output.json` is written to
  the server's CWD (repo root under `runserver`). Test tip: in WebsocketCommunicator a
  `receive_from` timeout cancels the app; sleep then drain with `receive_nothing`.
- [ ] T2 step 3: README section (usage, sample JSON, MQTTX, summary & conclusions) and
  update this file.

## Next steps
Not applied, still open if the user asks: (1) per-consumer try/except in broadcast(),
(2) on_disconnect print, (3) "subscribing" wording, (9) rename JS `status` -> `statusEl`,
(10) empty favicon link, (11) drop `# noqa: E402` markers in asgi.py.

## Verification tips
Temporary test scripts go in Claude's scratchpad, never in the repo (no test deps in
requirements.txt). The user may already have `runserver` on port 8000; check the port and
run verification servers on another port (e.g. 8001) instead of killing theirs.
Page JS can be checked with headless Edge via `Start-Process` (direct `&` call printed
nothing): `msedge --headless=new --disable-gpu --user-data-dir=<tmp>
--virtual-time-budget=6000 --dump-dom http://127.0.0.1:8001/`.

## Housekeeping
The project was moved from `C:\dev\IOT-LW1\mqtt-django\` to the repo root `C:\dev\IOT-LW1\`
(.git moved too; `.venv` recreated at the root; `manage.py check` passes). Activate
`.venv` before running (`.venv\Scripts\Activate.ps1`). After any future move, recreate `.venv`.