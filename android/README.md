# NEUROLOCAL Android Companion

Свой Android-клиент к локальному стеку **OpenCode + Strata**. Смотрит сессии и токены, RAM/VRAM, какая модель жива; умеет steer / interrupt и start/stop моделей.

## Архитектура

```
Phone  --Bearer-->  Launcher :8765 /api/companion/*
                      |-- Strata status / start / stop
                      `-- OpenCode (localhost:28894) sessions / prompt / interrupt
```

## 1. ПК — Companion bridge

Launcher уже расширен (`Launcher/companion.py`).

1. Убедись, что в [`Launcher/models.json`](../Launcher/models.json) есть блок:

```json
"companion": {
  "bind_host": "0.0.0.0",
  "opencode_url": "http://127.0.0.1:28894",
  "opencode_password_file": "C:\\Users\\warfa\\.config\\opencode\\service.json"
}
```

2. Запусти NEUROLOCAL Launcher (`NEUROLOCAL.exe` или `python Launcher/server.py`).
3. Токен лежит в `Launcher/companion_token.txt` (создаётся автоматически).
4. OpenCode: bridge сам ищет процесс `OpenCode.exe` и его порт. **Сессии и токены** читаются из локальной БД  
   `%USERPROFILE%\.local\share\opencode\opencode.db` (даже если HTTP API desktop отвечает 401).  
5. **Steer / Interrupt** нужны рабочие Basic-credentials. Проще всего отдельный сервер:

```powershell
$env:OPENCODE_PASSWORD = (Get-Content $env:USERPROFILE\.config\opencode\service.json | ConvertFrom-Json).password
opencode serve --port 4096 --hostname 127.0.0.1
```

И в `models.json` → `companion.opencode_url`: `http://127.0.0.1:4096`.

Проверка с ПК:

```powershell
$token = (Get-Content E:\NEUROLOCAL\Launcher\companion_token.txt -Raw).Trim()
Invoke-RestMethod -Headers @{ Authorization = "Bearer $token" } http://127.0.0.1:8765/api/companion/ping
Invoke-RestMethod -Headers @{ Authorization = "Bearer $token" } http://127.0.0.1:8765/api/companion/overview
```

Локальный веб-UI Launcher по-прежнему работает без Bearer.

## 2. Доступ с телефона (Tailscale)

1. Поставь [Tailscale](https://tailscale.com/) на ПК и телефон, залогинься в один аккаунт.
2. На ПК: `tailscale ip -4` — это host для приложения, например `http://100.x.y.z:8765`.
3. Разреши входящий TCP **8765** в Windows Firewall для частной/Tailscale сети при необходимости.
4. В приложении: Host = `http://<tailscale-ip>:8765`, Token = содержимое `companion_token.txt`.

Не публикуй порт в интернет без VPN.

## 3. Сборка APK

Нужны Android Studio (Ladybug+) и JDK 17.

1. Open → `E:\NEUROLOCAL\AndroidCompanion`
2. Дождись Gradle sync
3. Run на устройстве / Build → Build APK(s)

Или из консоли (после установки SDK и `local.properties` с `sdk.dir=...`):

```bat
cd E:\NEUROLOCAL\AndroidCompanion
gradlew.bat assembleDebug
```

APK: `app\build\outputs\apk\debug\app-debug.apk`

## Экраны

| Экран | Что делает |
|-------|------------|
| Connect | host + Bearer token |
| Dashboard | active Strata, OpenCode online, RAM/VRAM (poll 4s) |
| Sessions | список сессий + input/output/total tokens |
| Session | сообщения, Steer («продолжи»), Interrupt |
| Models | Start / Stop Strata-моделей |

## API (Bearer)

- `GET /api/companion/ping`
- `GET /api/companion/overview`
- `GET /api/companion/sessions`
- `GET /api/companion/sessions/{id}`
- `POST /api/companion/steer` `{ "session_id", "text" }`
- `POST /api/companion/interrupt` `{ "session_id" }`
- `POST /api/companion/models/start` `{ "id" }`
- `POST /api/companion/models/stop` `{ "id"? }`

## Безопасность

- Токен = полный контроль над GPU/агентом. Не коммить `companion_token.txt`.
- Пароль OpenCode читается только на ПК из `service.json`, на телефон не уходит.
