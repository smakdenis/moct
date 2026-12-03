# moct 2.3.0 verification

This version adds a selected Astra supervisor. The hook supplies stage selection before implementation, compact worker inputs, grouped work, local acceptance checks and use of the existing supervisor for difficult judgments. The optional `supervisor` confirmation rule permits the selected coordinator and prompt author. New Astra workers retain confirmation unless a separate guarded fallback rule applies. A matching bare pattern still requires confirmation. Existing `after-sol` preferences keep their original meaning.

The Python suite passed 96 tests, including the selected-supervisor path, cheaper worker dispatch, premium worker protection, bare-pattern precedence and the existing verified Sol fallback. The live measurements below belong to version 2.2.1. Token savings and result quality for the new supervisor workflow require a new matched live experiment.

# moct 2.2.1 verification

## The same cash-drawer task with and without moct

Two fresh Codex CLI sessions on one Mac used GPT-6 Luna at low effort, workspace-write permissions, the same starting Python function and ten acceptance checks fixed before the runs. The direct session had moct disabled. The second session received the identical request prefixed with “Мост, ”. The task was to count exact ways to dispense an amount from limited coin stocks, merge duplicate denominations and handle both dense and sparse inventories within a deadline. An independent run of the original acceptance file graded both final implementations.

| Whole turn | Input tokens | Cached input within input | Output tokens | Total tokens | Checks passed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct Luna | 217,319 | 198,400 | 1,980 | 219,299 | 10/10 |
| Luna with moct 2.2.1 | 74,529 | 61,056 | 1,441 | 75,970 | 10/10 |

The measured difference was **143,329 fewer tokens (65.36%)**, with a **0 percentage-point change** in the pass rate. Excluding cached input from both totals gives 20,899 and 14,914 tokens, a reduction of 5,985 (28.64%). The comparison measures token volume. There was no billing measurement. A previous moct 2.2.0 run of the same task passed 10/10 and used 234,484 tokens, 6.92% above the same direct baseline. A single pair cannot establish a typical saving.

## Conditional escalation on the Mac

The native Codex app server supplied the actual worker IDs, completed turns and per-response usage. Each response ID was counted once. The figures below include the last reply and all workers. The original checker and vendor sources were compared after the runs.

| Separate routing trial | Luna | Sol 6.2 | Astra 6.2 | Acceptance |
| --- | ---: | ---: | ---: | ---: |
| Sol repaired the cash calculation | 147,934 (28.02%) | 379,959 (71.98%) | 0 | 10/10 |
| Neither ready-made supplier module qualified | 294,696 (57.40%) | 87,722 (17.09%) | 131,024 (25.52%) | 6/6 |

In the supplier trial the instructions specified the diagnostic roles and model IDs. Sol evaluated the unmodified supplier modules. When its turn had ended, the coordinator ran the identical standalone check again. It still failed. The moct preflight then returned approval and Codex launched one Astra worker. Its adapter merged duplicate coin stocks and all six criteria passed. The percentages are independently rounded. This trial measures routing and does not compare the cost or quality of three alternative implementations.

Two other diagnostic attempts stopped before Astra. In one, workers named for Sol actually used Luna. In the other, the coordinator combined a file change and the repeated acceptance check in one command. The preflight denied both requests. The latter model response also stated a savings figure without a baseline. Its final native receipt correctly marked the comparison as unmeasured. Use the **whole-turn receipt** for reporting. All four separate routing trials together used 1,824,609 tokens including cached input.

To inspect these results on a new run, preserve the native Codex session and use the local inspector on the completed coordinator thread. For a direct comparison, supply matching task and check records as described in the README. The final hook notice and receipt can include the cost of generating the answer. The text generated before that point can only show a snapshot.

# moct 2.0.1 verification

A paired live run on the same Mac used the same five-row stock CSV, Russian request, Sol 6.1 Medium coordinator, sandbox and required output files. Both sessions started with fresh working directories. All three moct hooks had modified trust status in both runs. The skill was available. These measurements cover the direct-execution change under those conditions.

| Version | Models observed in Codex | Model responses | Total input + output tokens |
| --- | --- | ---: | ---: |
| 2.0.0 | Sol 6.1 Medium, Luna Low | 17 | 635,188 |
| 2.0.1 | Sol 6.1 Medium | 5 | 151,646 |

Both JSON reports matched the signed West records, including numeric zero, an unknown count, a known sum of 12 and a null full total. Each run also produced the requested Markdown report and routing note. The observed reduction was 76.13% on this one task. Totals include cached input and all recorded worker responses, with each response counted once. Actual charges and performance across unrelated workloads were not measured.

