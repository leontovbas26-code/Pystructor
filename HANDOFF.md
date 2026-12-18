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
- Web-редактор может запустить удалённую сборку `.exe`: браузер генерирует случайный пароль, пользователь сохраняет/копирует его и отправляет публичную GitHub issue с макетом и только RSA-OAEP/SHA-256-зашифрованным паролем. Windows runner GitHub Actions строит EXE из проверенной модели и упаковывает его во вложенный AES-256 ZIP; комментарий содержит artifact-ссылку. Artifact хранится 7 дней; для распаковки нужен сохранённый пароль и 7-Zip. Ограничения макета: один холст и до 200 элементов; для каждого аккаунта GitHub действует отдельная квота — не более 10 заявок на онлайн-сборку за скользящий час. В квоту входят все заявки аккаунта в окне, включая отклонённые сверх лимита. Фактическая параллельность зависит от GitHub Actions. Репозиторию требуется Actions secret `PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY`, содержащий приватный RSA-ключ; пароль не записывается в Actions-логи и не передаётся PyInstaller. Тексты макета публичны. Примерно через час cleanup-workflow закрывает issue, заменяет её заголовок/текущее описание нейтральным текстом, но сохраняет комментарий со ссылкой. История изменений и журналы Actions могут остаться. Страница не компилирует `.exe` локально в браузере.
- Desktop-проект собирается в Windows `.exe` сценарием `build_windows.bat` или вручную через GitHub Actions workflow `Build Windows desktop executable`.
- Старые проектные документы без размеров холста открываются как прежде: `840×520`.

## Форматы и безопасность

- `.pystructor` и `.json` — JSON-документ Pystructor с информацией о проекте, холстах, размерах, цвете и элементах.
- `.py` — самостоятельный Tkinter-экспорт текущего холста. Только экспорт Pystructor с корректной строкой `# Pystructor-Document: ...` можно восстановить как визуальный макет. Он читается как текст и не выполняется.
- `.bat` — локальный помощник PyInstaller для парного `.py`; он не является готовым `.exe`.
- Онлайн-сборка принимает сжатый JSON одного холста из публичной GitHub issue (`pystructor_app/online_build.py`). Пароль issue хранит только в виде RSA-OAEP/SHA-256 ciphertext; `scripts/decrypt-online-build-password.js` читает ключ из `PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY`, маскирует пароль и экспортирует его для следующего шага. Проверяются версия протокола, размер payload, число элементов и 24-символьный алфавитный пароль; исходный `.py` из заявки не принимается и не запускается. Python создаётся `generate_python()` из доверенной модели, PyInstaller получает argv-массив без shell и без переменной пароля, а Windows-процесс принудительно использует UTF-8 для кириллических имён. EXE шифруется в `Pystructor-EXE.zip` через AES-256, затем исходный `.exe` удаляется из временной папки.
- `.github/workflows/cleanup-build-issues.yml` каждые 5 минут находит build issues старше часа, закрывает их и заменяет заголовок/текущее описание нейтральным текстом. Комментарии с результатом и artifact-ссылкой сохраняются; историю изменений и Actions-логи workflow не удаляет.
- Кнопки сгенерированного интерфейса пока визуальные; обработчики и прикладная логика не задаются. Редактировать Python-код в конструкторе нельзя.

## Сборка Windows `.exe`

Чтобы собрать само настольное приложение на Windows 10/11:

1. Установить Python 3.12 с компонентом **Tcl/Tk** и launcher `py`.
2. В корне репозитория запустить `build_windows.bat`.
3. После завершения взять `dist\Pystructor.exe`.

Сценарий создаёт `.venv-build` и ставит закреплённые зависимости из `requirements-build.txt`. Первый запуск требует доступа к PyPI. Альтернатива — открыть **Actions → Build Windows desktop executable → Run workflow** и скачать artifact `Pystructor-Windows` после успешного выполнения; artifact хранится 30 дней.

