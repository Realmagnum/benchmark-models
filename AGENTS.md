# Работа с benchmark-models

- Перед новой задачей ищи релевантный контекст в Hindsight. Если он недоступен, сообщи об этом и продолжай с текущими файлами.
- Начни с карты в `README.md`; для результатов используй `docs/RESULTS/README.md`. Если карта уже прочитана в этой задаче, повторять её вывод не нужно. Новые файлы ищи адресно (`rg --files docs`); весь журнал и все отчёты подряд не загружай.
- До изменения области прочитай документы по нужному маршруту и сверь утверждения с действующим скриптом, конфигурацией и доступными проверками. Ограничения и исключения — в `docs/TASKS.md` и плане конкретного эксперимента; условия выводов — в `docs/FINDINGS.md` и исходном отчёте.
- Перед правкой документации прочитай `docs/document_writing.md`. Сохраняй публичные пути и исторические свидетельства; обновляй карту при добавлении документа.
- `docs/SUMMARY.md` — снимок сентября 2026; `docs/LOG-autonomous.md` — история. План, выбранный профиль, успешный запуск и подтверждённая нагрузочная стабильность — разные статусы.
- Для нового эксперимента следуй `docs/EXPERIMENT_WORKFLOW.md` и начинай с одного ID и manifest; не создавай дубли runner/plan/evidence в нескольких папках.
- `D:\AI` — единственный canonical root моделей, runtime и raw evidence. В активных командах используй пути из `catalog_models.yaml`; старые `D:\LMStudio`/project-local пути оставляй только в датированной истории, явно помеченной как историческая.
- Raw logs, datasets, build trees, weights и runtime files не добавляй в Git. Raw evidence сохраняй в `D:\AI\evidence\benchmark-models\<ID>\<run-id>`; в Git — reproducible source, manifest и компактный итог.
- Не удаляй ignored runtime/source trees, данные или исторические логи без проверки file identity, Git/source status, consumer references и сохранённой canonical копии. Предпочитай recoverable archive/move, а не потерю единственного evidence.
- После явной просьбы коммитить/push использовать author и committer `realmagnum@gmail.com`, проверять точную ветку/base/head и staged diff; не переписывать уже опубликованную историю.

## Маскирование данных перед публикацией

Репозиторий публичный (`Realmagnum/benchmark-models`). Хост `srv-test` и канонические пути `D:\AI` / `D:\!Projects` оставляем как есть, остальное маскируем:

| Категория | Было | Стало |
|---|---|---|
| e-mail авторов | `realmagnum@gmail.com`, `realmagnum@gmail.com`, noreply-адреса | `realmagnum@gmail.com` |
| имена авторов | `Hermes Agent`, `realmagnum` | `Realmagnum` |
| внутренний домен | `git.example.invalid` | `git.example.invalid` |
| внутренний домен | `router.example.invalid` | `router.example.invalid` |
| логин/владелец | `realmagnum` (отдельное слово) | `realmagnum` |
| Linux-путь | `/run/media/realmagnum` | `/run/media/realmagnum` |
| Windows-путь | `C:\Users\realmagnum` | `C:\Users\realmagnum` |
| home-путь | `/home/realmagnum` | `/home/realmagnum` |
| Tailscale-узел | `100.64.0.0` | `100.64.0.0` |

**Не маскировать:** `srv-test`, `srv-test.ts.rmg7.com`, приватные и заведомо фиктивные IP (`192.168.*`, `10.10.*`, `1.2.3.4`, `256.1.1.1`, `127.0.0.1`), `D:\AI`, `D:\!Projects`, тексты в `corpus/`.

Процедура (только по явной просьбе: перезаписывает опубликованную историю): `git filter-repo` с `--name-callback`, `--email-callback`, `--blob-callback` и `--message-callback` — менять надо и содержимое файлов, и сообщения коммитов. После перезаписи сделать force-push во все удалённые копии и сверить `git log --format='%an <%ae>'`, `git grep` по запрещённым шаблонам и отсутствие токена в `remote.origin.url`.

Секреты в Git не добавлять: `artifacts/api_key.txt` уже в `.gitignore`; токены хранить в credential helper, а не в URL remote.

Этот файл служит точкой входа для Codex. Другим агентам маршрут доступен через README; отдельные конкурирующие файлы инструкций без необходимости не создавай.