The audit used the native child-thread relationship, recorded model and effort, completed turn and per-response usage. Reproduce the audit on a persistent local run with `python3 tools/inspect_run.py THREAD_ID`.

# moct 2.0.0 verification

## Measured token usage

Four live Codex sessions ran two paired stock reconciliations with GPT-6 Luna at low reasoning effort. Both arms had the same task, fixed rules, expected JSON, read-only tools and default host settings. Each started in a fresh, empty directory. The direct arm received four branches. The scoped arm received the West branch, selected by the shipped offline stage planner. Each branch in the larger workbook contained 128 SKUs. The coordinator and scorer for this experiment were local deterministic code. This measures the effect of selecting inputs, not the cost of a full multi-agent conversation.

| Task | Direct input + output | Scoped input + output | Change in total tokens | Checks passed, direct / scoped |
| --- | ---: | ---: | ---: | ---: |
| Small four-branch note | 22,763 + 29 = 22,792 | 45,507 + 142 = 45,649 | 100.29% more | 6/6 and 6/6 |
| Four-branch workbook | 58,579 + 128 = 58,707 | 48,399 + 136 = 48,535 | 17.33% fewer | 6/6 and 6/6 |

The six checks covered the three expected keys, numeric zero, a missing count, the signed value, the known total and the unknown count. All four outputs were identical. In the small scoped run, the host executed an extra tool call and read the conversation context again. In the larger pair, both arms made a tool call. These are single observations per arm. Neither reached 20%. They establish equal quality on these checks. Improvement across tasks, models and clients has not been measured.

Counts use the client's final turn usage, including tool round trips. Cached input is already included in input, and reasoning tokens are included in output. The counts measure token volume. Actual prices and subscription quotas depend on the account and caching. For a live team, also include the chat coordinator, every worker, retries and final review.

## Reproduce the comparison

Use `python3 -B benchmarks/stock.py direct` and `python3 -B benchmarks/stock.py scoped` to print the matched inputs. Add `--workbook` for the larger pair. Run each in a fresh session with the same model, reasoning level and permissions. Score the final JSON with `python3 -B benchmarks/stock.py grade` on standard input.

To compare full task runs, save two JSON records and run `python3 -B tools/compare_usage.py baseline.json candidate.json`. Both records need the same task, conditions and check names. Set `complete_usage` only if all model calls are present. For example, a record for the small direct run has this structure.

```json
{
  "task": "West stock, small note",
  "conditions": "GPT-6 Luna Low, Codex, read-only, empty directory",
  "complete_usage": true,
  "calls": [{"input_tokens": 22763, "output_tokens": 29}],
  "checks": {"keys": true, "zero": true, "unknown": true, "signed": true, "total": true, "unknown_count": true}
}
```

## Installation and routing checks

The Python regression suite passed 84 tests on macOS, including safe migration of a single-plugin 1.4.0 home catalog, rollback, direct-route completion, dependency invalidation, worker input selection, cheapest-capable routing, and manual clients. The native macOS launcher was run twice against a disposable client directory containing spaces and non-ASCII text. Both skill bundles passed schema validation. Four Node tests checked the local installation page with macOS, Windows drive, Windows network-share and web URLs. The GitHub workflow runs installer and planner checks on macOS and Windows. Installing in the desktop interface ends with the user's own hook review.

---

# Проверка moct 1.7.0

Прошли 66 автоматических тестов. Новые проверки покрывают явный запуск авто, два разных маршрута в одном ходе, завершение без требования выдать промпт, отказ в запуске защищённой модели и сохранение защиты при уточнении в текущем ходе. Навык прошёл валидатор, а локальный Codex загрузил три обработчика и навык из 1.7.0 без ошибок разбора.

Установленный скрипт обработчика принял маршруты Terra и Luna, отклонил Astra на старте и при попытке передачи этапа, затем принял итог. Сценарий воспроизведён с тестовыми событиями и копией личного правила подтверждения. Живые вызовы моделей не выполнялись.

# Проверка moct 1.6.0

3 декабря 2026 года прошёл 61 автоматический тест. Сценарий из трёх этапов проверяет, что Codex позволяет одной подходящей модели выполнить два этапа подряд, запрашивает переключение для третьего и закрывает отметку о передаче после итоговой проверки. Отдельно проверены сохранение этапа при отсутствии входных данных, игнорирование строки статуса внутри копируемого промпта и защита дорогих моделей при ручном выборе. Обе версии навыка прошли валидатор. Тесты вызвали обработчики с тестовыми ответами, без обращения к языковым моделям.

# Проверка moct 1.5.0

