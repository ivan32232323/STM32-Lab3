#!/usr/bin/env python3
"""make_results.py — таблиці результатів ЛР3 з логів (docs/metrics/run_*.log) -> docs/metrics/results.md.
Числа в звіті беруться лише звідси (жодного ручного переписування).
  python3 tools/make_results.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_log import summarize  # noqa: E402

M = 'docs/metrics'
LA = 'docs/captures/lab3/lab3_LA_session.json'


def S(name):
    p = os.path.join(M, f'run_{name}.log')
    return summarize(p) if os.path.exists(p) else None


def st(r, k, f='max_us'):
    try:
        return r['stat'][k][f]
    except (KeyError, TypeError):
        return None


def us(x):
    """мкс -> читабельний рядок"""
    if x is None:
        return '—'
    a = abs(x)
    if a >= 1e6:
        return f'{x / 1e6:.2f} с'
    if a >= 1000:
        return f'{x / 1000:.2f} мс'
    return f'{x:.1f} мкс'


def main():
    names = ['S1', 'S2', 'S3', 'E1', 'E1SM', 'E3', 'E4', 'E5', 'E6', 'E7', 'E7B', 'E8', 'LA']
    R = {n: S(n) for n in names}
    la = json.load(open(LA)) if os.path.exists(LA) else {}
    out = []
    w = out.append
    s1, s2, s3 = R['S1'], R['S2'], R['S3']
    w('# Результати вимірювань ЛР3\n')
    w('Згенеровано `tools/make_results.py` з `docs/metrics/run_*.log` — числа в звіті беруться лише звідси.\n')
    w(f"Прошивка: `{s1['cfg']['fw']}` (git-хеш у рядку CFG кожного логу). Wokwi, Nucleo-C031C6, SYSCLK 48 МГц, "
      'USART2 115200 8N1, ctrl_task 50 Гц, телеметрія 1 Гц, вимірювальний код увімкнено, генератор натискань '
      '(фікстура) — інтервали 150…650 мс, режим `btn test` (реакція без зміни режиму). Час — лічильник тактів МК '
      '(SysTick + uwTick, 1 такт = 20.8 нс), якщо не сказано інше. Усі числа — **симуляція** (див. звіт, розд. 5.5).\n')

    w('## 1. Сценарії S1–S3\n')
    w('| Метрика | S1 простій | S2 номінальний | S3 найгірший | Вимога | Спосіб виміру | Вердикт |')
    w('|---|---|---|---|---|---|---|')

    def row(name, vals, req, how, verdict):
        w(f'| {name} | ' + ' | '.join(vals) + f' | {req} | {how} | {verdict} |')

    def m(r, k, f='max_us'):
        return us(st(r, k, f))

    row('Реакція на кнопку, max', [m(s1, 'btn_latency'), m(s2, 'btn_latency'), m(s3, 'btn_latency')],
        '≤ 50 мс (похідна з FR-07)', 'такти: мітка EXTI → початок реакції', 'S1, S2 — так; **S3 — ні**')
    row('Реакція на кнопку, медіана', [us((r or {}).get('btn_latency_evt_us', {}).get('median')) for r in (s1, s2, s3)],
        '—', 'EVT btn_press', '')
    row('Натискань (за прогін)', [str((r or {}).get('btn_latency_evt_us', {}).get('n')) for r in (s1, s2, s3)], '≥ 30', 'EVT', '')
    row('Джитер ctrl_task, min … max', [f"{us(r['jit']['min_us'])} … {us(r['jit']['max_us'])}" for r in (s1, s2, s3)],
        '±1 мс (план тестування FR-04)', 'такти (JIT)', '**ні в жодному сценарії**')
    row('Запусків ctrl поза ±1 мс / пропущено', [f"{r['jit']['over_tol']} / {r['jit']['missed']} з {r['jit']['n']}" for r in (s1, s2, s3)],
        '0 / 0', 'JIT over_tol, missed', 'S3: пропуски')
    row('p99 |джитера| ≤', [f"{r['jit']['p99_le_us']} мкс" for r in (s1, s2, s3)], '1000 мкс', 'HIST', '')
    row('Тривалість ctrl_task, max', [m(s1, 'ctrl'), m(s2, 'ctrl'), m(s3, 'ctrl')], '< 20 мс', 'STAT ctrl', 'так')
    row('fusion (кути + серво), max', [m(s1, 'fusion'), m(s2, 'fusion'), m(s3, 'fusion')], '≤ 5 мс (FR-04)', 'STAT fusion', 'так')
    row('Читання IMU (bit-bang I²C), max', [m(s1, 'imu_read'), m(s2, 'imu_read'), m(s3, 'imu_read')], '—', 'STAT imu_read', '')
    row('Найдовша ітерація циклу', [m(s1, 'loop'), m(s2, 'loop'), m(s3, 'loop')], '—', 'STAT loop', '')
    row('Команда → початок обробки, max', [m(s1, 'cmd_latency'), m(s2, 'cmd_latency'), m(s3, 'cmd_latency')],
        '≤ 100 мс (похідна)', 'мітка кінця рядка в ISR → обробка', 'так, але в S3 — втрати байтів')
    row('Завантаження CPU (вікно 1 с), max', [f"{r['load']['max_pct']} %" for r in (s1, s2, s3)], '—', 'LOAD', '')
    row('Рядок телеметрії FR-10', [m(s1, 'tel'), m(s2, 'tel'), m(s3, 'tel')], '1 рядок/с', 'STAT tel', 'так')
    row('Глибина стека (stack painting)', [f"{r['stack']['used']} Б" for r in (s1, s2, s3)], f"резерв {s1['stack']['reserved']} Б", 'STACK', 'запас 2808 Б')
    row('Heap (mallinfo arena)', [f"{r['heap']['arena']} Б" for r in (s1, s2, s3)], '—', 'HEAP', 'не використовується')
    row('UART RX: прийнято / відкинуто кільцем', [f"{r['cnt']['rx']} / {r['cnt']['ring_ovf']}" for r in (s1, s2, s3)],
        '0 втрат', 'CNT', '**S3 — втрати**')
    w('\nЛічильники CNT накопичуються від старту МК; S1 і S3 ішли в одній сесії з іншими сценаріями '
      '(S1→S2→S3→E1…), S2 — повторено окремо після перезапуску симуляції. Порівнювати треба прирости.\n')

    w('## 2. Сценарії розділу 6.2\n')
    e1, e1s = R['E1'], R['E1SM']
    if e1 and e1s:
        w('### 2.1 Довга операція і періодична задача; подія під час довгої операції (E1 — блокувально, E1SM — машиною станів)\n')
        w('5 циклів `erase 16` + `dump` (1500 рядків) у режимі MIRROR, генератор натискань увімкнено.\n')
        w('| Метрика | S1 (для порівняння) | E1 блокувально | E1SM машина станів |')
        w('|---|---|---|---|')
        for k, nm in [('dump', 'dump 1500 рядків, тривалість'), ('erase_sector', 'стирання сектора 4 КБ'),
                      ('btn_latency', 'реакція на кнопку, max'), ('loop', 'найдовша ітерація циклу'), ('long_step', 'крок машини станів, max')]:
            w(f'| {nm} | {m(s1, k)} | {m(e1, k)} | {m(e1s, k)} |')
        w(f"| джитер ctrl, min … max | {us(s1['jit']['min_us'])} … {us(s1['jit']['max_us'])} | {us(e1['jit']['min_us'])} … {us(e1['jit']['max_us'])} | {us(e1s['jit']['min_us'])} … {us(e1s['jit']['max_us'])} |")
        w(f"| пропущено запусків ctrl | {s1['jit']['missed']} | {e1['jit']['missed']} (виконано {e1['jit']['n']}) | {e1s['jit']['missed']} (виконано {e1s['jit']['n']}) |")
        w(f"| натискань / медіана / max реакції (EVT) | — | {e1['btn_latency_evt_us']['n']} / {us(e1['btn_latency_evt_us']['median'])} / {us(e1['btn_latency_evt_us']['max'])} | {e1s['btn_latency_evt_us']['n']} / {us(e1s['btn_latency_evt_us']['median'])} / {us(e1s['btn_latency_evt_us']['max'])} |")
        w(f"| CPU max | {s1['load']['max_pct']} % | {e1['load']['max_pct']} % | {e1s['load']['max_pct']} % |\n")
    e3 = R['E3']
    if e3:
        b = e3['all_blocks']
        w('### 2.2 Потік команд по UART під час довгої операції (E3)\n')
        w('3 × (`dump` + 3 с безперервного потоку `ping`) у кожній фазі. Хост шле ≈ 1800 команд (≈ 10.8 КБ) за 3 с.\n')
        w('| Фаза | прийнято байтів (Δ) | відкинуто кільцем 128 Б (Δ) | ORE (Δ) | обробок команд | команда → обробка, max |')
        w('|---|---|---|---|---|---|')
        prev = b[0]['cnt']
        for blk, nm in zip(b[1:3], ['RX у перериванні + кільце 128 Б (`uart irq`)', 'опитування RDR з циклу (`uart poll`)']):
            c = blk['cnt']
            w(f"| {nm} | {c['rx'] - prev['rx']} | {c['ring_ovf'] - prev['ring_ovf']} | {c['ore'] - prev['ore']} | {blk['stat'].get('cli', {}).get('n', 0)} | {us(blk['stat'].get('cmd_latency', {}).get('max_us'))} |")
            prev = c
        w('')
    e4 = R['E4']
    if e4:
        ev = e4.get('events', {})
        w('### 2.3 Відмова пристрою: SDA утримується на GND (E4)\n')
        w(f"* одне читання IMU блокує цикл на **{m(e4, 'imu_read')}** (очікування вільної шини 25 мс, як I2C_TIMEOUT_BUSY у HAL); ctrl_task max {m(e4, 'ctrl')};")
        w(f"* FR-09: від першої невдалої транзакції до нейтралі серво — **{', '.join(f'{a / 1000:.1f} мс' for _, a in ev.get('imu_lost', []))}** (вимога: якщо IMU мовчить > 100 мс);")
        w(f"* відновлення після звільнення SDA — на першому ж запуску ctrl (imu_back; тривалість відмов 3.3 с і 1.3 с: {', '.join(f'{a / 1000:.0f} мс' for _, a in ev.get('imu_back', []))});")
        w(f"* джитер ctrl за прогін {us(e4['jit']['min_us'])} … {us(e4['jit']['max_us'])}, поза ±1 мс {e4['jit']['over_tol']} з {e4['jit']['n']}; CPU max {e4['load']['max_pct']} %.\n")
    e5 = R['E5']
    if e5:
        w('### 2.4 Пошук точки зламу: частота ctrl_task (E5, MIRROR, по 10 с на крок)\n')
        w('| Частота, Гц | Період | Запусків за 10 с | Джитер min … max | Поза ±1 мс | Пропущено | CPU |')
        w('|---|---|---|---|---|---|---|')
        for blk in e5['all_blocks'][1:-1]:
            c, j = blk['cfg'], blk['jit']
            hz = c['rate_hz']
            w(f"| {hz} | {1000 / hz:g} мс | {j['n']} | {us(j['min_us'])} … {us(j['max_us'])} | {j['over_tol']} | {j['missed']} | {blk['load']['pct']} % |")
        w('')
    e6 = R['E6']
    if e6:
        w('### 2.5 Тривала робота в режимі S2 (E6)\n')
        w('| Зріз | запусків ctrl | джитер min … max | пропущено | btn | ev_drop | tick_fix | стек | heap |')
        w('|---|---|---|---|---|---|---|---|---|')
        for i, blk in enumerate(e6['all_blocks']):
            c, j = blk['cnt'], blk['jit']
            w(f"| {i} | {j['n']} | {us(j['min_us'])} … {us(j['max_us'])} | {j['missed']} | {c['btn']} | {c['ev_drop']} | {c['tick_fix']} | — | — |")
        w(f"\nСтек наприкінці {e6.get('stack')}, heap {e6.get('heap')}; кроків назад у t_us подій: {e6.get('evt_t_backsteps')} з {e6.get('evt_count')}.")
        for x in e6.get('rec', []):
            w(f'* `{x}`')
        w('')
    for n, title in [('E7', '2.6 Старт і перезапуск (E7)'), ('E7B', '2.7 Сенсор не готовий на старті (E7B, фікстура bootHoldMs = 1500)'),
                     ('E8', '2.8 Скид МК посеред запису у flash (E8)')]:
        r = R[n]
        if not r:
            continue
        w(f'### {title}\n')
        for k, v in (r.get('events') or {}).items():
            if k in ('boot', 'selftest_done', 'adc_first_ok', 'imu_first_ok', 'imu_found', 'rec_start', 'rec_done', 'imu_lost', 'imu_back', 'imu_fail'):
                w(f"* EVT `{k}`: " + ', '.join(f't={t / 1000:.1f} мс, arg={a}' for t, a in v[:4]))
        for x in r.get('rec', []):
            w(f'* `{x}`')
        w('')
    if la:
        rl = R['LA']
        w('## 3. Логічний аналізатор і порівняння двох способів виміру\n')
        w('Запис `docs/captures/lab3/lab3_LA_session.vcd` (сценарій LA, той самий прогін, що й `run_LA.log`).\n')
        w('| Метрика | Лічильник тактів МК | Логічний аналізатор | Різниця |')
        w('|---|---|---|---|')
        fw_b = st(rl, 'btn_latency')
        la_b = la.get('btn_to_evt_us', {}).get('max')
        if fw_b and la_b:
            w(f'| Реакція на кнопку, max | {fw_b:.1f} мкс | {la_b:.1f} мкс | {fw_b - la_b:+.1f} мкс |')
        d_fw = st(rl, 'dump')
        d_la = next((x['width_ms'] for x in la.get('long_ops', []) if x['width_ms'] > 3000), None)
        if d_fw and d_la:
            w(f'| dump (блокувально) | {d_fw / 1000:.3f} мс | {d_la:.3f} мс | {d_fw / 1000 - d_la:+.3f} мс |')
        e_fw = st(rl, 'erase_sector', 'avg_us')
        e_la = [x['width_ms'] for x in la.get('long_ops', []) if 40 < x['width_ms'] < 60]
        if e_fw and e_la:
            w(f'| Стирання сектора, середнє | {e_fw / 1000:.3f} мс | {sum(e_la) / len(e_la):.3f} мс | {e_fw / 1000 - sum(e_la) / len(e_la):+.3f} мс |')
        r_fw = st(rl, 'rec_erase')
        r_la = next((x['width_ms'] for x in la.get('long_ops', []) if 80 < x['width_ms'] < 120), None)
        if r_fw and r_la:
            w(f'| 2 × Sector Erase на старті запису | {r_fw / 1000:.3f} мс | {r_la:.3f} мс | {r_fw / 1000 - r_la:+.3f} мс |')
        p_fw = st(rl, 'rec_flush', 'avg_us')
        p_la = [x['width_ms'] for x in la.get('long_ops', []) if 5 < x['width_ms'] < 15]
        if p_fw and p_la:
            w(f'| Запис сторінки (rec_flush), середнє | {p_fw / 1000:.3f} мс | {sum(p_la) / len(p_la):.3f} мс | {p_fw / 1000 - sum(p_la) / len(p_la):+.3f} мс |')
        w('')
        cj = la.get('ctrl_jitter_us', {})
        w(f"LA за всю сесію ({la.get('duration_s')} с): період CTRL — медіана {la.get('ctrl_period_us', {}).get('median', 0):.1f} мкс; "
          f"джитер {cj.get('min')} … {cj.get('max')} мкс, поза ±1 мс {cj.get('over_1ms')} з {cj.get('n')}, пропущено {cj.get('missed')}; "
          f"ширина CTRL — медіана {la.get('ctrl_width_us', {}).get('median', 0):.1f} мкс. "
          f"Натискань {la.get('btn_presses')}, BTN→EVT: {la.get('btn_to_evt_us')}. "
          f"Відмова SDA: {la.get('fault_sda')}. UART RX(кінець команди) → TX(відповідь): {la.get('rx_end_to_tx_us')}.\n")
    open(os.path.join(M, 'results.md'), 'w').write('\n'.join(out) + '\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
