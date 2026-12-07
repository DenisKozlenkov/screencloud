# ScreenCloud 1.5.3: исправление горячих клавиш и выбора монитора в Wayland

Готовая обвязка для ScreenCloud 1.5.3 AppImage в GNOME/Wayland. Не форк
ScreenCloud: сам AppImage не изменяется, все исправления устанавливаются в
домашний каталог пользователя.

## Что исправляется

1. **Горячие клавиши не работают в Wayland-приложениях.**
   ScreenCloud 1.5.3 регистрирует их через `XGrabKey` (X11). В Wayland-сессии
   клавиши из нативных Wayland-окон до XWayland не доходят. Обвязка переносит
   сочетания в пользовательские shortcuts GNOME (`gsettings`) и вызывает
   ScreenCloud через его локальный IPC.

2. **AppImage не находит уже запущенный экземпляр.**
   AppImage каждый раз монтируется в новый `/tmp/.mount_XXXX`, поэтому
   `QtSingleApplication` не может передать команду запущенному процессу.
   AppImage распаковывается в постоянный путь `~/.local/opt/screencloud-1.5.3`.

3. **`Shift+Alt+1` / `Shift+Alt+3` не срабатывают в GNOME.**
   Для Shift+цифра GTK ждёт символ (`exclam`, `numbersign`), а не цифру.
   Скрипт синхронизации преобразует такие сочетания правильно.

4. **Ctrl+1 и редактор.**
   По умолчанию Ctrl+1 использует встроенный оверлей ScreenCloud, чтобы после
   выделения открылась привычная панель сохранения/редактирования. Если
   оверлей открывается не на том мониторе, можно переключить Ctrl+1 на
   **штатный выбор области GNOME** через XDG-портал. Он всегда работает на
   мониторе с реальным курсором, но не открывает редактор ScreenCloud:
   скриншот сохраняется в `~/Pictures/Screenshot-N.png`, копируется в буфер
   обмена и показывается уведомление.

## Требования

Проверено на Ubuntu 24.04, GNOME 46, Wayland, два монитора 1920×1080.
Нужен установленный ScreenCloud 1.5.3 AppImage (официальный релиз).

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
  dconf-cli
```

- `python3-gi` — вызов XDG-портала и работа с D-Bus.
- `xdg-desktop-portal-gnome` — системный выбор области/окна.
- `xclip` — копирование изображения в буфер обмена.
- `libnotify-bin` — уведомления `notify-send`.
- `libglib2.0-bin` — `gsettings`/`gdbus`.
- `dconf-cli` — резервная копия настроек GNOME (необязательно, но полезно).

`gnome-shell` и `gsettings` уже есть в обычной GNOME-сессии.

## Установка

```bash
git clone git@github.com:DenisKozlenkov/screencloud.git
cd screencloud
./install.sh /opt/screencloud/ScreenCloud-v1.5.3-x86_64.AppImage
```

Если AppImage лежит в другом месте, передайте путь первым аргументом.
Если путь не указан, установщик ищет его в стандартных местах:

- `/opt/screencloud/ScreenCloud-v1.5.3-x86_64.AppImage`
- `~/ScreenCloud-v1.5.3-x86_64.AppImage`
- `~/Downloads/ScreenCloud-v1.5.3-x86_64.AppImage`

Установщик:

- делает резервную копию в `~/screencloud-backup-ГГГГММДД-ЧЧММСС/`;
- распаковывает AppImage в `~/.local/opt/screencloud-1.5.3/`;
- ставит скрипты в `~/.local/bin/` и `~/.local/lib/screencloud/`;
- создаёт ярлык в меню GNOME;
- переносит горячие клавиши из `ScreenCloud.conf` в GNOME;
- перезапускает ScreenCloud из стабильной копии.

Повторный запуск установщика безопасен: он заменяет свои файлы и записи
shortcuts, не трогая остальные пользовательские сочетания.

## Горячие клавиши

Берутся из `~/.config/screencloud/ScreenCloud.conf`. В текущей конфигурации:

- `Ctrl+2` — весь экран;
- `Ctrl+1` — выделение области (встроенный оверлей ScreenCloud с редактором);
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

### Переключить Ctrl+1 на системный выбор области GNOME

Если встроенный оверлей открывается не на том мониторе, можно использовать
штатный выбор GNOME. Он работает на мониторе с реальным курсором, но **не
открывает редактор ScreenCloud**: сохраняет файл в `~/Pictures` и копирует его
в буфер обмена.

1. Откройте настройки сочетаний GNOME (Settings → Keyboard → Custom
   Shortcuts) или отредактируйте команду нужного shortcut.
2. Замените команду
   `/home/ПОЛЬЗОВАТЕЛЬ/.local/bin/screencloud-trigger area`
   на
   `env SCREENCLOUD_AREA_MODE=portal /home/ПОЛЬЗОВАТЕЛЬ/.local/bin/screencloud-trigger area`.

Вернуть встроенный оверлей с редактором:
`env SCREENCLOUD_AREA_MODE=screencloud /home/ПОЛЬЗОВАТЕЛЬ/.local/bin/screencloud-trigger area`
(или просто уберите переменную).

## Проверка и диагностика

Лог приложения:

```bash
tail -f ~/.local/state/screencloud/screencloud.log
```

Посмотреть зарегистрированные сочетания:

```bash
gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings
```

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

- Захват активного окна (`Ctrl+3` / `Shift+Alt+3`) в ScreenCloud 1.5.3
  на Wayland может давать чёрный кадр: после запрета GNOME D-Bus вызова
  `ScreenshotWindow` приложение откатывается на старый X11-захват.
- По умолчанию Ctrl+1 использует встроенный оверлей ScreenCloud, поэтому
  после выделения открывается панель сохранения/редактирования. Если оверлей
  ошибается с монитором, включите `SCREENCLOUD_AREA_MODE=portal`: выбор
  области будет корректным на multi-monitor, но без редактора ScreenCloud.
  В этом режиме скриншот сохраняется в `~/Pictures` и копируется в буфер.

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
