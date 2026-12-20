# Обложки для фильмов

Обложки подтягиваются **на ПК при сборке**, ключ хранится локально.
В git и в чат ключ не попадает. В `data/movies.json` попадают только URL постеров.

## Вариант A (рекомендуется): TMDB

Если `dev.kinopoisk.ru` / kinopoisk.dev недоступен, используйте TMDB.

1. Зарегистрируйтесь на https://www.themoviedb.org/ и создайте API key (v3) в настройках разработчика.
2. Создайте локальный файл:

`C:\Users\Vitalii\Desktop\VPN\msx-host\local\tmdb.key`

Внутри — только ключ одной строкой (без `api_key=`, без кавычек).

```powershell
New-Item -ItemType Directory -Force "C:\Users\Vitalii\Desktop\VPN\msx-host\local"
notepad "C:\Users\Vitalii\Desktop\VPN\msx-host\local\tmdb.key"
```

3. Запустите сборку:

```powershell
cd C:\Users\Vitalii\Desktop\VPN\msx-host
python build.py
```

Ожидаемый вывод:

```text
covers provider: tmdb
covers: 21 of 24
```

Кэш сохранится в `local/covers.json`.

## Вариант B: kinopoisk.dev (если сайт доступен)

1. Получите ключ на https://dev.kinopoisk.ru/ (или рабочем зеркале kinopoisk.dev).
2. Сохраните ключ в `C:\Users\Vitalii\Desktop\VPN\msx-host\local\kinopoisk.key` (одна строка).
3. Запустите `python build.py`.

## Вариант C: вручную без API

Можно не использовать API вообще:

1. Создайте/отредактируйте `C:\Users\Vitalii\Desktop\VPN\msx-host\local\covers.json`.
2. Укажите точные названия фильмов (как в меню) и URL картинок:

```json
{
  "Interstellar": "https://image.tmdb.org/t/p/w500/...",
  "Брат": "https://...jpg"
}
```

3. Запустите `python build.py` — скрипт подставит URL из кэша в `data/movies.json`.

`null` в кэше означает “не найдено”; можно заменить вручную на URL.

## Публикация

После сборки закоммитьте/запушьте только `data/movies.json` (и другие `data/*.json`, если меняли их).
**Не коммитьте** `local/` и `*.key` (они уже в `.gitignore`).

```powershell
cd C:\Users\Vitalii\AppData\Local\Temp\opencode\msx-repo10
Copy-Item "C:\Users\Vitalii\Desktop\VPN\msx-host\data\movies.json" ".\data\movies.json" -Force
git add data/movies.json
git commit -m "Add movie covers"
git push
```

## Если обложки не появились

- `covers: 0 of 24` — ключ не найден/пустой или API недоступен.
- `401/403` — неверный/неактивный ключ.
- `429` — лимит API, повторите позже (уже найденное останется в `local/covers.json`).
- Нет постера у конкретного фильма — добавьте URL вручную в `local/covers.json` и пересоберите.
- На ТВ не видно — дождитесь обновления GitHub Pages и перезапустите MSX/обновите список.
