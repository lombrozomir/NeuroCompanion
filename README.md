# NEUROLOCAL Companion

Мобильный companion для локального стека **OpenCode + Strata**: чаты, токены, tok/s, RAM/VRAM, смена модели. Доступ с телефона из любой сети через VPS-туннель.

По духу README как у [FlowRoute](https://github.com/Sanchesko330/FlowRoute): коротко что умеет, как поставить, куда что лежит.

## Возможности

- список чатов OpenCode и переключение между ними;
- input / output / reasoning / total токены;
- оценка **tok/s** по сессии;
- блок Strata (RAM/VRAM, active model) **только** когда чат/рантайм связан с локальной Strata — на чужих моделях (AlfaGen и т.п.) Strata скрывается;
- Start / Stop локальных моделей Strata;
- Steer («продолжи») и Interrupt;
- веб-UI на телефоне (PWA) + исходники Android-приложения;
- доступ извне через VPS + reverse SSH tunnel с домашнего ПК.

## Где что лежит

| Путь | Зачем |
|------|--------|
| `android/` | Kotlin/Compose приложение (Connect / Dashboard / Sessions / Models / Settings) |
| `bridge/` | API на домашнем ПК (`companion.py` + `server.py`), порт **8765** |
| `web/` | Мобильный веб-UI, который крутится на VPS |
| `deploy/` | nginx + setup скрипт для сервера |
| `scripts/` | деплой на VPS и reverse-tunnel с дома |

Связка с остальным NEUROLOCAL на диске:

| Путь на ПК | Роль |
|------------|------|
| `E:\NEUROLOCAL\Launcher\` | живой launcher (сюда же вшит companion) |
| `E:\NEUROLOCAL\Strata\` | движок моделей |
| `E:\NEUROLOCAL\Strata-data\` | веса/паки |
| `%USERPROFILE%\.local\share\opencode\opencode.db` | чаты/токены OpenCode |
| `%USERPROFILE%\.config\opencode\` | конфиг OpenCode |

## Архитектура (доступ откуда угодно)

```
Телефон  -->  http://VPS/  (web UI + /api proxy)
                  |
             127.0.0.1:18765   << SSH reverse tunnel
                  |
             Домашний ПК Launcher :8765
                  |-- Strata :8080
                  `-- OpenCode (DB / API)
```

Без туннеля с домашнего ПК VPS **не видит** твои чаты — они живут локально.

## Установка

### 1) Домашний ПК

1. Токен: `E:\NEUROLOCAL\Launcher\companion_token.txt`
2. Домашний bridge + туннель одной командой:

```powershell
$env:NEURO_VPS_PASS = "<пароль VPS — только в env>"
cd E:\NEUROLOCAL\NeuroCompanion\scripts
.\start-home.ps1
```

Скрипт поднимает companion API на **`127.0.0.1:8766`** (если старый `NEUROLOCAL.exe` занял 8765) и reverse-tunnel на VPS `:18765`.

Лучше потом настроить SSH-ключ и убрать парольный вход.

### 2) VPS

```powershell
$env:NEURO_VPS_PASS = "<пароль root — только в env, не в git>"
python E:\NEUROLOCAL\NeuroCompanion\scripts\deploy_to_vps.py
```

Открой в телефоне: **`http://150.241.70.83:8787/`**  
(порт 80 на сервере занят другим Docker/Next.js приложением)

В **Настройки** вставь Bearer token с домашнего ПК. Host на VPS оставляй пустым (same-origin `/api`).

### 3) Android APK (опционально)

1. Android Studio → Open `android/`
2. В Connect укажи `http://150.241.70.83:8787` и тот же token
3. Build APK / Run

## Меню на телефоне

| Вкладка | Что делает |
|---------|------------|
| Обзор | Strata online?, OpenCode, RAM/VRAM, tok/s |
| Чаты | все сессии, токены; чужая модель → без Strata-блока |
| Модели | Start/Stop локальных quant'ов Strata |
| Настройки | host, token, ссылка на управление моделями |

Внутри чата: Steer / Interrupt / сообщения.

## Безопасность

- Токен companion = полный контроль над агентом и GPU. Не публикуй его.
- Пароли SSH / OpenCode **не коммитить**.
- VPS проксирует только loopback-туннель; наружу отдай HTTP(S), не сырой SSH-пароль в репо.
- Если пароль root светился в чате — **смени его** на сервере.

## Обновления

Как у FlowRoute-подхода: репозиторий + Releases для APK; веб на VPS обновляется повторным `deploy_to_vps.py`.
