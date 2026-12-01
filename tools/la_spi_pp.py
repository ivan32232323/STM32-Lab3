#!/usr/bin/env python3
"""la_spi_pp.py — розкласти запис сторінки (rec_flush, імпульс LONG ~9 мс) на фази за записом LA з
профілем «SPI» (docs/captures/lab3/diagram-profile-SPI.json: CTRL, CS, SCK, LONG, MOSI, MISO, UART_TX, EVT).

Фази: від фронту LONG до першого CS#↓ (traj_seal: CRC-16 254 Б, заповнення сторінки); кожен інтервал CS# low
(тривалість, кількість байтів = фронти SCK / 8); паузи між інтервалами (опитування BUSY з HAL_Delay(1)).
  python3 tools/la_spi_pp.py docs/captures/lab3/lab3_spi_pp.vcd
"""
import sys

sys.path.insert(0, __file__.rsplit('/', 1)[0])
from vcdlib import Vcd  # noqa: E402

v = Vcd(sys.argv[1])
longs = [p for p in v.pulses('LONG') if 5e6 < p[1] < 20e6]
print(f'Записів сторінки (LONG 5…20 мс): {len(longs)}')
sck_up = v.edges('SCK', level=1)
res = []
for k, (t0, w) in enumerate(longs[:5]):
    cs = [p for p in v.pulses('CS', level=0) if t0 <= p[0] <= t0 + w]
    first = cs[0][0] - t0 if cs else None
    rows, prev_end = [], None
    for a, d in cs:
        n = sum(1 for x in sck_up if a <= x <= a + d) // 8
        gap = (a - prev_end) / 1e3 if prev_end else None
        rows.append((round((a - t0) / 1e3, 1), round(d / 1e3, 1), n, round(gap, 1) if gap is not None else None))
        prev_end = a + d
    big = max(cs, key=lambda p: p[1]) if cs else None
    nb = sum(1 for x in sck_up if big and big[0] <= x <= big[0] + big[1]) // 8 if big else 0
    print(f'\n#{k}: LONG {w / 1e6:.3f} мс; до першого CS#↓ {first / 1e3 if first else 0:.1f} мкс; CS-інтервалів {len(cs)}')
    print('   старт, мкс | тривалість, мкс | байтів | пауза перед, мкс')
    for r in rows:
        print('   ', r)
    if big:
        print(f'   Page Program: {nb} Б за {big[1] / 1e3:.1f} мкс = {big[1] / 1e3 / max(nb, 1):.2f} мкс/Б')
    res.append((w, first, len(cs), big[1] if big else 0, nb))
