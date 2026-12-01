#include "perf.h"
#include <stdio.h>
#include <string.h>

const uint32_t jit_edges_us[JIT_BINS - 1] = { 50, 100, 250, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000 };

void perf_reset(perf_stat_t *s)
{
  const char *n = s->name;
  memset(s, 0, sizeof *s);
  s->name = n;
}

void perf_add(perf_stat_t *s, uint32_t cyc)
{
  /* Інтервал ≥ 2^31 тактів (44.7 с) у цій прошивці можливий лише як «крок назад»
   * лічильника — не змішуємо його зі статистикою, а рахуємо окремо (поле bad=). */
  if (cyc & 0x80000000u) { s->bad++; return; }
  if (s->count == 0 || cyc < s->min) s->min = cyc;
  if (cyc > s->max) s->max = cyc;
  s->sum += cyc;
  s->count++;
}

/* 64/32 ділення зсувом і відніманням. Навмисно без «/» над uint64_t: libgcc
 * __aeabi_uldivmod/__aeabi_ldivmod на Cortex-M0 тягнуть розмотувач винятків
 * (~3.5 КБ flash) — у 32 КБ це не вміщалося (docs/lab3-report.md, проблема 1). */
uint32_t div64_32(uint64_t n, uint32_t d)
{
  uint64_t q = 0, r = 0;
  for (int i = 63; i >= 0; i--) {
    r = (r << 1) | ((n >> i) & 1u);
    if (r >= d) { r -= d; q |= (uint64_t)1 << i; }
  }
  return q > 0xFFFFFFFFu ? 0xFFFFFFFFu : (uint32_t)q;
}

int32_t cyc_to_us10(int32_t cyc, uint32_t cpu_mhz)
{
  uint32_t a = (uint32_t)(cyc < 0 ? -cyc : cyc);
  uint32_t v = (a / cpu_mhz) * 10u + ((a % cpu_mhz) * 10u + cpu_mhz / 2u) / cpu_mhz;
  return cyc < 0 ? -(int32_t)v : (int32_t)v;
}

/* «123.4» або «-0.5» з числа в десятих */
static const char *us10(char *b, int32_t v)
{
  int32_t a = v < 0 ? -v : v;
  sprintf(b, "%s%ld.%ld", v < 0 ? "-" : "", (long)(a / 10), (long)(a % 10));
  return b;
}

int perf_format(char *buf, unsigned len, const perf_stat_t *s, uint32_t cpu_mhz)
{
  char a[16], b[16], c[16];
  uint32_t avg = s->count ? div64_32(s->sum, s->count) : 0;
  int n = snprintf(buf, len, "STAT name=%s n=%lu min_us=%s avg_us=%s max_us=%s", s->name,
                   (unsigned long)s->count, us10(a, cyc_to_us10((int32_t)s->min, cpu_mhz)),
                   us10(b, cyc_to_us10((int32_t)avg, cpu_mhz)), us10(c, cyc_to_us10((int32_t)s->max, cpu_mhz)));
  if (s->bad) n += snprintf(buf + n, len - (unsigned)n, " bad=%lu", (unsigned long)s->bad);
  return n + snprintf(buf + n, len - (unsigned)n, "\r\n");
}

void jit_init(perf_jit_t *j, const char *name, uint32_t period_cyc)
{
  memset(j, 0, sizeof *j);
  j->name = name;
  j->period = period_cyc;
}

void jit_sample(perf_jit_t *j, uint32_t now, uint32_t tol, uint32_t cpu_mhz)
{
  if (j->have_prev) {
    uint32_t dt = now - j->prev;
    int32_t jit = (int32_t)(dt - j->period);
    if (j->n == 0 || jit < j->jmin) j->jmin = jit;
    if (j->n == 0 || jit > j->jmax) j->jmax = jit;
    if (dt > 2u * j->period) j->missed += dt / j->period - 1u;   /* скільки запусків не відбулося */
    uint32_t a = (uint32_t)(jit < 0 ? -jit : jit);
    if (a > tol) j->over_tol++;
    uint32_t a_us = a / cpu_mhz, b = 0;
    while (b < JIT_BINS - 1 && a_us > jit_edges_us[b]) b++;
    j->hist[b]++;
    j->n++;
  }
  j->prev = now;
  j->have_prev = 1;
}

uint32_t jit_p99_le_us(const perf_jit_t *j)
{
  if (!j->n) return 0;
  uint32_t need = j->n - j->n / 100u, acc = 0;   /* ⌈0.99·n⌉ з точністю до 1 */
  for (unsigned b = 0; b < JIT_BINS; b++) {
    acc += j->hist[b];
    if (acc >= need) return b < JIT_BINS - 1 ? jit_edges_us[b] : UINT32_MAX;
  }
  return UINT32_MAX;
}

int jit_format(char *buf, unsigned len, const perf_jit_t *j, uint32_t cpu_mhz)
{
  char a[16], b[16];
  uint32_t p99 = jit_p99_le_us(j);
  char p[12];
  if (p99 == UINT32_MAX) strcpy(p, "inf"); else sprintf(p, "%lu", (unsigned long)p99);
  return snprintf(buf, len, "JIT name=%s n=%lu period_us=%lu min_us=%s max_us=%s missed=%lu over_tol=%lu p99_le_us=%s\r\n",
                  j->name, (unsigned long)j->n, (unsigned long)(j->period / cpu_mhz),
                  us10(a, cyc_to_us10(j->jmin, cpu_mhz)), us10(b, cyc_to_us10(j->jmax, cpu_mhz)),
                  (unsigned long)j->missed, (unsigned long)j->over_tol, p);
}

int jit_format_hist(char *buf, unsigned len, const perf_jit_t *j)
{
  int n = snprintf(buf, len, "HIST name=%s", j->name);
  for (unsigned b = 0; b < JIT_BINS && n > 0 && (unsigned)n < len; b++) {
    if (b < JIT_BINS - 1) n += snprintf(buf + n, len - (unsigned)n, " le%lu=%lu",
                                        (unsigned long)jit_edges_us[b], (unsigned long)j->hist[b]);
    else n += snprintf(buf + n, len - (unsigned)n, " inf=%lu\r\n", (unsigned long)j->hist[b]);
  }
  return n;
}