2 декабря 2026 года прошли 57 автоматических тестов. Обе версии SKILL.md прошли валидатор навыков. Для трёх клиентов проверены установка и запуск локального скрипта выбора модели. На одинаковом примере со сканом он отсеял текстовую модель и выбрал из двух пригодных более дешёвый режим. Тарифы в этом примере тестовые. Проверены равные цены, частичные данные, несопоставимые единицы, отсутствие обязательной возможности и новая модель без известной цены.

Установленный обработчик Codex проверен отдельным процессом на изолированном состоянии чата с копией личного правила `gpt-*-astra`. Он остановил запрос на Astra до авторства, пропустил запрос на Sol, принял ранее сохранённый промпт из 8 793 непробельных знаков, остановил передачу на защищённую Astra и пропустил продолжение на Terra. Код этого прогона не отправлял запросов языковым моделям. Автоматические тесты проверяют механику выбора и передачи. Качество нового творческого ответа модели в этом прогоне не измерялось.

После просмотра в Codex повторный запрос hooks/list вернул enabled=true и trustStatus=trusted для UserPromptSubmit и Stop из moct 1.5.0. Обе внешние установки из распакованного архива также прошли проверку.

# Проверка moct 1.4.0

21 ноября 2026 года проверен новый развёрнутый формат. Прошли 42 автоматических теста. В том числе проверены длина единственного копируемого блока, ограничение размера самого промпта, короткий заказанный результат, режим «только промпт» и сохранение ручного переключения после исправления. Два одновременно вызванных обработчика смогли запросить только одно исправление для одного задания. Обе версии навыка прошли штатный валидатор.

На живом запросе к GPT-6.2 Sol Low требовался промпт для чёрно-белой афиши с тремя заданными строками. В первом запуске модель написала блок на 8 709 знаков без пробелов. После дополнительной служебной проверки последним сообщением стала отсылка к уже выданному промпту. Проверка этой последовательности на исправленном обработчике приняла исходный блок, запросила восстановление текста при появлении отсылки и приняла повторную полную выдачу. Эту проверку можно воспроизвести без обращения к модели в тестах обработчика.

В повторном запуске на том же однострочном запросе GPT-6.2 Sol Low вернула в последнем сообщении **один блок на 8 793 знака без пробелов**. Сверка двух ответов внутри этого хода показала один и тот же полный блок до и после служебной проверки. В нём сохранены строки «Поля», «Суббота, 18:00», «Вход свободный». Автор раскрыл композицию книжного разворота, типографику, сборку, проверки читаемости и формат выдачи. После блока он рекомендовал GPT-6.1 Terra Medium. Папка теста осталась пустой до окончания авторского хода. Во время этого прогона новые обработчики moct в Codex ожидали подтверждения доверия. Их решение на записи первого запуска проверено отдельно.

После подтверждения пользователя Codex вернул `enabled: true` и `trustStatus: trusted` для обоих обработчиков moct 1.4.0. Установленные команды в отдельной тестовой сессии запросили одно исправление короткого блока, приняли сохранённый ответ на 8 793 знака и повторно запросили полный текст при замене правильного ответа служебной отсылкой в новом сценарии. Проверка продолжения остановила выполнение на прежней модели и пропустила его после смены на Terra. Эта проверка использовала сохранённый ответ Sol.

Локальные копии Codex, DeepSeek Harness и Kimi Code сверены с комплектом. Загрузчик DeepSeek Harness обнаружил обновлённый пользовательский навык. Kimi Code показал команду `/skill:moct` в новой сессии. В этих двух клиентах размер блока проверяет модель по общей инструкции. В испытании их удалённым моделям задачу не отправляли.

## Проверка moct 1.3.0

19 ноября 2026 года пакет переименован в moct. Идентификатор Codex — `moct@moct`, навык — `$moct:moct`, команды внешних клиентов — `/moct` и `/skill:moct`. Репозиторий — `smakdenis/moct`.

Прошли 36 тестов, включая одновременное копирование прежнего профиля, сохранение ID и резервного файла, приоритет существующего нового профиля и удаление правила после миграции. Навыки Codex и внешних клиентов прошли штатный валидатор. Все внутренние ссылки проверены.

Новая версия установлена в Codex, DeepSeek Harness и Kimi Code. Старый most@most отключён. Прежние внешние навыки перенесены в резервные каталоги за пределами skills. Codex зарегистрировал moct:moct и оба новых обработчика. После подтверждения повторное чтение Codex показало `trusted` у обоих обработчиков. Файлы установленного пакета совпали с исходниками. Загрузчик Harness разрешил moct из пользовательского каталога, а новая сессия Kimi Code показала skill:moct через ACP.

