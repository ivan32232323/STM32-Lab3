#!/usr/bin/env python3
"""la_plot_lab3.py — анотовані часові діаграми із запису LA Wokwi (ЛР3).

  python3 tools/la_plot_lab3.py docs/captures/lab3/lab3_LA_session.vcd docs/lab_3/img
Створює:
  la_btn_during_dump.png   — натискання під час блокувального dump: затримка реакції ~3.1 с, «дірка» CTRL
  la_btn_normal.png        — звичайне натискання: брязкіт BTN, фронт EVT через десятки мкс
  la_erase_blocking_vs_sm.png — erase 8 блокувально (CTRL зникає) і erase 8 sm (CTRL іде)
  la_fault_sda.png         — SDA затиснуто: CTRL розширюється до 25 мс, FR-09
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vcdlib import Vcd  # noqa: E402

CH = ['CTRL', 'EVT', 'BTN', 'LONG', 'PWM_PAN', 'UART_TX', 'UART_RX', 'SDA']


def wave(v, name, t0, t1):
    xs, ys = [], []
    lvl = v.level_at(name, t0)
    lvl = 0 if lvl is None else lvl
    xs.append(t0); ys.append(lvl)
    for t, l in v.ev[name]:
        if t <= t0:
            continue
        if t >= t1:
            break
        xs += [t, t]; ys += [lvl, l]; lvl = l
    xs.append(t1); ys.append(lvl)
    return xs, ys


def plot(v, t0, t1, chans, title, out, unit='ms', notes=()):
    k = {'ms': 1e6, 'us': 1e3, 's': 1e9}[unit]
    fig, ax = plt.subplots(figsize=(13, 0.62 * len(chans) + 1.6))
    for i, c in enumerate(chans):
        xs, ys = wave(v, c, t0, t1)
        y0 = (len(chans) - 1 - i) * 1.5
        ax.plot([(x - t0) / k for x in xs], [y0 + y for y in ys], lw=1.0, color='C%d' % (i % 10), drawstyle='default')
        ax.text(-0.01 * (t1 - t0) / k, y0 + 0.4, c, ha='right', va='center', fontsize=9)
    for (ta, tb, y, text) in notes:
        a, b = (ta - t0) / k, (tb - t0) / k
        ax.annotate('', xy=(b, y), xytext=(a, y), arrowprops=dict(arrowstyle='<->', color='crimson'))
        ax.text((a + b) / 2, y + 0.25, text, ha='center', color='crimson', fontsize=9, fontweight='bold')
    ax.set_yticks([])
    ax.set_xlabel(f'час від t0 = {t0 / 1e9:.6f} с, {unit}')
    ax.set_xlim(0, (t1 - t0) / k)
    ax.set_title(title, fontsize=10)
    ax.grid(axis='x', alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print('->', out)


def ypos(chans, name):
    return (len(chans) - 1 - chans.index(name)) * 1.5 + 1.15


def main(vcd, outdir):
    os.makedirs(outdir, exist_ok=True)
    v = Vcd(vcd)
    btn = v.edges('BTN', level=0)
    presses, last = [], -1e18
    for t in btn:
        if t - last > 20e6:
            presses.append(t)
        last = t
    evt = v.edges('EVT', level=1)
    pairs = []
    for t in presses:
        e = next((x for x in evt if x >= t), None)
        if e:
            pairs.append((t, e))
    # 1) найбільша затримка (під час dump)
    t, e = max(pairs, key=lambda p: p[1] - p[0])
    ch = ['BTN', 'EVT', 'CTRL', 'LONG', 'UART_TX']
    longs = [p for p in v.pulses('LONG') if p[0] <= t <= p[0] + p[1]]
    lo = longs[0] if longs else (t - 2e8, 4e8)
    t0, t1 = lo[0] - 0.15e9, max(e, lo[0] + lo[1]) + 0.15e9
    plot(v, t0, t1, ch, f'Натискання під час блокувального dump: реакція через {(e - t) / 1e6:.1f} мс (дедлайн 50 мс); '
         f'ctrl_task не запускається {lo[1] / 1e6:.0f} мс', os.path.join(outdir, 'la_btn_during_dump.png'), 'ms',
         [(t, e, ypos(ch, 'EVT') - 0.2, f'BTN↓ → EVT↑ = {(e - t) / 1e6:.1f} мс'),
          (lo[0], lo[0] + lo[1], ypos(ch, 'LONG') + 0.3, f'LONG (dump) = {lo[1] / 1e6:.1f} мс')])
    # 2) звичайне натискання поза довгими операціями — медіанна затримка
    norm = sorted(pairs, key=lambda p: p[1] - p[0])
    t, e = norm[len(norm) // 2]
    plot(v, t - 0.3e6, e + 2.2e6, ['BTN', 'EVT', 'CTRL', 'UART_TX'],
         f'Звичайне натискання: брязкіт 3 × 0.2/0.3 мс, реакція (фронт EVT) через {(e - t) / 1e3:.1f} мкс',
         os.path.join(outdir, 'la_btn_normal.png'), 'us',
         [(t, e, ypos(['BTN', 'EVT', 'CTRL', 'UART_TX'], 'EVT') + 0.3, f'{(e - t) / 1e3:.1f} мкс')])
    # 3) erase 8 блокувально і erase 8 sm (пачки LONG по ~46 мс)
    lp = v.pulses('LONG')
    big = [p for p in lp if 40e6 < p[1] < 60e6]
    if big:
        a = big[0][0]
        b = big[-1][0] + big[-1][1]
        ch3 = ['LONG', 'CTRL', 'BTN', 'EVT']
        plot(v, a - 60e6, b + 60e6, ch3, f'erase 8 (блокувально): {len(big)} × tSE ≈ 46 мс, ctrl_task стоїть {(b - a) / 1e6:.0f} мс',
             os.path.join(outdir, 'la_erase_blocking.png'), 'ms', [(a, b, ypos(ch3, 'CTRL') + 0.3, f'немає CTRL {(b - a) / 1e6:.0f} мс')])
    sm = [p for p in lp if 300e6 < p[1] < 500e6]
    if sm:
        a, w = sm[0]
        ch3 = ['LONG', 'CTRL', 'BTN', 'EVT']
        plot(v, a - 60e6, a + w + 60e6, ch3, f'erase 8 sm (машина станів): операція {w / 1e6:.0f} мс, ctrl_task виконується кожні 20 мс',
             os.path.join(outdir, 'la_erase_sm.png'), 'ms', [(a, a + w, ypos(ch3, 'LONG') + 0.3, f'LONG {w / 1e6:.0f} мс')])
    # 4) SDA затиснуто
    sl = [p for p in v.pulses('SDA', level=0) if p[1] > 5e6]
    if sl:
        a, w = sl[0]
        ch4 = ['SDA', 'CTRL', 'PWM_PAN', 'UART_TX']
        plot(v, a - 80e6, a + w + 80e6, ch4, f'Відмова I²C: SDA = 0 протягом {w / 1e6:.0f} мс; кожен запуск ctrl_task блокується ≈ 25 мс '
             '(очікування вільної шини), через 100 мс — нейтраль серво (FR-09)', os.path.join(outdir, 'la_fault_sda.png'), 'ms',
             [(a, a + w, ypos(ch4, 'SDA') + 0.3, f'SDA утримується {w / 1e6:.0f} мс')])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
