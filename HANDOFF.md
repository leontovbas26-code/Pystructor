# Pystructor — handoff проекта

## Кратко

Pystructor содержит настольное приложение на Python/Tkinter и отдельную адаптивную браузерную версию в `site/`. Обе версии работают с совместимыми `.pystructor`/`.json`-документами. Визуальный конструктор поддерживает кнопки и текстовые элементы; генератор выдаёт запускаемый Tkinter-код.

## Возможности

- Создание одиночного файла или многофайлового проекта, открытие существующих и список недавних документов.
- Холсты с настраиваемыми размерами от 240 до 3840 px по каждой стороне; пресеты 16:9, 4:3 и 1:1, альбомная/книжная ориентация и цвет фона. Предпросмотр масштабируется независимо от фактического размера, который записывается в проект и экспортируемый код.
- Кнопки и текст: добавление, drag, удаление, надпись, координаты, размер шрифта, цвета заливки/текста; заливка текстового элемента может быть прозрачной.
- Desktop и web Undo/Redo с историей до 100 состояний; горячие клавиши не добавлялись.
- Python/Tkinter-код можно скопировать или экспортировать как `.py`. Экспорт включает строку-комментарий с base64 JSON-метаданными Pystructor, поэтому такой `.py` можно снова открыть как визуальный макет. Импорт проверяет метаданные и никогда не исполняет код; произвольный Python в макет не преобразуется.
- Из редактора можно выгрузить парный `.py` + Windows `.bat` для полностью локальной сборки интерфейса через PyInstaller.
- Web-редактор может запустить удалённую сборку `.exe`: после согласия пользователь отправляет публичную GitHub issue; Windows runner GitHub Actions проверяет только данные Pystructor, генерирует Python-код сам и публикует artifact-ссылку в комментарии. Ограничения: один холст, до 200 элементов, до трёх заявок в час на GitHub-аккаунт, artifact хранится 7 дней. Тексты макета публичны; никакие секреты передавать нельзя. Примерно через час cleanup-workflow закрывает issue, заменяет её заголовок/текущее описание нейтральным текстом, но сохраняет комментарий со ссылкой. История изменений и журналы Actions могут остаться. Страница не компилирует `.exe` локально в браузере.
- Desktop-проект собирается в Windows `.exe` сценарием `build_windows.bat` или вручную через GitHub Actions workflow `Build Windows desktop executable`.
- Старые проектные документы без размеров холста открываются как прежде: `840×520`.

## Форматы и безопасность

- `.pystructor` и `.json` — JSON-документ Pystructor с информацией о проекте, холстах, размерах, цвете и элементах.
- `.py` — самостоятельный Tkinter-экспорт текущего холста. Только экспорт Pystructor с корректной строкой `# Pystructor-Document: ...` можно восстановить как визуальный макет. Он читается как текст и не выполняется.
- `.bat` — локальный помощник PyInstaller для парного `.py`; он не является готовым `.exe`.
- Онлайн-сборка принимает сжатый JSON одного холста из публичной GitHub issue (`pystructor_app/online_build.py`). Проверяются версия протокола, размер payload и число элементов; исходный `.py` из заявки не принимается и не запускается. Python создаётся `generate_python()` из доверенной модели, PyInstaller получает argv-массив без shell, а Windows-процесс принудительно использует UTF-8 для кириллических имён.
- `.github/workflows/cleanup-build-issues.yml` каждые 5 минут находит build issues старше часа, закрывает их и заменяет заголовок/текущее описание нейтральным текстом. Комментарии с результатом и artifact-ссылкой сохраняются; историю изменений и Actions-логи workflow не удаляет.
- Кнопки сгенерированного интерфейса пока визуальные; обработчики и прикладная логика не задаются. Редактировать Python-код в конструкторе нельзя.

## Сборка Windows `.exe`

Чтобы собрать само настольное приложение на Windows 10/11:

1. Установить Python 3.12 с компонентом **Tcl/Tk** и launcher `py`.
2. В корне репозитория запустить `build_windows.bat`.
3. После завершения взять `dist\Pystructor.exe`.

