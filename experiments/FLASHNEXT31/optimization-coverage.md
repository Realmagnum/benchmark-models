# Unsloth UD-IQ3_XXS — покрытие оптимизации

Состояние 2026-11-07. Этот документ дополняет [план](plan.md). Статус завершения определяется raw result, engine argv и проверкой ответов.

| Семейство | Выполненное сравнение | Область вывода |
|---|---|---|
| Драфтер | 14 режимов: MTP2/3/4/6/8, без lookup, chain, lookup-only, verify-only, DFlash2 conf .35/.5/.65 и spec4/8 | Свежий 64K code и 10K copy по 512 output, n=1 screening |
| Эксперты в RAM | budget 8/24/28/32/36/40, native mmap, resident complement, arena auto | Фактическое размещение подтверждается engine.log, заданный бюджет иногда clamp |
| PLE | direct/mmap при budget28, direct/locked RAM при budget8 | Table locked RAM реально включилась, выигрыш не найден |
| CPU | 4/5/6 workers | Один CPU i5, default5 предпочтительнее4, 6 не дал большого выигрыша |
| MTP precision/threshold | Q4 all, minp0.35 | Q4 медленнее; minp0.35 проверен на250K |
| Prefill | auto8192/16384/32768 | auto16K и32K выбрали одинаковые11008, PP около1307 на64K |
| Adaptive cache | async1, per-layer, auto fallback | async дал заметный decode gain, per-layer не выиграл |
| KV streaming | resident32K/24K/20K на256K, окна192K/128K/64K | Для приоритета контекста оптимум20K streaming, большой выигрыш не найден |
| Tail skip | 0/7 | tail7 ускоряет, меняет вычисление и требует качества |
| Длинные запросы | 4 финалиста на128K code,250K retrieval/code/linked | Свежие входы безreuse, все4 retrieval и linked прошли |
| Комбинация | budget32 async conf.65 + auto16K | 128K завершён,250K идёт |
| KV precision и дополнительные оптимизации | k8v4/q4, prefill head alias, resident overlap, pin-by-need, large pages | В очереди, реальное включение требуется подтвердить логом |
| Полная проверка Unsloth | Батарея качества и часовая нагрузка победителя | В очереди послеcombined |
| Windows commit/pagefile | System-managed, лимит во время проб85.7–92.8GiB, предупреждения сохранены | Изменение глобального pagefile не выполнено. Full arena один раз поместилась с1.1GiB headroom, затем fallback |
| Контроль качества | Retrieval/linked на250K и кодовые smoke | Полная оценка агента и бенчмарки TerminalBench/DeepSWE не выполнены |

Не каждая комбинация флагов имеет смысл на одном GPU. Multi-GPU, layer-split pipeline и NUMA CPU другого класса требуют другого стенда. Диагностические native-kernel флаги, отключение модельных слоёв и GPU-only replay не измеряют тот же полный инференс. Их наличие в help не означает, что они являются кандидатами рабочего ускорения.

Следующие решения принимаются по завершённым данным: безопасное размещение и фактический commit headroom, выигрыш E2E на250K, качество, повторяемость. Для async и dynamic expert cache возможен разброс. Все результаты screening требуют подтверждения на выбранных финалистах.

## Последовательность завершения

- unsloth_validation.py, PID 46824 — качество и часовая нагрузка выбранного профиля.
- unsloth_extra_sweep.py, PID 36836 — шесть дополнительных режимов, ждёт предыдущий PID.
- unsloth_mode_confirm.py, PID 41760 — reasoning/auto, tool roundtrip и два входа около254K.
- unsloth_crosscheck.py, PID 17324 — budget36/40 с async+auto16K, MTP n5/n7 и DFlash2 cap6.

Эта очередь дополняет 37 завершённых screen-конфигураций. Нельзя считать ожидающие варианты проверенными. Если новый вариант существенно ускорит рабочий профиль, его следует подтвердить на 250K code и качеством до рекомендации. Число комбинаций всех параметров не ограничено этой матрицей; вывод относится к перечисленным применимым режимам pinned Strata0.1.56 на данном Windows стенде.

## Закрытие очереди

Все указанные процессы завершены. 51 измеренный запуск отбора, два отклонённых запуска head alias, десять сопоставимых длинных повторов и 36/36 ответов часовой нагрузки. Два свежих входа по 253697 токенов и контроль reasoning/tool roundtrip пройдены. [Итоговый отчёт](../../docs/RESULTS/2026-11-07_FLASHNEXT31-unsloth-optimization.md).
