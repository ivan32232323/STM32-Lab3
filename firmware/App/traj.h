/**
 * traj.h — формат запису траєкторії у W25Q64 (FR-11), ЛР3.
 *
 * Сторінка 256 Б = одна інструкція Page Program:
 *   [0..1]  magic 'T','R' (0x5254)        [2..3] seq — номер сторінки
 *   [4..5]  n — кількість зразків (≤ 62)  [6..253] 62 × (pan_us, tilt_us), u16 LE
 *   [254..255] CRC-16/CCITT-FALSE над байтами 0..253
 * Стерта сторінка (magic = 0xFFFF) — кінець запису. Пошкоджена сторінка
 * (CRC) після зникнення живлення/скидання під час запису — теж кінець, але
 * рахується окремо (crc_err), щоб перевірити цілісність (методичка 6.2 п.8).
 *
 * Область: 2 сектори з адреси TRAJ_BASE (32 сторінки, ≤ 1984 зразки = 39.7 с @50 Гц).
 * Чисті функції, без SPI — тестуються на хості.
 */
#ifndef TRAJ_H
#define TRAJ_H

#include <stdint.h>

#define TRAJ_BASE         0x010000u
#define TRAJ_SECTORS      2u
#define TRAJ_PAGES        32u
#define TRAJ_PER_PAGE     62u
#define TRAJ_TARGET       1500u        /* 30 с × 50 Гц (FR-11) */
#define TRAJ_PAGE_SIZE    256u
#define TRAJ_MAGIC        0x5254u

typedef struct { uint16_t pan_us, tilt_us; } traj_sample_t;

typedef enum { TRAJ_OK = 0, TRAJ_ERASED = -1, TRAJ_CRC = -2, TRAJ_SEQ = -3, TRAJ_BAD = -4 } traj_status_t;

uint16_t crc16_ccitt(const uint8_t *p, unsigned n);
/* Записати зразок i (0..61) у буфер сторінки */
void traj_put(uint8_t *page, unsigned i, traj_sample_t s);
/* Заповнити заголовок і CRC перед Page Program */
void traj_seal(uint8_t *page, uint16_t seq, uint16_t n);
/* Перевірити сторінку; *n — кількість зразків */
traj_status_t traj_check(const uint8_t *page, uint16_t seq, uint16_t *n);
traj_sample_t traj_get(const uint8_t *page, unsigned i);
static inline uint32_t traj_page_addr(unsigned seq) { return TRAJ_BASE + seq * TRAJ_PAGE_SIZE; }

#endif