Для макета из сайта: **«Код» → «Собрать .exe онлайн»** показывает пароль; пользователь должен скопировать/сохранить его до перехода к заполненной публичной issue. После отправки `.github/workflows/build-online-windows.yml` собирает EXE, упаковывает AES-256 ZIP и публикует Actions artifact на 7 дней. Для скачивания надо извлечь `Pystructor-EXE.zip` из artifact и распаковать в 7-Zip сохранённым паролем. До запуска workflow владелец репозитория должен вручную добавить соответствующий приватный RSA-ключ как **Settings → Secrets and variables → Actions → `PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY`**; сам ключ хранится вне Git в игнорируемом `.arena/keys/online-build-private.pem`. Не удалять/перегенерировать этот ключ без синхронной смены публичного ключа в `site/app.js`. Примерно через час cleanup-workflow `.github/workflows/cleanup-build-issues.yml` закрывает issue и заменяет её заголовок/текущее описание без payload; комментарии с результатом и ссылкой сохраняются. История изменений и Actions-логи могут оставаться. Для каждого аккаунта GitHub действует отдельная квота — не более 10 заявок на онлайн-сборку за скользящий час; в неё входят и отклонённые сверх лимита заявки этого аккаунта. Отклонённые заявки не запускают Windows runner. GitHub Actions также задаёт пределы доступности и параллельного запуска. Ограничения макета: один холст и 200 элементов; данные макета публичны, пароль в issue зашифрован. Workflow требует включённых Issues. Для приватного/крупного макета выбирайте экспорт `.py` + `.bat`: оба файла сохраняются рядом, на Windows устанавливаются Python и PyInstaller, после чего `.bat` собирает exe локально.

## Важные файлы

- `pystructor.py` — точка входа desktop-программы.
- `pystructor_core.py` — модель, валидация, история, сериализация, Python-экспорт/импорт и генератор `.bat`; модуль не зависит от Tkinter.
- `pystructor_app/` — UI на Tkinter: экран, документы, элементы, настройки холста, диалоги и просмотр кода.
- `site/index.html`, `site/styles.css`, `site/app.js` — адаптивный статический сайт без npm/backend-зависимостей для конструктора; онлайн-сборка открывает GitHub issue.
- `pystructor_app/online_build.py` — безопасное чтение JSON-заявки, запуск PyInstaller на Windows runner и AES-256 ZIP-упаковка.
- `scripts/decrypt-online-build-password.js` — RSA-OAEP/SHA-256-дешифрование из GitHub Secret, маскирование пароля и передача через `GITHUB_ENV`.
- `scripts/online-build-quota.js` — per-account quota helper, matched by GitHub user ID (login fallback), with a persistent build-request label, rolling-hour scan, issue-number ordering, and fail-closed behavior.
- `.arena/keys/online-build-private.pem` — игнорируемый Git приватный ключ для локальной загрузки в Actions Secret; не коммитить и не отправлять в чат.
- `pystructor_app/cleanup_build_issues.py` — закрытие и очистка публичных build issues старше часа; комментарии не удаляются.
- `tests/test_pystructor_core.py`, `tests/test_online_build.py`, `tests/test_cleanup_build_issues.py` — тесты модели, online-build payload/шифрования архива и очистки issue.
- `tests/test_site_app.js`, `tests/test_online_build_password.js`, `tests/test_online_build_quota.js` — web smoke-тесты и проверки RSA-пароля/глобальной квоты онлайн-сборки.
- `requirements-build.txt`, `requirements-online-build.txt`, `build_windows.bat` — закреплённые зависимости desktop/online Windows-сборки и PyInstaller/ZIP-AES.
- `.github/workflows/build-windows.yml` — ручная и tag-triggered Windows-сборка desktop-приложения.
- `.github/workflows/build-online-windows.yml` — квота 10 заявок на аккаунт GitHub за скользящий час; workflow сохраняет метку `pystructor-online-build` на issue, упорядочивает заявки аккаунта по номеру issue и отказывает без запуска Windows runner, если проверка не завершена или лимит превышен. Сборка принимает только issue с маркером и один холст.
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
python -m pip install --disable-pip-version-check -r requirements-online-build.txt
python -m unittest discover -s tests -v
python -m compileall -q pystructor.py pystructor_core.py pystructor_app tests
node --check site/app.js
node --check scripts/decrypt-online-build-password.js
node tests/test_site_app.js
node tests/test_online_build_password.js
```

Настоящий Tkinter-интерфейс и Windows `.exe` в Linux sandbox не запускались. Реальная GitHub Actions online-сборка не проверена: сначала добавить secret `PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY`, затем после публикации workflow в `main` выполнить пробную сборку тестового макета, скачать artifact, проверить пароль ZIP и комментарий. Перед релизом также выполнить на Windows ручную проверку: открыть старый `.pystructor`, настроить альбомный/книжный размер и цвет, проверить Undo/Redo, экспортировать/повторно импортировать `.py`, запустить сгенерированный `.bat`, а также собрать desktop `Pystructor.exe`.
