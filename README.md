# STM32 · ЛР3 — super loop: вимоги PRD у прошивці без ОС, вимірювання, межі підходу (форма B, Wokwi)

Продукт **Motion-Mirroring Teleoperator** (`docs/PRD.md`) на **Nucleo-C031C6** у Wokwi: MPU-6050 (I²C), W25Q64 (SPI,
власна модель), потенціометр, 2 серво, кнопка MODE, UART. Прошивка — **super loop з мітками часу** і вимірюванням
кожної задачі; сценарії S1–S3 і 6.2 запускаються з VS Code; реєстр обмежень і базова лінія для ЛР4.

* Звіт: `docs/lab3-report.md` (`.docx`, `.pdf`)
* Відеозвіт: https://drive.google.com/file/d/1i3IGxFZq4kdqQ7noJttFxO817AJAEeEf/view?usp=sharing
* Результати: `docs/metrics/results.md` (згенеровано з логів `docs/metrics/run_*.log`)
* Реєстр обмежень: `docs/limitations.md` · Базова лінія ЛР4: `docs/baseline-lab4.md` · Задачі: `docs/tasks.md`

## Швидкий старт

```bash
make -C firmware            # або make build (Docker, тулчейн з docker/Dockerfile) -> firmware/build/firmware.{elf,hex}
make -C tests run           # хостові тести (Unity), плата не потрібна
make -C chips CLANG=<clang з wasm32>   # моделі Wokwi: w25q64, bench-fixture (готові .wasm у репозиторії)
```
VS Code: відкрити `diagram.json` → ▶ (Wokwi). Далі `Terminal → Run Task`:
* `LR3: all scenarios (S1-S3, E1-E8, ~12 min)` або окремі `LR3: S1 idle`, `LR3: E4 I2C fault`, …;
* `LR3: LA logic analyzer capture` → зупинити симуляцію → `wokwi.vcd` → `python3 tools/la_lab3.py wokwi.vcd`;
* `LR3: screenshot VS Code window (4 s)` — скріншот без панелі задач у `docs/lab_3/img/`.

Після прогонів: `python3 tools/make_results.py` (таблиці), `sh tools/mem_report.sh` (пам'ять),
`make -C firmware stackinfo && python3 tools/stack_static.py firmware/build-su` (стек), `python3 tools/make_report3.py` (звіт).

## Команди прошивки (UART 115200)

`help`, `st`, `mode [manual|mirror|record|play]`, `tel on|off`, `telp <мс>`, `rate <Гц>`, `stats`, `stats reset`, `ping`,
`dump [sm]`, `erase <n> [sm]`, `rec check`, `fault on|off`, `stim on|off`, `btn mode|test`, `uart irq|poll`,
`evlog on|off`, `i2c hw|sw`, `reset`. Формати виводу — `docs/baseline-lab4.md` §3.

## Розводка (повна — docs/pinout.md; нове в ЛР3 — жирним)

| Сигнал | Пін | Призначення |
|---|---|---|
| VCP TX/RX | PA2 / PA3 | USART2 115200, **RX у перериванні** |
| MPU-6050 SCL/SDA | PB8 / PB9 | I²C bit-bang (`BOARD_I2C_HAL=0`), 0x68 |
| W25Q64 SCK/MISO/MOSI/CS# | PB3 / PB4 / PB5 / PB10 | SPI1, 3 МГц |
| Потенціометр | PA0 | ADC1_IN0 |
| Серво pan / tilt | PA6 / PA7 | TIM3_CH1/CH2, 50 Гц |
| Кнопка MODE | PA10 (D2) | **EXTI10, спад** |
| LED LD4 | PA5 | індикація |
| **Проби LA: CTRL / EVT / LONG** | **PA9 / PA15 / PB0** | ctrl_task, реакція на кнопку, довга операція |
| **Фікстура: STIM_EN / FAULT_SDA** | **PA1 / PA4** | генератор натискань, утримання SDA на GND |
