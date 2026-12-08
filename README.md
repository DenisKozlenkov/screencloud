# ScreenCloud 1.5.x / 1.6.x: горячие клавиши и выбор монитора в Wayland

Готовая обвязка для ScreenCloud AppImage (проверено на 1.5.3 и 1.6.2) в GNOME/Wayland. Не форк
ScreenCloud: сам AppImage не изменяется, все исправления устанавливаются в
домашний каталог пользователя.

## Что исправляется

1. **Горячие клавиши не работают в Wayland-приложениях.**
   ScreenCloud 1.5.x/1.6.x регистрирует их через `XGrabKey` (X11). В Wayland-сессии
   клавиши из нативных Wayland-окон до XWayland не доходят. Обвязка переносит
   сочетания в пользовательские shortcuts GNOME (`gsettings`) и вызывает
   ScreenCloud через его локальный IPC.

2. **AppImage не находит уже запущенный экземпляр.**
   AppImage каждый раз монтируется в новый `/tmp/.mount_XXXX`, поэтому
   `QtSingleApplication` не может передать команду запущенному процессу.
   AppImage распаковывается в постоянный путь `~/.local/opt/screencloud`.

3. **`Shift+Alt+1` / `Shift+Alt+3` не срабатывают в GNOME.**
   Для Shift+цифра GTK ждёт символ (`exclam`, `numbersign`), а не цифру.
   Скрипт синхронизации преобразует такие сочетания правильно.

4. **Ctrl+1 на мониторе с курсором и с редактором.**
   Встроенный оверлей ScreenCloud читает `QCursor::pos()` внутри XWayland, а
   на multi-monitor Wayland эта позиция может быть устаревшей. В комплект
   входит маленькое GNOME Shell-расширение `screencloud-pointer@kozlenkov`:
   оно отдаёт реальную позицию курсора, а helper перед открытием оверлея
   переставляет XWayland-указатель на неё. В результате Ctrl+1 открывается
   на нужном мониторе и после выделения показывает панель
   сохранения/редактирования ScreenCloud.

## Требования

Проверено на Ubuntu 24.04, GNOME 46, Wayland, два монитора 1920×1080.
Нужен установленный ScreenCloud AppImage (официальный релиз 1.5.x или 1.6.x).
GNOME Shell-расширение рассчитано на GNOME 45–50; установщик дополнительно
добавляет версию Shell, которая реально запущена на машине.

Пакеты:

```bash
sudo apt update
sudo apt install \
  python3-gi \
  gir1.2-glib-2.0 \
  xdg-desktop-portal-gnome \
  xclip \
  libnotify-bin \
  libglib2.0-bin \
  libxcb-cursor0 \
  dconf-cli
```

- `python3-gi` — вызов XDG-портала и работа с D-Bus.
- `xdg-desktop-portal-gnome` — системный выбор области/окна.
- `xclip` — копирование изображения в буфер обмена.
- `libnotify-bin` — уведомления `notify-send`.
- `libglib2.0-bin` — `gsettings`/`gdbus`.
- `libxcb-cursor0` — нужен Qt6/xcb в ScreenCloud 1.6.x.
- `dconf-cli` — резервная копия настроек GNOME (необязательно, но полезно).

`gnome-shell` и `gsettings` уже есть в обычной GNOME-сессии.

## Установка

```bash
git clone git@github.com:DenisKozlenkov/screencloud.git
cd screencloud
./install.sh ~/Downloads/ScreenCloud-v1.6.2-x86_64.AppImage
```

Если AppImage лежит в другом месте, передайте путь первым аргументом.
Если путь не указан, установщик ищет его в стандартных местах:

- `/opt/screencloud/ScreenCloud-v*-x86_64.AppImage`
- `~/ScreenCloud-v*-x86_64.AppImage`
- `~/Downloads/ScreenCloud-v*-x86_64.AppImage`

Установщик:

- делает резервную копию в `~/screencloud-backup-ГГГГММДД-ЧЧММСС/`;
- распаковывает AppImage в `~/.local/opt/screencloud/`;
- ставит скрипты в `~/.local/bin/` и `~/.local/lib/screencloud/`;
- создаёт ярлык в меню GNOME;
- ставит GNOME Shell-расширение `screencloud-pointer@kozlenkov`;
- переносит горячие клавиши из `ScreenCloud.conf` в GNOME;
- перезапускает ScreenCloud из стабильной копии.

