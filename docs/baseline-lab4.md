# Базова лінія для ЛР4 (FreeRTOS)

Цей документ фіксує, **що саме і як** було виміряно в ЛР3 на super loop, щоб у ЛР4 повторити те саме на FreeRTOS
без змін у методиці. Джерело чисел — `docs/metrics/results.md` (генерується з логів скриптом `tools/make_results.py`).

* Репозиторій / тег: `STM32-Lab3`, тег `lab3`. Прошивка вимірювань: git `b4e4441` (рядок `CFG fw=` у кожному логу).
* Платформа: Wokwi for VS Code, `board-st-nucleo-c031c6`, STM32C031C6, SYSCLK = HSI48 = 48 МГц, USART2 115200 8N1.
* Тулчейн: GNU Arm Embedded 10.3.1 (xPack 10.3.1-2.3 = версія з `docker/Dockerfile`), `-Os -flto`, newlib-nano.
* Фікстура Wokwi: `chips/bench-fixture` (seed 20261201, натискання кожні 150…650 мс, 40 мс, брязкіт 3 × 0.2/0.3 мс).

> **Важливо для ЛР4.** У STM32C031 вільно 1 600 Б flash (`docs/metrics/memory.txt`), тож ядро FreeRTOS (6–10 КБ)
> не вміститься поруч із цими функціями (`docs/limitations.md`, обмеження 7). Варіанти: (а) прибрати функції до
> рівня, коли ядро вміщається, і повторити ЛР3 на цій самій урізаній збірці; (б) перейти на F411/F446 (форма A)
> і повторити ЛР3 там. В обох випадках baseline і ЛР4 мають бути зняті **на одному МК** одним інструментарієм.

## 1. Сценарії й відтворення

Усі сценарії запускаються з VS Code: `Terminal → Run Task → "LR3: …"` (`.vscode/tasks.json`) або
`powershell -ExecutionPolicy Bypass -File tools\run_scenario.ps1 -Name <S1|S2|…>` під час запущеної симуляції.
Скрипт підключається до UART МК через RFC2217 (`wokwi.toml: rfc2217ServerPort = 4000`), надсилає команди з
точним розкладом і пише кожен рядок у `docs/metrics/run_<Name>.log`. `LR3: all scenarios` проганяє S1–S3 і
E1–E8 підряд в одній сесії (~13 хв). Зупинити — створити файл `docs/metrics/STOP`.

Перед кожним сценарієм — однакові умови (`Base` у скрипті): `evlog on`, `stim off`, `fault off`, `uart irq`,
`btn test`, `rate 50`, `tel on`, `telp 1000`, `mode <режим>`, пауза 1.5 с, `stats reset`. Наприкінці — `stats`, `rec check`.

