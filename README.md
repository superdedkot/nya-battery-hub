# Nya Battery Hub 🐾

## Здоров, я Кот.

А это **Nya Battery Hub** — неофициальная адаптация BatteryHub для **Astra на Windows**. Чтобы заряд мышки, клавиатуры и наушников был под лапой. Без лишних движений — и с капелькой мяу.

Это не официальный релиз BatteryHub и не проект его автора. В основе сборщика — работа **ferloom и участников BatteryHub**. Спасибо им за ядро и поддержку устройств! Поддержка зависит от конкретной модели, универсальное чтение всех устройств не гарантируется.

- [Оригинальный BatteryHub](https://github.com/ferloom/Wireless-Device-Battery-Monitor)
- [ferloom — автор оригинального проекта](https://github.com/ferloom)
- [Кот на GitHub](https://github.com/superdedkot)
- [Телеграм Кота — @super_ded_kot](https://t.me/super_ded_kot)

Буду рад видеть вас в своём заброшенном Telegram-канале. Там пока тихо, но кот всё ещё где-то рядом. Мяу 🐈

## Возможности

- Страница Astra с зарядом, подключением, историей и оценкой оставшегося времени.
- Фоновый общий опрос примерно раз в минуту, пока работает плагин.
- Инструмент `battery_status` для помощника и штатный виджет Astra с фильтрами устройств.
- Опциональная компактная полоса на основной панели задач Windows: значок устройства и процент, подробности при наведении.
- Положение полосы: 0–8000 px от левого края, по умолчанию 1000; сохранённый выбор не сбрасывается. Реальное положение ограничивается шириной панели. Место среди кнопок Explorer не резервируется.
- Компактные индикаторы: цифры 16 px, значки 18 px. Hover-карточка стилизована под тёмную Astra; автоматической синхронизации темы нет.
- Голосовые напоминания через `host.speak()`: впервые при 10% и ниже, далее не чаще раза в 10 минут при заряде строго ниже 10%.

Полоса и виджет используют общий кэш, не запускают второй HID-сборщик. История хранится локально 7 дней. Для прогноза разряда нужны минимум час наблюдения и снижение на 5%; оценки не являются гарантией автономности.

## Ограничения

- Только Windows; встроенный сборщик предназначен для **windows-x64**, не `noarch`.
- Сон, старые данные и подтверждённая зарядка исключаются из голосовых напоминаний. Если драйвер не сообщает зарядку, её начало достоверно определить нельзя.
- Состояние антиспама голоса хранится в памяти и сбрасывается при перезапуске.
- Нужны разрешение `speak` и поддержка этого RPC хостом Astra. Локальный CLI 0.5.0 считает разрешение неизвестным; живая озвучка не подтверждена. Не считать эту функцию совместимой со всеми версиями Astra.
- Полоса — отдельное прозрачное окно Tkinter, не точная копия встроенной полоски оригинального BatteryHub. Нужен Python с Tkinter; нестандартные оболочки, вертикальные панели и разные DPI требуют отдельной проверки.
- Данные и настройки: `%LOCALAPPDATA%\Nya Battery Hub`. Без автозагрузки Windows и установки оригинального BatteryHub.

## Разработка и проверки

Плагин: ID `nya-akum`, версия **0.1.2**, native Rust launcher + Python SDK **0.6.5**.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests -v
node --check ui/app.js
node tests/ui-smoke.cjs
astra-plugin check . --strict
```

Для разработки подключите исходную папку в режиме разработки Astra. После изменения backend перезапустите плагин. Исходники и локальное подключение не заменяют публикацию в каталоге.

Native launcher встраивает Python-зависимости в Windows executable. Перед локальной
сборкой подготовьте их из lock-файла:

```powershell
python -m pip install -r requirements.lock
python -c "import site, shutil; from pathlib import Path; target=Path('runtime/site-packages'); shutil.rmtree(target, ignore_errors=True); shutil.copytree(site.getsitepackages()[0], target)"
cargo build --release --bin nya_akum
```

В опубликованный Windows bundle попадает этот embedded SDK, поэтому установленный
у пользователя Astra SDK не используется. Нужен только Python 3.11+; launcher
проверяет embedded `DesktopWidget` API до запуска backend и передаёт Astra-аргументы
без изменений.

### Встроенное ядро и исходники

`src/native/batteryhub-json.exe` — headless-сборщик оригинального BatteryHub, revision `64b34d0edbbde8bab4440e606ced49ee2c56f811`. Полные исходники этого revision находятся рядом в `src/native/batteryhub-source.tar`. Архив создан `git archive` из указанного revision; Python-адаптация и UI находятся в этом репозитории.

Для пересборки нужны Rust 1.99+, Windows MSVC build tools и Git:

```powershell
git clone https://github.com/ferloom/Wireless-Device-Battery-Monitor third_party/Wireless-Device-Battery-Monitor
git -C third_party/Wireless-Device-Battery-Monitor checkout 64b34d0edbbde8bab4440e606ced49ee2c56f811
python tools/build_collector.py
```

Скрипт собирает `batteryhub-json` через `cargo build --locked --release`, обновляет бинарник и архив исходников, затем выполняет диагностический опрос устройств. GUI, установщик и updater BatteryHub не запускаются. См. [THIRD_PARTY.md](THIRD_PARTY.md).

## Публикация в каталоге Astra

Репозиторий: https://github.com/superdedkot/nya-battery-hub

1. В [панели плагинов Astra](https://astra.minice.ai/plugins) привяжите этот репозиторий к своему аккаунту Minice.
2. Запишите выданную панелью binding-строку в `.well-known/astra-plugin-owner` по инструкции панели и закоммитьте **до тега**. Не публикуйте ключи авторизации; binding-строка — отдельное публичное доказательство привязки.
3. Пройдите проверки актуальным Astra CLI, включая поддержку разрешения `speak`.
4. После устранения ошибок поставьте тег `v0.1.1`. Официальный reusable workflow в `.github/workflows/release.yml` должен собрать релиз и GitHub attestation.
5. Проверьте assets релиза и подайте заявку через панель. Без успешной сборки и привязки каталог плагин не примет.

Загрузка исходников на GitHub сама по себе не означает, что плагин опубликован в каталоге.

## Лицензия

**GPL-3.0-or-later**, см. [LICENSE](LICENSE). Авторство исходного BatteryHub и его уведомления сохранены в архиве исходников. Адаптация для Astra: Super DeD KoT. При распространении бинарного сборщика предоставляйте соответствующие исходники и инструкции сборки вместе с лицензией.