**Один раз после установки перелогиньтесь** (logout → login). GNOME сканирует
новые расширения только при старте сессии. После перелогина Ctrl+1 будет
работать и на мониторе с курсором, и с панелью ScreenCloud. До перелогина
Ctrl+1 всё равно открывает оверлей ScreenCloud с редактором; если он оказался
не на том мониторе, переключите экран стрелками ←/→ прямо в оверлее.

### Pointer bridge в репозитории

Привязка Ctrl+1 к монитору с курсором — это не настройка ScreenCloud, а
маленькое GNOME Shell-расширение:

- `gnome-shell-extension/screencloud-pointer@kozlenkov/metadata.json`
- `gnome-shell-extension/screencloud-pointer@kozlenkov/extension.js`
- `lib/warp-pointer.py` — переносит XWayland-указатель на реальную позицию.

`install.sh` копирует расширение в
`${XDG_DATA_HOME:-~/.local/share}/gnome-shell/extensions/screencloud-pointer@kozlenkov/`
и включает UUID в `org.gnome.shell enabled-extensions`. `uninstall.sh` удаляет
и файлы, и UUID.

Установщик учитывает XDG-каталоги:

- `XDG_DATA_HOME` (по умолчанию `~/.local/share`) — расширение GNOME Shell и
  ярлык приложения;
- `XDG_STATE_HOME` (по умолчанию `~/.local/state`) — логи и резервные копии
  горячих клавиш;
- `XDG_CONFIG_HOME` (по умолчанию `~/.config`) — `ScreenCloud.conf`.

Это важно на ПК, где `XDG_DATA_HOME` отличается от `~/.local/share`: раньше
расширение могло попасть не в тот каталог, который сканирует GNOME Shell.

### Почему на новом ПК нужен один logout/login

GNOME Shell сканирует каталог расширений **только при старте сессии**.
Установка файлов и включение через `gsettings` во время уже запущенной
сессии не загружает новое расширение — это ограничение GNOME, а не
установщика. Поэтому:

- первый раз на новом ПК — один раз выйти из сессии и войти снова;
- после этого расширение уже известно Shell, и повторная
  установка/обновление обычно подхватывается без logout (установщик вызывает
  `gnome-extensions enable` и проверяет `GetPointer`);
- если проверка всё равно говорит «not loaded», нужен ещё один logout/login.

Проверка:

```bash
gdbus call --session \
  --dest org.kozlenkov.ScreenCloud \
  --object-path /org/kozlenkov/ScreenCloud \
  --method org.kozlenkov.ScreenCloud.GetPointer
```

### Обновление версии

Версия определяется по имени AppImage (`ScreenCloud-v1.6.2-x86_64.AppImage` →
`1.6.2`). Установщик кладёт её в `~/.local/opt/screencloud-1.6.2/` и обновляет
симлинк `~/.local/opt/screencloud`. Старая версия остаётся рядом для отката.

```bash
./install.sh ~/Downloads/ScreenCloud-v1.6.2-x86_64.AppImage
```

Повторный запуск установщика безопасен: он заменяет свои файлы и записи
shortcuts, не трогая остальные пользовательские сочетания.

## Горячие клавиши

Берутся из `~/.config/screencloud/ScreenCloud.conf`. В текущей конфигурации:

- `Ctrl+2` — весь экран;
- `Ctrl+1` — выделение области (оверлей ScreenCloud + панель/редактор;
  монитор определяется через pointer bridge);
- `Ctrl+3` — активное окно.

Если в конфиге стоят стандартные `Shift+Alt+1/2/3`, установщик
зарегистрирует их корректно (с преобразованием Shift+цифра в символ).

Захват всего экрана (`Ctrl+2` / `Shift+Alt+1`) зависит от настройки:

```ini
[main]
capture-multiple-monitors=false
```

- `false` — снимается только монитор, на котором находится курсор;
- `true` — снимаются все мониторы одним изображением.

Если Ctrl+2 снимает оба монитора, установите `false`.

После изменения горячих клавиш в ScreenCloud (Preferences → Hotkeys)
выполните:

```bash
~/.local/lib/screencloud/sync-hotkeys.py
```

### Режимы Ctrl+1

По умолчанию используется `SCREENCLOUD_AREA_MODE=screencloud`: всегда
открывается родной оверлей ScreenCloud, после выделения появляется
панель/редактор. Если pointer bridge уже загружен, указатель перед открытием
переносится на реальную позицию курсора.

