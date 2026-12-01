#!/usr/bin/env python3
"""vcd_slice.py — вирізати вікно [t0, t1] (секунди) з VCD Wokwi; час зсувається до 0, рівні на початку вікна зберігаються.
  python3 tools/vcd_slice.py in.vcd out.vcd 56.40 60.25
"""
import sys

src, dst, t0, t1 = sys.argv[1], sys.argv[2], float(sys.argv[3]) * 1e9, float(sys.argv[4]) * 1e9
hdr, cur, lvl, out_ev, t = [], None, {}, [], 0
with open(src) as f:
    in_hdr = True
    for line in f:
        if in_hdr:
            hdr.append(line)
            if line.startswith('$enddefinitions'):
                in_hdr = False
            continue
        s = line.strip()
        if not s:
            continue
        if s[0] == '#':
            t = int(s[1:])
            if t > t1:
                break
        elif s[0] in '01':
            if t < t0:
                lvl[s[1:]] = s[0]
            else:
                out_ev.append((int(t - t0), s))
with open(dst, 'w') as o:
    o.writelines(hdr)
    o.write('#0\n')
    for k, v in lvl.items():
        o.write(f'{v}{k}\n')
    last = None
    for tt, s in out_ev:
        if tt != last:
            o.write(f'#{tt}\n')
            last = tt
        o.write(s + '\n')
print(f'{dst}: {len(out_ev)} змін, вікно {t0 / 1e9:.3f}–{t1 / 1e9:.3f} с')
