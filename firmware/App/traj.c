#include "traj.h"

uint16_t crc16_ccitt(const uint8_t *p, unsigned n)
{
  uint16_t c = 0xFFFFu;
  while (n--) {
    c ^= (uint16_t)(*p++ << 8);
    for (int b = 0; b < 8; b++) c = (uint16_t)((c & 0x8000u) ? ((unsigned)c << 1) ^ 0x1021u : ((unsigned)c << 1));
  }
  return c;
}

static void put16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static uint16_t get16(const uint8_t *p) { return (uint16_t)(p[0] | (p[1] << 8)); }

void traj_put(uint8_t *page, unsigned i, traj_sample_t s)
{
  uint8_t *q = page + 6 + 4u * i;
  put16(q, s.pan_us);
  put16(q + 2, s.tilt_us);
}

traj_sample_t traj_get(const uint8_t *page, unsigned i)
{
  const uint8_t *q = page + 6 + 4u * i;
  traj_sample_t s = { get16(q), get16(q + 2) };
  return s;
}

void traj_seal(uint8_t *page, uint16_t seq, uint16_t n)
{
  put16(page, TRAJ_MAGIC);
  put16(page + 2, seq);
  put16(page + 4, n);
  for (unsigned i = n; i < TRAJ_PER_PAGE; i++) { traj_sample_t z = { 0xFFFFu, 0xFFFFu }; traj_put(page, i, z); }
  put16(page + 254, crc16_ccitt(page, 254));
}

traj_status_t traj_check(const uint8_t *page, uint16_t seq, uint16_t *n)
{
  *n = 0;
  uint16_t magic = get16(page);
  if (magic == 0xFFFFu) return TRAJ_ERASED;
  if (crc16_ccitt(page, 254) != get16(page + 254)) return TRAJ_CRC;
  if (magic != TRAJ_MAGIC) return TRAJ_BAD;
  if (get16(page + 2) != seq) return TRAJ_SEQ;
  uint16_t k = get16(page + 4);
  if (k == 0 || k > TRAJ_PER_PAGE) return TRAJ_BAD;
  *n = k;
  return TRAJ_OK;
}