Дополнительные режимы:

```bash
# Автоматически: pointer bridge, если загружен, иначе системный выбор GNOME
env SCREENCLOUD_AREA_MODE=auto /home/ПОЛЬЗОВАТЕЛЬ/.local/bin/screencloud-trigger area

# Всегда системный выбор GNOME (монитор правильный, редактора нет)
env SCREENCLOUD_AREA_MODE=portal /home/ПОЛЬЗОВАТЕЛЬ/.local/bin/screencloud-trigger area
```

## Проверка и диагностика

Лог приложения:

```bash
tail -f ~/.local/state/screencloud/screencloud.log
```

Посмотреть зарегистрированные сочетания:

```bash
gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings
```

После перелогина проверить pointer bridge:

```bash
gdbus call --session \
  --dest org.kozlenkov.ScreenCloud \
  --object-path /org/kozlenkov/ScreenCloud \
  --method org.kozlenkov.ScreenCloud.GetPointer
```

Команда должна вернуть текущие координаты курсора, например `(2200, 200)`.
Если возвращается ошибка `ServiceUnknown`, расширение ещё не загружено —
нужен logout/login. До этого Ctrl+1 открывает оверлей с редактором, но
монитор может определяться по устаревшей XWayland-позиции; переключайте
экран стрелками ←/→ в оверлее.

Если после Ctrl+1 не появляется панель **Save Screenshot**, проверьте
настройку:

```bash
grep show-save-dialog ~/.config/screencloud/ScreenCloud.conf
```

Должно быть `show-save-dialog=true`. Если стоит `false`, ScreenCloud
отправляет снимок сразу в `current-uploader` (например, на FTP) и панель не
показывает. Вернуть панель:

```bash
sed -i 's/^show-save-dialog=false/show-save-dialog=true/' \
  ~/.config/screencloud/ScreenCloud.conf
```

В открывшейся панели нажмите на превью с подписью **Click to edit**, чтобы
открыть редактор аннотаций ScreenCloud.

Если после нажатия Ctrl+1 не появляется встроенный оверлей ScreenCloud,
проверьте лог приложения. Если вы включили режим портала
(`SCREENCLOUD_AREA_MODE=portal`) и системный выбор области не появился,
проверьте, что портал установлен и запущен:

```bash
gdbus introspect --session \
  --dest org.freedesktop.portal.Desktop \
  --object-path /org/freedesktop/portal/desktop
```

## Удаление

```bash
./uninstall.sh
```

Скрипт удаляет добавленные файлы и только свои записи shortcuts в GNOME.
Исходный AppImage в `/opt` или `~/` не изменяется.

Если нужно вернуть старый `ScreenCloud.conf`, передайте каталог резервной
копии:

```bash
./uninstall.sh ~/screencloud-backup-20261207-094227
```

## Ограничения

- Захват активного окна (`Ctrl+3` / `Shift+Alt+3`) в ScreenCloud 1.5.x/1.6.x
  на Wayland может давать чёрный кадр: после запрета GNOME D-Bus вызова
  `ScreenshotWindow` приложение откатывается на старый X11-захват.
- Pointer bridge (`screencloud-pointer@kozlenkov`) становится активным
  только после одного logout/login. До этого Ctrl+1 всё равно открывает
  оверлей ScreenCloud с редактором, но монитор может определяться по
  устаревшей XWayland-позиции. Переключить экран в оверлее можно стрелками
  ←/→. Режим `SCREENCLOUD_AREA_MODE=portal` даёт правильный монитор без
  редактора.

## Как это работает

- `bin/screencloud` запускает распакованную копию из постоянного пути.
- `bin/screencloud-trigger` запускает ScreenCloud при необходимости и
  передаёт ему `fullscreen` / `area` / `window` через локальный сокет
  `QtSingleApplication`.
- `lib/sync-hotkeys.py` читает `ScreenCloud.conf` и обновляет только три
  пользовательских shortcuts GNOME.
- `lib/area-portal.py` вызывает `org.freedesktop.portal.Screenshot` с
  `interactive=true`, получает файл, копирует его в буфер и показывает
  уведомление.

## Лицензия

Скрипты и документация этого репозитория — MIT (см. `LICENSE`).
ScreenCloud — отдельный проект под GPL-2.0; его AppImage здесь не
распространяется.
