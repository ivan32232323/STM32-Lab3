/* test_lab3.c — модулі ЛР3 без заліза: статистика/джитер (perf), журнал подій
 * (evlog), формат сторінок траєкторії (traj). */
#include "unity.h"
#include "perf.h"
#include "evlog.h"
#include "traj.h"
#include <string.h>

void setUp(void) {}
void tearDown(void) {}

#define MHZ 48u

static void test_perf_min_avg_max_and_format(void)
{
  perf_stat_t s = { .name = "imu" };
  perf_add(&s, 48 * 180); perf_add(&s, 48 * 410); perf_add(&s, 48 * 195);
  TEST_ASSERT_EQUAL_UINT32(3, s.count);
  TEST_ASSERT_EQUAL_UINT32(48 * 180, s.min);
  TEST_ASSERT_EQUAL_UINT32(48 * 410, s.max);
  char b[96];
  perf_format(b, sizeof b, &s, MHZ);
  TEST_ASSERT_EQUAL_STRING("STAT name=imu n=3 min_us=180.0 avg_us=261.7 max_us=410.0\r\n", b);
  perf_add(&s, 0xFFFFF000u);                  /* «крок назад» лічильника */
  TEST_ASSERT_EQUAL_UINT32(3, s.count);
  TEST_ASSERT_EQUAL_UINT32(1, s.bad);
  perf_format(b, sizeof b, &s, MHZ);
  TEST_ASSERT_EQUAL_STRING("STAT name=imu n=3 min_us=180.0 avg_us=261.7 max_us=410.0 bad=1\r\n", b);
  perf_reset(&s);
  TEST_ASSERT_EQUAL_UINT32(0, s.count);
  TEST_ASSERT_EQUAL_STRING("imu", s.name);
}

static void test_div64_and_us10(void)
{
  TEST_ASSERT_EQUAL_UINT32(1000, div64_32(48000ull, 48));
  TEST_ASSERT_EQUAL_UINT32(0xFFFFFFFFu, div64_32(1ull << 40, 1));       /* насичення */
  TEST_ASSERT_EQUAL_UINT32(123456789u, div64_32(123456789ull * 1000u + 999u, 1000));
  TEST_ASSERT_EQUAL_INT32(10, cyc_to_us10(48, MHZ));                     /* 1.0 мкс */
  TEST_ASSERT_EQUAL_INT32(-5, cyc_to_us10(-24, MHZ));                    /* −0.5 мкс */
  TEST_ASSERT_EQUAL_INT32(447392426, cyc_to_us10(0x7FFFFFFF, MHZ));      /* 44.7 с, без переповнення 32 біт */
}

/* Переповнення 32-бітного лічильника: різниця беззнакових значень коректна */
static void test_counter_wrap_difference(void)
{
  uint32_t a = 0xFFFFFF00u, b = 0x00000100u;
  TEST_ASSERT_EQUAL_UINT32(0x200u, b - a);
}

static void test_jitter_missed_hist_p99(void)
{
  perf_jit_t j;
  const uint32_t P = 20000u * MHZ;
  jit_init(&j, "ctrl", P);
  uint32_t t = 0xFFF00000u;                  /* стартуємо біля переповнення */
  jit_sample(&j, t, 1000u * MHZ, MHZ);
  for (int i = 0; i < 99; i++) { t += P + 10u * MHZ; jit_sample(&j, t, 1000u * MHZ, MHZ); }  /* +10 мкс */
  t += 3u * P;                               /* пропущено 2 запуски */
  jit_sample(&j, t, 1000u * MHZ, MHZ);
  TEST_ASSERT_EQUAL_UINT32(100, j.n);
  TEST_ASSERT_EQUAL_UINT32(2, j.missed);
  TEST_ASSERT_EQUAL_UINT32(1, j.over_tol);
  TEST_ASSERT_EQUAL_INT32(10 * MHZ, j.jmin);
  TEST_ASSERT_EQUAL_INT32((int32_t)(2u * P), j.jmax);
  TEST_ASSERT_EQUAL_UINT32(99, j.hist[0]);   /* ≤ 50 мкс */
  TEST_ASSERT_EQUAL_UINT32(1, j.hist[9]);              /* 40 мс -> бін ≤ 50 000 мкс */
  TEST_ASSERT_EQUAL_UINT32(50, jit_p99_le_us(&j));
  char b[160];
  jit_format(b, sizeof b, &j, MHZ);
  TEST_ASSERT_EQUAL_STRING("JIT name=ctrl n=100 period_us=20000 min_us=10.0 max_us=40000.0 missed=2 over_tol=1 p99_le_us=50\r\n", b);
  jit_format_hist(b, sizeof b, &j);
  TEST_ASSERT_NOT_NULL(strstr(b, "HIST name=ctrl le50=99 "));
  TEST_ASSERT_NOT_NULL(strstr(b, " inf=0\r\n"));
}