| Сценарій | Що робить (команди) | Тривалість | Підключення / особливості |
|---|---|---|---|
| S1 простій | MANUAL, `stim on` (рідкісні натискання лише для виміру реакції) | 60 с | — |
| S2 номінальний | MIRROR (IMU 50 Гц), `stim on`, `ping` кожні 2 с | 60 с | — |
| S3 найгірший | MIRROR → `mode record` (стирання 2 секторів, запис 30 с) + 6 × (3 с потоку `ping` + `erase 4`) + 4 × (`dump` + 2.5 с потоку `ping` + `erase 4`), `stim on` | ≈ 56 с | потік = команди без пауз (~11 КБ/с) |
| E1 | запис 30 с, далі 5 × (`erase 16` + `dump`) блокувально, `stim on` | ≈ 67 с | 6.2 п.1 і п.2 |
| E1SM | те саме, але `erase 16 sm` / `dump sm` | ≈ 75 с | обхід без ОС |
| E3 | 3 × (`dump` + 3 с потоку `ping`) з `uart irq`, потім те саме з `uart poll` | ≈ 70 с | 6.2 п.3 |
| E4 | MIRROR 5 с, `fault on` 3 с, `fault off` 5 с, `fault on` 1 с, `fault off` 3 с | ≈ 28 с | фікстура тримає SDA на GND (6.2 п.4) |
| E5 | MIRROR, `rate` 50 → 100 → 125 → 200 → 250 → 500 → 1000 Гц, по 10 с, `stats` після кожного | ≈ 95 с | 6.2 п.5 |
| E6 | як S2, 13 × 5 хв зі `stats` після кожного блоку, потім запис 30 с і `rec check` | 66 хв | 6.2 п.6 |
| E7 | `reset` у MIRROR; `fault on` + `reset` (скид МК знімає й керування фікстурою — тому E7B) | ≈ 20 с | 6.2 п.7 (час старту) |
| E7B | задачу запустити **до** старту симуляції, у `diagram.json` фікстура `bootHoldMs = 1500` | ≈ 27 с | сенсор не готовий на старті |
| E8 | `mode record`, через 7.3 с `reset`, `rec check`, новий запис 30 с, `rec check` | ≈ 54 с | 6.2 п.8 (емуляція зникнення живлення скидом МК) |
| LA | запис 30 с, `erase 8`, `dump`, `erase 8 sm`, `fault on` 1 с — потім **зупинити симуляцію** (VCD) | ≈ 55 с | канали LA — §3 |

## 2. Фінальні метрики ЛР3 (super loop)

| Метрика | S1 | S2 | S3 | Вимога | Як виміряно |
|---|---|---|---|---|---|
| Реакція на кнопку, max / медіана | 1.26 мс / 58 мкс | 4.74 мс / 63 мкс | **2.43 с** / 79 мкс | ≤ 50 мс | такти: мітка EXTI → початок реакції; LA BTN→EVT |
| Джитер ctrl_task, min…max | −4.06…+4.04 мс | −5.06…+5.05 мс | −2.34 мс…+2.64 с | ±1 мс | такти (JIT), LA CTRL |
| ctrl поза ±1 мс / пропущено | 122 / 0 | 126 / 0 | 23 / **1232** | 0 / 0 | JIT |
| Тривалість ctrl_task, max | 0.18 мс | 3.91 мс | 12.80 мс | < 20 мс | STAT ctrl; LA ширина CTRL |
| fusion, max | — | 1.71 мс | 1.93 мс | ≤ 5 мс | STAT fusion |
| Найдовша ітерація | 9.20 мс | 9.45 мс | 2.66 с | — | STAT loop |
| CPU max | 3.4 % | 21.9 % | 96.7 % | — | LOAD (вікно 1 с) |
| Стек (painting) / статична оцінка | 1 288 Б / 1 352 Б | 1 288 Б | 1 288 Б | резерв 4 096 Б | STACK; `tools/stack_static.py` |
| Heap | 0 | 0 | 0 | — | mallinfo |
| UART RX відкинуто | 0 | 0 | 40 389 Б | 0 | CNT ring_ovf |

| Сценарій 6.2 | Результат ЛР3 | Гіпотеза ЛР4 |
|---|---|---|
| E1 довга операція (блок.) | dump 3.41 с, erase сектора 46.0 мс; пропущено 1030 ctrl; реакція max 3.40 с | missed 0; джитер ≤ ±1 мс; реакція ≤ 1 мс |
| E1SM (машина станів) | пропущено 0; джитер ±14.9 мс; реакція max 11.3 мс; dump 4.84 с | — (обхід без ОС; для порівняння) |
| E3 потік UART (irq) | відкинуто 23 165 з 34 534 Б; команда → обробка max 593 мс | відкинуто 0; ≤ 5 мс |
| E3 потік UART (poll) | прочитано 7 Б із ≈ 30 000; ORE у Wokwi не моделюється | — |
| E4 відмова I²C | читання блокує 24.98 мс; FR-09 через 124.7 мс; джитер ±15.6 мс; CPU 99.5 % | FR-09 100 ± 2 мс; джитер ≤ ±1 мс; CPU < 30 % |
| E5 точка зламу | 50 Гц — OK між телеметрією; ≥ 100 Гц — джитер до 8.9 мс; ≥ 200 Гц — пропуски; стеля ≈ 258 Гц (ctrl 3.9 мс, CPU 97 %) | джитер ≤ ±1 мс до 200 Гц; стеля та сама (CPU-bound) |
| E7 старт | self-test готовий через 298.6 мс; перший ctrl — 390 мс | + ≤ 10 мс на старт ядра |
| E8 скид під час запису | вціліло 6 сторінок (372 зразки, 7.4 с), CRC-помилок 0; втрачено неповну сторінку в RAM | те саме (не залежить від ОС) |
| Пам'ять | flash 31 168 Б (95.1 %), RAM 7 032 Б | + 6…10 КБ flash, + 2…4 КБ RAM |

