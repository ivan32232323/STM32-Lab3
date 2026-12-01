/**
 * bench-fixture.chip.c — стендова фікстура ЛР3 для Wokwi (Custom Chips API).
 *
 * У формі A такі речі роблять руками або приладами: генератор імпульсів на
 * кнопку і «затискання» SDA пінцетом на GND. У симуляторі їх відтворює цей чип,
 * щоб сценарії (методичка 6.2) були повторюваними:
 *
 *  1) Генератор натискань. Поки STIM_EN = 1, через псевдовипадкові інтервали
 *     [minGapMs; maxGapMs] тягне STIM (паралельно кнопці MODE, open-drain) у 0 на
 *     pressMs, з bounceN імпульсами брязкоту 0.2/0.3 мс на початку натискання.
 *     Інтервали не залежать від МК — подія приходить у випадковий момент циклу.
 *  2) Відмова I²C. Поки FAULT = 1, SDA утримується в 0 (open-drain).
 *     bootHoldMs > 0 — SDA утримується з моменту старту (сенсор «ще не готовий»).
 *
 * attr_init() повертає дескриптор атрибута, значення — attr_read() (проблема 3 у звіті).
 * Збірка: make -C chips (clang --target=wasm32, без libc).
 */
#include "wokwi-api.h"

typedef enum { P_IDLE, P_BOUNCE_LOW, P_BOUNCE_HIGH, P_PRESS } phase_t;

typedef struct {
  pin_t stim_en, stim, fault, sda;
  timer_t t_stim, t_boot;
  uint32_t seed, min_gap_ms, max_gap_ms, press_ms, bounce_n;
  uint32_t bounce_left, presses;
  phase_t phase;
  uint8_t boot_hold;
} fix_t;

static fix_t F;

static uint32_t rnd(fix_t *f)                     /* xorshift32 */
{
  uint32_t x = f->seed;
  x ^= x << 13; x ^= x >> 17; x ^= x << 5;
  return f->seed = x;
}

static void stim_low(fix_t *f, int low) { pin_mode(f->stim, low ? OUTPUT_LOW : INPUT); }

static void schedule_gap(fix_t *f)
{
  uint32_t span = f->max_gap_ms > f->min_gap_ms ? f->max_gap_ms - f->min_gap_ms : 1u;
  uint32_t us = (f->min_gap_ms + rnd(f) % span) * 1000u + rnd(f) % 1000u;   /* + субмілісекундний зсув */
  f->phase = P_IDLE;
  timer_start(f->t_stim, us, false);
}

static void on_stim_timer(void *ud)
{
  fix_t *f = ud;
  switch (f->phase) {
  case P_IDLE:
    if (!pin_read(f->stim_en)) return;            /* генератор вимкнено */
    f->presses++;
    f->bounce_left = f->bounce_n;
    stim_low(f, 1);
    if (f->bounce_left) { f->phase = P_BOUNCE_LOW; timer_start(f->t_stim, 200, false); }
    else { f->phase = P_PRESS; timer_start(f->t_stim, f->press_ms * 1000u, false); }
    break;
  case P_BOUNCE_LOW:
    stim_low(f, 0);
    f->phase = P_BOUNCE_HIGH;
    timer_start(f->t_stim, 300, false);
    break;
  case P_BOUNCE_HIGH:
    stim_low(f, 1);
    if (--f->bounce_left) { f->phase = P_BOUNCE_LOW; timer_start(f->t_stim, 200, false); }
    else { f->phase = P_PRESS; timer_start(f->t_stim, f->press_ms * 1000u, false); }
    break;
  case P_PRESS:
    stim_low(f, 0);                               /* відпустити */
    if (pin_read(f->stim_en)) schedule_gap(f); else f->phase = P_IDLE;
    break;
  }
}

static void sda_update(fix_t *f) { pin_mode(f->sda, (f->boot_hold || pin_read(f->fault)) ? OUTPUT_LOW : INPUT); }

static void on_boot_timer(void *ud) { fix_t *f = ud; f->boot_hold = 0; sda_update(f); }

static void on_pin(void *ud, pin_t pin, uint32_t value)
{
  fix_t *f = ud;
  if (pin == f->fault) { sda_update(f); return; }
  if (pin == f->stim_en && value == HIGH && f->phase == P_IDLE) schedule_gap(f);
}

void chip_init(void)
{
  fix_t *f = &F;
  f->stim_en = pin_init("STIM_EN", INPUT_PULLDOWN);
  f->fault   = pin_init("FAULT", INPUT_PULLDOWN);
  f->stim    = pin_init("STIM", INPUT);
  f->sda     = pin_init("SDA", INPUT);
  f->seed       = attr_read(attr_init("seed", 20261201));
  f->min_gap_ms = attr_read(attr_init("minGapMs", 150));
  f->max_gap_ms = attr_read(attr_init("maxGapMs", 650));
  f->press_ms   = attr_read(attr_init("pressMs", 40));
  f->bounce_n   = attr_read(attr_init("bounceN", 3));
  uint32_t boot_ms = attr_read(attr_init("bootHoldMs", 0));
  if (!f->seed) f->seed = 1;
  const timer_config_t ts = { .callback = on_stim_timer, .user_data = f };
  f->t_stim = timer_init(&ts);
  const timer_config_t tb = { .callback = on_boot_timer, .user_data = f };
  f->t_boot = timer_init(&tb);
  const pin_watch_config_t w = { .edge = BOTH, .pin_change = on_pin, .user_data = f };
  pin_watch(f->stim_en, &w);
  pin_watch(f->fault, &w);
  if (boot_ms) { f->boot_hold = 1; timer_start(f->t_boot, boot_ms * 1000u, false); }
  sda_update(f);
}