Ниже сохранён исторический отчёт версии 1.2.0, выпущенной под прежним именем. Его проверки качества относятся к тому запуску.

---

# Проверка МОСТ

18 ноября 2026 года проверены Codex, DeepSeek Harness и Kimi Code на macOS. Навыки установлены в пользовательских каталогах этого компьютера.

| Среда | Что проверено |
| --- | --- |
| Codex | Штатный App Server вернул включённый `most:make-prompt` версии **1.2.0**. События `UserPromptSubmit` и `Stop` одновременно показали `enabled` и `trusted`. Файлы нативного модуля совпали с установленной копией. |
| DeepSeek Harness **0.2.2-rc.3** | Файловый загрузчик из установленного приложения обнаружил `most` в категории `user-dsh`, разрешил вызов пользователем и моделью, прочитал тело навыка и его каталог ресурсов. Путь совпал с `~/.dsh/skills/most`. В интерфейсе Harness команда навыка имеет вид `/most`. |
| Kimi Code **2.3.3** | В новой сессии клиент вернул `skill:most` через Agent Client Protocol. Затем `/skill:most` с тестовым заданием в изолированном профиле передал локальному тестовому серверу тело навыка, путь к инструкции и аргумент пользователя. Клиент получил ответ. |

В Harness проверено чтение каталога и тела навыка. В Kimi проверен также интерактивный путь через ACP. В отдельной пробе `kimi -p` передал строку с командой без раскрытия навыка, поэтому для явного вызова в инструкции указан интерактивный чат. Качество ответа их удалённых моделей на данном компьютере отдельно не измерялось. В обычном приложении Kimi предусмотрена ручная передача блока с вложениями. [Навыки DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) · [Навыки Kimi Code](https://github.com/MoonshotAI/kimi-code/blob/main/docs/en/customization/skills.md)

## Живой запрос в Codex

Экономичная GPT-6-Luna Low получила через обычный `codex exec` просьбу подготовить промпт для файла `result.json`. У книги A числовой остаток 0, у книги B остаток неизвестен. Модель прочитала установленный МОСТ, его переносимую инструкцию, профиль правил и каталог моделей. В **финальном** сообщении были один копируемый промпт, значения `0` и `null`, проверка типов, рекомендация модели и короткая причина. Стоимость при неизвестном тарифе модель обозначила как неизвестную. После ответа тестовая папка оставалась пустой.

Luna порекомендовала уже выбранную Luna и попросила выбрать её ещё раз. Для этого случая в обработчике предусмотрено явное **«продолжай в текущей модели»**. Прямой тест подтвердил, что обычное «продолжай» на прежней модели блокируется, явная команда разрешается, а при другом идентификаторе модели отметка удаляется. Переключение пользователем в графическом интерфейсе во время этого запуска не выполнялось. В более раннем тесте совмещённая просьба о промпте и немедленной реализации приводила к созданию файла автором, поэтому наиболее предсказуемый первый запрос — «сделай промпт».

## Повторное применение поправки

В отдельном временном профиле проверен пример с неизвестным остатком. Контрольные данные с `B = 0` провалили критерий неизвестного значения. С помощью установленного модуля Kimi сохранено правило различать ноль и `null`. Установленные модули DeepSeek Harness и Codex прочитали его для задач с данными. Для задачи на текст правило не выдавалось. В следующее примерное задание добавлена извлечённая проверка. Контрольные данные с `A = 0` и `B = null` прошли оба критерия. Удаление по ID из Harness убрало правило из всех трёх представлений. Для этой проверки использовались тестовые входы и ожидаемые значения. Личный профиль пользователя остался вне теста.

Прошли **35 автоматических тестов**. Они покрывают распознавание запросов, смену модели, доступность и возраст каталога, остановку, внешнюю передачу, одновременную установку, защиту пользовательских правок, область действия правила, повторную запись и удаление. Оба файла `SKILL.md` прошли валидатор. Синтаксис `install.command` проверен.

## Предыдущий живой пример Astra → Terra

В проверке 17 ноября авторский ход выполнила выбранная GPT-6 Astra Max. Готовый промпт без редактирования передан задаче с выбранной GPT-6.1 Terra Extra High. Terra создала «Атлас тихих мест». В браузере прошли по 106 проверок на ширинах 1440 и 390 пикселей. Сохранены тексты, бумажная палитра, указатель и логика фильтров. Полный проход стрелками по нативным выпадающим спискам остался непроверенным. Этот пример относится к версии 1.0.0. Выбранную модель исполнителя подтверждают метаданные задачи.