Повні таблиці — `docs/metrics/results.md`; гіпотези з обґрунтуванням — `docs/limitations.md`.

## 3. Вимірювальний інструментарій (без змін у ЛР4)

**Прошивка.** `App/perf.c` (STAT/JIT/HIST, ділення без 64-бітних бібліотечних функцій), `App/evlog.c` (EVT у RAM з
відкладеним виводом), `Platform/platform.c`: `plat_cycles()` (SysTick + uwTick, 48 МГц, захист монотонності),
`plat_us()`, мітка EXTI кнопки, мітки кінця рядка UART в ISR, stack painting, mallinfo. Команди CLI:
`stats`, `stats reset`, `ping`, `rate`, `telp`, `dump [sm]`, `erase n [sm]`, `rec check`, `fault on|off`, `stim on|off`,
`btn mode|test`, `uart irq|poll`, `evlog on|off`, `reset`. У ЛР4 ці самі виклики `perf_add()` / `jit_sample()`
обгортають **тіла задач FreeRTOS**; `plat_cycles()` лишається (SysTick у FreeRTOS теж 1 кГц), але
захист монотонності слід переперевірити, бо обробник SysTick стане `xPortSysTickHandler`.

**Формати логів.**
```
STAT name=<задача> n=<к-сть> min_us=<..> avg_us=<..> max_us=<..> [bad=<..>]
JIT name=ctrl n=.. period_us=20000 min_us=.. max_us=.. missed=.. over_tol=.. p99_le_us=..
HIST name=ctrl le50=.. le100=.. le250=.. le500=.. le1000=.. le2000=.. le5000=.. le10000=.. le20000=.. le50000=.. le100000=.. inf=..
LOAD pct=.. max_pct=..        CNT btn=.. btn_bounce=.. i2c_err=.. rx=.. ore=.. ring_ovf=.. ev_drop=.. tick_fix=..
STACK used=.. reserved=..     HEAP arena=.. used=.. free=..     CFG fw=<git> mode=.. rate_hz=..
EVT t_us=<мкс МК> name=<подія> arg=<..>
```

**Хост-скрипти.** `tools/run_scenario.ps1`, `tools/run_all.ps1` (сценарії), `tools/analyze_log.py` (розбір логу),
`tools/make_results.py` (таблиці), `tools/la_lab3.py` + `tools/la_plot_lab3.py` (LA), `tools/stack_static.py`,
`tools/mem_report.sh`, `tools/screenshot.ps1` (скріншоти без панелі задач).

**Логічний аналізатор (Wokwi `wokwi-logic-analyzer`, `diagram.json`).** D0 CTRL (PA9) — тривалість ctrl_task;
D1 EVT (PA15) — початок реакції на кнопку; D2 BTN (PA10); D3 LONG (PB0) — довга операція; D4 PWM_PAN (PA6);
D5 UART_TX (PA2); D6 UART_RX (PA3); D7 SDA (PB9). Час VCD — 1 нс (симуляційний). Запис зберігається у
`wokwi.vcd` при зупинці симуляції; аналіз — `python3 tools/la_lab3.py <vcd>`.
