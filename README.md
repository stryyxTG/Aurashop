# Новый автошоп · интерфейс

Первая версия содержит только интерфейс. Товары, остатки, заказы и баланс
демонстрационные. Платежи, списания и подключения к Telegram-аккаунтам отсутствуют.
Текстовые экраны и клавиатуры одинаковы в боте и браузерном предпросмотре.

## Локальный просмотр без токена

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python preview.py
```

Откройте <http://127.0.0.1:8088>. Можно пройти покупку, собрать корзину и
включить показ админки. Предпросмотр слушает только локальный адрес.

## Просмотр в Telegram

Скопируйте `.env.example` в `.env`, укажите `BOT_TOKEN` тестового бота
и свой числовой ID в `ADMIN_IDS`. Затем:

```powershell
.venv\Scripts\python bot.py
```

Не используйте токен работающего магазина для параллельного запуска макета.
Админские кнопки проверяют ID пользователя; загрузка файлов пока не реализована.

## Структура

- `shopbot/ui.py` — экраны, клавиатуры и демонстрационные данные.
- `shopbot/bot.py` — обработчики Telegram.
- `shopbot/config.py` — настройки из окружения.
- `shopbot/preview.html` и `preview.py` — локальный интерактивный просмотр.

Старый проект сохранён в соседней папке `aurashop-reference-2026-12-24`.

## Тестовый сервер Debian 13, root

Первый запуск на сервере от root:

```bash
apt-get update &&
apt-get install -y git python3 python3-venv &&
git clone https://github.com/stryyxTG/Aurashop.git /opt/aurashop-ui &&
cd /opt/aurashop-ui &&
bash deploy/install.sh
```

Заполните `BOT_TOKEN` отдельного тестового бота и `ADMIN_IDS`:

```bash
nano /opt/aurashop-ui/.env
systemctl enable --now aurashop-ui
journalctl -u aurashop-ui -f -n 30 --no-pager
```

После изменения `.env` перезапустите `systemctl restart aurashop-ui`.
Служба не запускает браузерный предпросмотр. Данные макета хранятся в памяти
и сбрасываются при перезапуске.

Последующие обновления:

```bash
cd /opt/aurashop-ui &&
git pull --ff-only origin main &&
bash deploy/install.sh
```

Для ручного переноса можно собрать ZIP командой `python deploy/package.py`.
Архив `.preview/aurashop-ui.zip` не содержит `.env`, токенов и локальных журналов.
