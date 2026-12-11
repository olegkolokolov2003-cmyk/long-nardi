
# LONG NARDI

Онлайн-игра в длинные нарды с мультиплеером.

## Возможности

- Создание игровой комнаты.
- Приглашение соперника по ссылке.
- Игра двух игроков в реальном времени.
- Автоматическая проверка допустимых ходов.
- Правила длинных нард.
- Сохранение состояния партий в PostgreSQL.
- Переподключение к своей партии после потери соединения.

## Технологии

- Python 3.12
- Flask
- Flask-SocketIO
- PostgreSQL
- Psycopg
- JavaScript
- Phaser 3

## Запуск локально

Установить зависимости:

```bash
pip install -r requirements.txt
```

Настроить переменную окружения DATABASE_URL с адресом PostgreSQL.

Запустить приложение:

```bash
python app.py
```

## Проверки

Запуск тестов:

```bash
python -m unittest -v
```

Проверка JavaScript:

```bash
node --check static/game.js
```

## Структура проекта

- `app.py` — сервер и мультиплеер.
- `game_engine.py` — правила игры.
- `storage.py` — сохранение партий.
- `test_engine.py` — тесты игровых правил.
- `test_storage.py` — тесты хранилища.
- `static/` — стили, изображения и JavaScript.
- `templates/` — HTML-интерфейс.

