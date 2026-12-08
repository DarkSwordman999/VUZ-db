# Установка и запуск

Понадобятся Python 3, запущенный PostgreSQL и клиентские команды `createdb` и `psql` в PATH. CI проверяет PostgreSQL 18. Для настольного интерфейса нужен Tkinter, а для команды `./help` — Bash. В Windows можно использовать Git Bash или команды Python и psql в PowerShell.

Скачайте ZIP со [страницы OULAD в UCI](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset). Импорт принимает архив с семью CSV в корне. Для распакованного журнала активности требуется около 454 МБ временного места. PostgreSQL дополнительно расходует место на таблицы, журнал транзакций и построение агрегатов.

```sh
createdb vuz_oulad
./help import "/path/to/oulad.zip"
./help reports
./help app
```

В PowerShell используйте:

```powershell
createdb vuz_oulad
python setup/import_oulad.py "C:/path/to/oulad.zip"
psql -X -v ON_ERROR_STOP=1 -d vuz_oulad -f queries/oulad.sql
python app/gui.py
```

Подключение задаётся через `PGHOST`, `PGPORT` и `PGUSER`. Для `./help` имя базы берётся из `PGDATABASE`, по умолчанию используется `vuz_oulad`. При прямом запуске Python-скриптов другую базу можно указать через `--database ИМЯ`. Для парольной аутентификации можно использовать `.pgpass` или `%APPDATA%/postgresql/pgpass.conf` в Windows.

Повторный импорт заменяет содержимое схемы `oulad` в той же базе и пересчитывает агрегаты. Роль импорта должна иметь права на создание схемы и изменение её таблиц. При ошибке транзакция откатывается. Если база заполнена, запускать `createdb` повторно не нужно.

| Симптом | Что проверить |
|---|---|
| `psql` или `createdb` отсутствует | Клиент PostgreSQL установлен и добавлен в PATH. |
| Ошибка подключения | Сервер запущен, имя базы и параметры подключения верны. |
| `unexpected CSV header` | Передан архив UCI с исходными именами и порядком колонок. |
| `No space left on device` | Есть место в каталоге временных файлов Python и на диске PostgreSQL. |
| `ModuleNotFoundError: tkinter` | Установлен Tkinter для используемой версии Python. Для Debian и Ubuntu это пакет `python3-tk`. |
