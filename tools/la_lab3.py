#!/usr/bin/env python3
"""la_lab3.py — аналіз запису логічного аналізатора Wokwi (ЛР3, методичка п.5.3).

Канали (diagram.json, logic): D0 CTRL, D1 EVT, D2 BTN, D3 LONG, D4 PWM_PAN, D5 UART_TX, D6 UART_RX, D7 SDA.
Що рахується (час — з VCD, 1 нс; незалежно від прошивки):
  * CTRL: період і джитер ctrl_task (наростаючі фронти), тривалість (ширина імпульсу), «дірки»;
  * BTN -> EVT: повна затримка реакції (перший спадний фронт натискання -> фронт EVT);
  * LONG: тривалість довгих операцій і найбільший інтервал CTRL під час них;
  * SDA=0 (фікстура) -> PWM_PAN = 1500 мкс: реакція FR-09;
  * UART_RX (кінець команди) -> UART_TX (перший старт-біт після): затримка відповіді.
  python3 tools/la_lab3.py docs/captures/lab3_LA.vcd [--json docs/captures/lab3_LA.json]
"""
import json
import sys

sys.path.insert(0, __file__.rsplit('/', 1)[0])
from vcdlib import Vcd, stats  # noqa: E402

US = 1000.0


def ms(x):
    return round(x / 1e6, 3)


def analyze(path):
    v = Vcd(path)
    r = {'file': path, 'duration_s': round(v.t_end / 1e9, 3)}
    # --- CTRL
    up = v.edges('CTRL', level=1)
    per = [(b - a) / US for a, b in zip(up, up[1:])]
    width = [w / US for _, w in v.pulses('CTRL', level=1)]
    if per:
        jit = [p - 20000.0 for p in per]
        r['ctrl_period_us'] = stats(per)
        r['ctrl_jitter_us'] = {'min': round(min(jit), 1), 'max': round(max(jit), 1),
                               'over_1ms': sum(1 for j in jit if abs(j) > 1000), 'n': len(jit),
                               'missed': sum(int(p // 20000) - 1 for p in per if p > 40000)}
        r['ctrl_width_us'] = stats(width)
    # --- BTN -> EVT
    btn_fall = v.edges('BTN', level=0)
    presses, last = [], -1e18
    for t in btn_fall:                       # перший фронт після ≥ 20 мс тиші = нове натискання
        if t - last > 20e6:
            presses.append(t)
        last = t
    evt_up = v.edges('EVT', level=1)
    lat, j = [], 0
    for t in presses:
        while j < len(evt_up) and evt_up[j] < t:
            j += 1
        if j < len(evt_up) and evt_up[j] - t < 5e9:
            lat.append((evt_up[j] - t) / US)
    if lat:
        s = sorted(lat)
        r['btn_to_evt_us'] = {'n': len(lat), 'min': round(s[0], 1), 'median': round(s[len(s) // 2], 1),
                              'p99': round(s[min(len(s) - 1, int(0.99 * len(s)))], 1), 'max': round(s[-1], 1)}
        r['btn_presses'] = len(presses)
    # --- LONG
    longs = v.pulses('LONG', level=1)
    lo = []
    for t0, w in longs:
        inside = [x for x in up if t0 - 20e6 <= x <= t0 + w + 20e6]
        gaps = [(b - a) / US for a, b in zip(inside, inside[1:])]
        lo.append({'t_s': round(t0 / 1e9, 3), 'width_ms': ms(w), 'ctrl_max_gap_ms': round(max(gaps) / 1000, 2) if gaps else None})
    r['long_ops'] = lo
    # --- SDA held low (fault) -> PWM 1500 us
    sda_low = [(t, w) for t, w in v.pulses('SDA', level=0) if w > 5e6]       # > 5 мс = фікстура, не біт
    fr09 = []
    pw = v.pulses('PWM_PAN', level=1)
    for t0, w in sda_low:
        hit = next(((t, ww) for t, ww in pw if t > t0 and abs(ww / US - 1500) < 3), None)
        before = [ww / US for t, ww in pw if t0 - 40e6 < t < t0]
        fr09.append({'sda_low_at_s': round(t0 / 1e9, 3), 'hold_ms': ms(w),
                     'pwm_before_us': round(before[-1], 1) if before else None,
                     'pwm_1500_after_ms': ms(hit[0] - t0) if hit else None})
    r['fault_sda'] = fr09
    # --- UART: RX burst end -> next TX start
    rx = v.edges('UART_RX')
    tx_start = v.edges('UART_TX', level=0)
    cmd_lat = []
    if rx:
        bursts, cur = [], [rx[0]]
        for t in rx[1:]:
            if t - cur[-1] > 2e6:
                bursts.append(cur)
                cur = []
            cur.append(t)
        bursts.append(cur)
        k = 0
        for b in bursts:
            end = b[-1]
            while k < len(tx_start) and tx_start[k] <= end:
                k += 1
            if k < len(tx_start):
                cmd_lat.append((tx_start[k] - end) / US)
    if cmd_lat:
        s = sorted(cmd_lat)
        r['rx_end_to_tx_us'] = {'n': len(s), 'min': round(s[0], 1), 'median': round(s[len(s) // 2], 1), 'max': round(s[-1], 1)}
    return r


if __name__ == '__main__':
    res = analyze(sys.argv[1])
    print(json.dumps(res, indent=1, ensure_ascii=False))
    if '--json' in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1, ensure_ascii=False)
