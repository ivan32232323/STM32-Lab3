#!/usr/bin/env python3
"""analyze_log.py — розбір логів прогонів ЛР3 (docs/metrics/run_*.log).

Рядки прошивки (час — лише з МК):
  STAT name=.. n=.. min_us=.. avg_us=.. max_us=..     JIT name=ctrl ...    HIST name=ctrl le50=..
  LOAD pct=.. max_pct=..   CNT k=v ...   STACK used=.. reserved=..   HEAP arena=.. used=.. free=..
  CFG fw=.. mode=.. rate_hz=..   EVT t_us=.. name=.. arg=..   REC pages=.. samples=.. end=..
Кожна команда 'stats' дає «блок»; результат сценарію — ОСТАННІЙ повний блок.
Для подій btn_press (arg = затримка, мкс) рахуються min/медіана/p99/max за всі EVT прогону.

  python3 tools/analyze_log.py docs/metrics/run_S1.log [...]      -> друк + docs/metrics/summary.json
"""
import json
import os
import re
import statistics
import sys

KV = re.compile(r'(\w+)=(\S+)')


def num(v):
    try:
        return float(v) if ('.' in v or 'e' in v) else int(v)
    except ValueError:
        return v


def parse(path):
    blocks, cur, evts, notes, recs, other = [], None, [], [], [], []
    for raw in open(path, encoding='utf-8', errors='replace'):
        s = raw.rstrip('\r\n')
        if s.startswith('# '):
            notes.append(s)
            continue
        tag = s.split(' ', 1)[0]
        if tag in ('STAT', 'JIT', 'HIST', 'LOAD', 'CNT', 'STACK', 'HEAP', 'CFG'):
            kv = {k: num(v) for k, v in KV.findall(s)}
            if tag == 'STAT' and (cur is None or cur.get('_closed')):
                cur = {'stat': {}, '_at': len(notes)}
                blocks.append(cur)
            if cur is None:
                cur = {'stat': {}, '_at': len(notes)}
                blocks.append(cur)
            if tag == 'STAT':
                cur['stat'][kv['name']] = kv
            else:
                cur[tag.lower()] = kv
            if tag == 'CFG':
                cur['_closed'] = True
        elif tag == 'EVT':
            evts.append({k: num(v) for k, v in KV.findall(s)})
        elif tag in ('REC', 'DUMP'):
            recs.append(s)
        elif s.startswith('ALARM') or s.startswith('ERR'):
            other.append(s)
    return blocks, evts, notes, recs, other


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = max(0, min(len(xs) - 1, int(round(p / 100 * len(xs) + 0.5)) - 1))
    return xs[k]


def summarize(path):
    blocks, evts, notes, recs, other = parse(path)
    full = [b for b in blocks if 'jit' in b and b['stat']]
    res = {'log': os.path.basename(path), 'blocks': len(full)}
    if full:
        b = full[-1]
        res.update({'stat': b['stat'], 'jit': b.get('jit'), 'hist': b.get('hist'), 'load': b.get('load'),
                    'cnt': b.get('cnt'), 'stack': b.get('stack'), 'heap': b.get('heap'), 'cfg': b.get('cfg')})
    res['all_blocks'] = [{'cfg': b.get('cfg'), 'jit': b.get('jit'), 'load': b.get('load'), 'cnt': b.get('cnt'),
                          'stat': {k: v for k, v in b['stat'].items()}} for b in full]
    lat = [e['arg'] for e in evts if e.get('name') == 'btn_press']
    if lat:
        res['btn_latency_evt_us'] = {'n': len(lat), 'min': min(lat), 'median': statistics.median(lat),
                                     'p99': pct(lat, 99), 'max': max(lat)}
    for name in ('imu_lost', 'imu_back', 'imu_found', 'imu_first_ok', 'adc_first_ok', 'selftest_done',
                 'rec_start', 'rec_done', 'dump_done', 'erase_done', 'play_wrap', 'imu_fail', 'boot'):
        xs = [e for e in evts if e.get('name') == name]
        if xs:
            res.setdefault('events', {})[name] = [(e['t_us'], e['arg']) for e in xs]
    res['rec'] = recs[-6:]
    res['alarms'] = other[:20]
    # контроль монотонності t_us (переповнення 32-біт мкс кожні 71.6 хв)
    ts = [e['t_us'] for e in evts if 't_us' in e]
    res['evt_count'] = len(ts)
    res['evt_t_backsteps'] = sum(1 for a, b in zip(ts, ts[1:]) if b < a)
    return res


def fmt_stat(s):
    return f"n={s['n']} min={s['min_us']} avg={s['avg_us']} max={s['max_us']} мкс"


def main(paths):
    out = {}
    for p in paths:
        r = summarize(p)
        out[os.path.splitext(os.path.basename(p))[0].replace('run_', '')] = r
        print(f"== {p}  ({r['blocks']} stats-блоків, fw={r.get('cfg', {}).get('fw') if r.get('cfg') else '?'})")
        for k, s in (r.get('stat') or {}).items():
            print(f"   {k:<15} {fmt_stat(s)}")
        if r.get('jit'):
            j = r['jit']
            print(f"   JIT ctrl: n={j['n']} min={j['min_us']} max={j['max_us']} missed={j['missed']} over_tol={j['over_tol']} p99<={j['p99_le_us']}")
        if r.get('load'):
            print(f"   LOAD {r['load']}")
        if r.get('cnt'):
            print(f"   CNT {r['cnt']}")
        if r.get('stack'):
            print(f"   STACK {r['stack']}  HEAP {r.get('heap')}")
        if r.get('btn_latency_evt_us'):
            print(f"   btn latency (EVT): {r['btn_latency_evt_us']}")
        for k, v in (r.get('events') or {}).items():
            print(f"   EVT {k}: {v[:6]}{' ...' if len(v) > 6 else ''}")
        for x in r['rec']:
            print('   ' + x)
        for x in r['alarms'][:5]:
            print('   ' + x)
    dst = os.path.join(os.path.dirname(paths[0]) or '.', 'summary.json')
    old = json.load(open(dst)) if os.path.exists(dst) else {}
    old.update(out)
    json.dump(old, open(dst, 'w'), indent=1, ensure_ascii=False)
    print('->', dst)


if __name__ == '__main__':
    main(sys.argv[1:] or sorted(os.path.join('docs/metrics', f) for f in os.listdir('docs/metrics') if f.startswith('run_')))