Сценарий создаёт `.venv-build` и ставит закреплённые зависимости из `requirements-build.txt`. Первый запуск требует доступа к PyPI. Альтернатива — открыть **Actions → Build Windows desktop executable → Run workflow** и скачать artifact `Pystructor-Windows` после успешного выполнения; artifact хранится 30 дней.

Для макета из сайта: **«Код» → «Собрать .exe онлайн»** открывает заполненную публичную issue. После отправки файл собирается workflow `.github/workflows/build-online-windows.yml` и выдаётся как artifact на 7 дней. Примерно через час cleanup-workflow `.github/workflows/cleanup-build-issues.yml` закрывает issue и заменяет её заголовок/текущее описание без payload; комментарии с результатом и ссылкой сохраняются. История изменений и Actions-логи могут оставаться. Сборка ограничена тремя запросами в час на аккаунт, одним холстом и 200 элементами; это публичный сервис без передачи секретов. Workflow подключается после публикации изменений в `main` и требует включённых Issues. Для приватного/крупного макета выбирайте экспорт `.py` + `.bat`: оба файла сохраняются рядом, на Windows устанавливаются Python и PyInstaller, после чего `.bat` собирает exe локально.

## Важные файлы

- `pystructor.py` — точка входа desktop-программы.
- `pystructor_core.py` — модель, валидация, история, сериализация, Python-экспорт/импорт и генератор `.bat`; модуль не зависит от Tkinter.
- `pystructor_app/` — UI на Tkinter: экран, документы, элементы, настройки холста, диалоги и просмотр кода.
- `site/index.html`, `site/styles.css`, `site/app.js` — адаптивный статический сайт без npm/backend-зависимостей для конструктора; онлайн-сборка открывает GitHub issue.
- `pystructor_app/online_build.py` — безопасное чтение JSON-заявки и запуск PyInstaller на Windows runner.
- `pystructor_app/cleanup_build_issues.py` — закрытие и очистка публичных build issues старше часа; комментарии не удаляются.
- `tests/test_pystructor_core.py`, `tests/test_online_build.py`, `tests/test_cleanup_build_issues.py` — тесты модели, online-build payload и очистки issue.
- `tests/test_site_app.js` — smoke-тесты web-модели, round-trip `.py`, canvas undo/redo и передачи заявки в GitHub Actions.
- `requirements-build.txt`, `build_windows.bat` — закреплённая Windows-сборка desktop-приложения и PyInstaller.
- `.github/workflows/build-windows.yml` — ручная и tag-triggered Windows-сборка desktop-приложения.
- `.github/workflows/build-online-windows.yml` — проверка квоты и Windows-сборка одного холста по публичной issue.
- `.github/workflows/cleanup-build-issues.yml` — плановая очистка описаний build issues каждые 5 минут.
- `.github/workflows/tests.yml` — Python/Node проверки на каждый PR в `main` и push в `main`.
- `.github/workflows/deploy-pages.yml` — публикация только `site/` на GitHub Pages.
- `README.md`, `site/README.md` — инструкции.

## Запуск и проверки

Запуск desktop на Windows с Python/Tkinter:

```powershell
python pystructor.py
```

Локальный сайт из корня репозитория:

```bash
python -m http.server 8000 --bind 0.0.0.0 --directory site
```

Откройте `http://localhost:8000`; с iPhone в той же Wi-Fi сети используйте IP-адрес компьютера.

Проверки:

```bash
python -m unittest discover -s tests -v
python -m compileall -q pystructor.py pystructor_core.py pystructor_app tests
node --check site/app.js
node tests/test_site_app.js
```

Настоящий Tkinter-интерфейс и Windows `.exe` в Linux sandbox не запускались. GitHub Actions online-build workflow не триггерился с этой feature-ветки: после публикации workflow в `main` выполнить пробную сборку тестового макета и проверить комментарий с artifact-ссылкой. Перед релизом также выполнить на Windows ручную проверку: открыть старый `.pystructor`, настроить альбомный/книжный размер и цвет, проверить Undo/Redo, экспортировать/повторно импортировать `.py`, запустить сгенерированный `.bat`, а также собрать desktop `Pystructor.exe`.