static void test_evlog_fifo_overflow_format(void)
{
  evlog_t l;
  evlog_init(&l);
  for (unsigned i = 0; i < EVLOG_SIZE + 5; i++) evlog_push(&l, EV_BTN, 1000u + i, (int32_t)i);
  TEST_ASSERT_EQUAL_UINT(EVLOG_SIZE - 1, evlog_count(&l));
  TEST_ASSERT_EQUAL_UINT32(6, l.dropped);
  TEST_ASSERT_EQUAL_UINT32(EVLOG_SIZE + 5, l.total);
  ev_t e;
  TEST_ASSERT_TRUE(evlog_pop(&l, &e));
  TEST_ASSERT_EQUAL_UINT32(1000, e.t_us);
  char b[64];
  evlog_format(b, sizeof b, &e);
  TEST_ASSERT_EQUAL_STRING("EVT t_us=1000 name=btn_press arg=0\r\n", b);
  TEST_ASSERT_EQUAL_STRING("?", evlog_name(EV_COUNT));
  while (evlog_pop(&l, &e)) { }
  TEST_ASSERT_EQUAL_UINT(0, evlog_count(&l));
}

static void test_crc16_known_vector(void)
{
  TEST_ASSERT_EQUAL_HEX16(0x29B1, crc16_ccitt((const uint8_t *)"123456789", 9));   /* CCITT-FALSE */
}

static void test_traj_page_roundtrip_and_corruption(void)
{
  uint8_t pg[TRAJ_PAGE_SIZE];
  memset(pg, 0xFF, sizeof pg);
  uint16_t n;
  TEST_ASSERT_EQUAL_INT(TRAJ_ERASED, traj_check(pg, 0, &n));
  for (unsigned i = 0; i < 10; i++) { traj_sample_t s = { (uint16_t)(1000 + i), (uint16_t)(2000 - i) }; traj_put(pg, i, s); }
  traj_seal(pg, 7, 10);
  TEST_ASSERT_EQUAL_INT(TRAJ_OK, traj_check(pg, 7, &n));
  TEST_ASSERT_EQUAL_UINT16(10, n);
  traj_sample_t s = traj_get(pg, 9);
  TEST_ASSERT_EQUAL_UINT16(1009, s.pan_us);
  TEST_ASSERT_EQUAL_UINT16(1991, s.tilt_us);
  TEST_ASSERT_EQUAL_INT(TRAJ_SEQ, traj_check(pg, 8, &n));
  pg[100] ^= 0x01;                           /* «зникнення живлення під час запису» */
  TEST_ASSERT_EQUAL_INT(TRAJ_CRC, traj_check(pg, 7, &n));
  pg[100] ^= 0x01;
  pg[4] = 0; pg[5] = 0;                      /* n = 0 */
  uint16_t c = crc16_ccitt(pg, 254); pg[254] = (uint8_t)c; pg[255] = (uint8_t)(c >> 8);
  TEST_ASSERT_EQUAL_INT(TRAJ_BAD, traj_check(pg, 7, &n));
  TEST_ASSERT_EQUAL_UINT32(TRAJ_BASE + 3u * 256u, traj_page_addr(3));
  TEST_ASSERT_TRUE(TRAJ_PAGES * TRAJ_PER_PAGE >= TRAJ_TARGET);  /* FR-11: 30 с @ 50 Гц вміщаються */
}

int main(void)
{
  UNITY_BEGIN();
  RUN_TEST(test_perf_min_avg_max_and_format);
  RUN_TEST(test_div64_and_us10);
  RUN_TEST(test_counter_wrap_difference);
  RUN_TEST(test_jitter_missed_hist_p99);
  RUN_TEST(test_evlog_fifo_overflow_format);
  RUN_TEST(test_crc16_known_vector);
  RUN_TEST(test_traj_page_roundtrip_and_corruption);
  return UNITY_END();
}
