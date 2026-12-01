#!/usr/bin/env python3
"""stack_static.py — статична оцінка глибини стека (методичка п.5.4).

Вхід: build-su/**/*.ci (gcc -fcallgraph-info=su) — кадр кожної функції і граф викликів.
Вихід: найглибший ланцюжок від main() і від кожного обробника переривання та сумарна
оцінка: main + вкладені переривання (кожен вхід у виняток на Cortex-M0+ кладе 8 слів = 32 Б).

Що граф НЕ бачить і що додано вручну (див. INDIRECT, LIB):
  * виклики через вказівники на функції (i2c_bus_t / spi_dev_t у Devices/bus.h);
  * бібліотечні функції newlib/libgcc без .ci — кадр оцінено консервативно (LIB).
  python3 tools/stack_static.py firmware/build-su
"""
import os
import re
import sys

NODE = re.compile(r'node: \{ title: "([^"]+)" label: "[^\\"]*\\n[^\\"]*\\n(\d+) bytes \((\w+)')
NODE_ANY = re.compile(r'node: \{ title: "([^"]+)"')
EDGE = re.compile(r'edge: \{ sourcename: "([^"]+)" targetname: "([^"]+)"')

# Непрямі виклики (через вказівники) — реальні цілі у Platform/platform.c
INDIRECT = {
    'Devices/mpu6050.c': ['Platform/platform.c:sw_i2c_write_read', 'Platform/platform.c:sw_i2c_write'],
    'Devices/w25q.c': ['Platform/platform.c:spi_select', 'Platform/platform.c:spi_transfer', 'Platform/platform.c:spi_delay_us'],
}
# Кадри бібліотечних функцій без .ci (оцінка зверху; newlib-nano vfprintf + _printf_i + __ssputs_r)
LIB = {'snprintf': 216, 'sprintf': 216, 'vsnprintf': 216, 'mallinfo': 64, 'memset': 0, 'memcpy': 0,
       'strlen': 0, 'strncmp': 8, 'strcpy': 0, 'atan2f': 48, 'sqrtf': 24, 'atanf': 32}


def load(root):
    size, kind, edges, fileof = {}, {}, {}, {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith('.ci'):
                continue
            src = None
            for line in open(os.path.join(dp, f), encoding='utf-8', errors='replace'):
                if src is None:
                    m = re.match(r'graph: \{ title: "([^"]+)"', line)
                    if m:
                        src = m.group(1)
                m = NODE.search(line)
                if m:
                    size[m.group(1)] = int(m.group(2))
                    kind[m.group(1)] = m.group(3)
                    fileof[m.group(1)] = src
                    continue
                m = EDGE.search(line)
                if m:
                    edges.setdefault(m.group(1), set()).add(m.group(2))
    for fn, srcf in list(fileof.items()):
        for k, tgts in INDIRECT.items():
            if srcf and srcf.endswith(k):
                edges.setdefault(fn, set()).update(tgts)
    return size, kind, edges


def frame(fn, size):
    if fn in size:
        return size[fn]
    base = fn.split(':')[-1]
    return LIB.get(base, LIB.get(fn, 16 if base.startswith('__aeabi') else 32))


def worst(fn, size, edges, memo, stack=()):
    if fn in memo:
        return memo[fn]
    if fn in stack:
        return (0, [fn + ' (рекурсія!)'])
    best = (0, [])
    for t in edges.get(fn, ()):
        r = worst(t, size, edges, memo, stack + (fn,))
        if r[0] > best[0]:
            best = r
    res = (frame(fn, size) + best[0], [fn] + best[1])
    memo[fn] = res
    return res


def main(root):
    size, kind, edges = load(root)
    memo = {}
    roots = ['main', 'SysTick_Handler', 'EXTI4_15_IRQHandler', 'USART2_IRQHandler', 'HardFault_Handler']
    res = {}
    for r in roots:
        d, path = worst(r, size, edges, memo)
        res[r] = d
        print(f'{r:<22} {d:5d} Б  ' + ' -> '.join(f"{p.split(':')[-1]}({frame(p, size)})" for p in path))
    # вкладення: потік -> SysTick(пріор. 3) -> EXTI(1) -> USART2(0); кожен вхід +32 Б
    isr = res['SysTick_Handler'] + res['EXTI4_15_IRQHandler'] + res['USART2_IRQHandler'] + 3 * 32
    total = res['main'] + isr
    print(f'\nОцінка: main {res["main"]} + ISR (SysTick+EXTI+USART2, вкладено) {isr} = {total} Б')
    dyn = [f for f, k in kind.items() if k != 'static']
    print('Функції з динамічним кадром:', ', '.join(dyn) or 'немає')
    top = sorted(size.items(), key=lambda x: -x[1])[:10]
    print('Найбільші кадри:', ', '.join(f"{f.split(':')[-1]}={s}" for f, s in top))
    return total


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'firmware/build-su')
