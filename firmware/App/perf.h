/**
 * perf.h — статистика вимірювань ЛР3 (чисті функції, тестуються на хості).
 *
 * Джерело часу — plat_cycles() (такти ядра, 48 МГц). У Cortex-M0+ немає
 * DWT CYCCNT, тому лічильник побудовано на SysTick (Platform/platform.c);
 * семантика та сама: 32 біти, різниця беззнакових значень коректна після
 * одного переповнення (інтервали < 2^32 / 48 МГц = 89.5 с).
 *
 * Формати рядків (розбирає tools/analyze_log.py):
 *   STAT name=imu n=12000 min_us=180.0 avg_us=195.3 max_us=410.2
 *   JIT name=ctrl n=3000 period_us=20000 min_us=-35.1 max_us=8712.4 missed=0 over_tol=12 p99_le_us=250
 *   HIST name=ctrl le50=.. le100=.. ... inf=..       (межі — |джитер|, мкс)
 */
#ifndef PERF_H
#define PERF_H

#include <stdint.h>

typedef struct {
  const char *name;
  uint32_t count, min, max;   /* такти */
  uint64_t sum;
  uint32_t bad;               /* відкинуті «від'ємні» інтервали (≥ 2^31 тактів) — див. perf_add */
} perf_stat_t;

void perf_reset(perf_stat_t *s);
void perf_add(perf_stat_t *s, uint32_t cyc);
/* cpu_mhz — тактів на мікросекунду. Повертає довжину рядка (snprintf). */
int  perf_format(char *buf, unsigned len, const perf_stat_t *s, uint32_t cpu_mhz);

/* Джитер періодичної задачі: інтервал між фактичними запусками мінус період. */
#define JIT_BINS 12
extern const uint32_t jit_edges_us[JIT_BINS - 1];   /* 50,100,250,500,1000,2000,5000,10000,20000,50000,100000 */

typedef struct {
  const char *name;
  uint32_t period;            /* такти */
  uint32_t prev;              /* такти попереднього запуску */
  int      have_prev;
  int32_t  jmin, jmax;        /* такти */
  uint32_t n, missed, over_tol;
  uint32_t hist[JIT_BINS];
} perf_jit_t;

void jit_init(perf_jit_t *j, const char *name, uint32_t period_cyc);
/* now — момент запуску; tol — допуск (такти) для over_tol; cpu_mhz — для гістограми.
 * missed: інтервал > 2 періодів (пропущено щонайменше один запуск). */
void jit_sample(perf_jit_t *j, uint32_t now, uint32_t tol, uint32_t cpu_mhz);
/* Верхня межа біна, у який потрапляє 99-й перцентиль |джитера| (UINT32_MAX = «> останньої межі») */
uint32_t jit_p99_le_us(const perf_jit_t *j);
int  jit_format(char *buf, unsigned len, const perf_jit_t *j, uint32_t cpu_mhz);
int  jit_format_hist(char *buf, unsigned len, const perf_jit_t *j);

uint32_t div64_32(uint64_t n, uint32_t d);   /* насичення до UINT32_MAX */
/* Тактів -> мікросекунди ×10 (одна десяткова), зі знаком */
int32_t cyc_to_us10(int32_t cyc, uint32_t cpu_mhz);

#endif
