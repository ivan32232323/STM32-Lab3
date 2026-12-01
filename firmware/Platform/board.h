/**
 * board.h — ЄДИНЕ місце знань про плату Nucleo-C031C6 (MB1717).
 *
 * Кожен рядок відповідає рядку таблиці docs/pinout.md; перевіряється
 * скриптом tools/check_pinout.py (board.h <-> firmware.ioc <-> diagram.json).
 * Включається лише з Core/ і Platform/ (App/ і Devices/ — заборонено,
 * див. tools/check_deps.py).
 */
#ifndef BOARD_H
#define BOARD_H

#include "stm32c0xx_hal.h"

/*        сигнал             порт   пін            AF                    Nucleo         */
/* USART2 -> ST-Link VCP */
#define BOARD_VCP_TX_PORT    GPIOA
#define BOARD_VCP_TX_PIN     GPIO_PIN_2   /* AF1 USART2_TX   -> ST-Link VCP  */
#define BOARD_VCP_RX_PORT    GPIOA
#define BOARD_VCP_RX_PIN     GPIO_PIN_3   /* AF1 USART2_RX                    */
#define BOARD_VCP_AF         GPIO_AF1_USART2

/* I2C1 -> MPU-6050 */
#define BOARD_I2C_PORT       GPIOB
#define BOARD_I2C_SCL_PIN    GPIO_PIN_8   /* AF6 I2C1_SCL    D15 / CN5-10     */
#define BOARD_I2C_SDA_PIN    GPIO_PIN_9   /* AF6 I2C1_SDA    D14 / CN5-9      */
#define BOARD_I2C_AF         GPIO_AF6_I2C1
#define BOARD_I2C_TIMING     0x10805D88u  /* 100 кГц @ I2CCLK 48 МГц (CubeMX, tr=tf=100 нс), docs/pinout.md §5 */

/* Апаратний I2C через HAL. У Wokwi модель I2C STM32C0 не тактує SCL у фазі
 * читання (ЛР2, docs/captures/analysis.md §A1), тож працює лише bit-bang на тих
 * самих пінах. ЛР3: HAL-гілка займає ~1.6 КБ flash, а 32 КБ C031 бракувало для
 * вимірювального коду, тому для форми B (Wokwi) її вимкнено. Форма A: make BOARD_I2C_HAL=1. */
#ifndef BOARD_I2C_HAL
#define BOARD_I2C_HAL        0
#endif

/* SPI1 -> W25Q64 */
#define BOARD_SPI_PORT       GPIOB
#define BOARD_SPI_SCK_PIN    GPIO_PIN_3   /* AF0 SPI1_SCK    D3  / CN9-4      */
#define BOARD_SPI_MISO_PIN   GPIO_PIN_4   /* AF0 SPI1_MISO   D5  / CN9-6      */
#define BOARD_SPI_MOSI_PIN   GPIO_PIN_5   /* AF0 SPI1_MOSI   D6  / CN9-7      */
#define BOARD_SPI_AF         GPIO_AF0_SPI1
#define BOARD_FLASH_CS_PORT  GPIOB
#define BOARD_FLASH_CS_PIN   GPIO_PIN_10  /* GPIO out, CS#   D4  / CN9-5      */
#define BOARD_SPI_PRESC      SPI_BAUDRATEPRESCALER_16   /* 48/16 = 3 МГц     */

/* ADC1 -> потенціометр */
#define BOARD_POT_PORT       GPIOA
#define BOARD_POT_PIN        GPIO_PIN_0   /* ADC1_IN0        A0  / CN8-1      */
#define BOARD_POT_CHANNEL    ADC_CHANNEL_0

/* TIM3 -> серво */
#define BOARD_SERVO_PORT     GPIOA
#define BOARD_SERVO_PAN_PIN  GPIO_PIN_6   /* AF1 TIM3_CH1    D12 / CN5-5      */
#define BOARD_SERVO_TILT_PIN GPIO_PIN_7   /* AF1 TIM3_CH2    D11 / CN5-4      */
#define BOARD_SERVO_AF       GPIO_AF1_TIM3
#define BOARD_SERVO_PSC      (48u - 1u)    /* 48 МГц / 48 = 1 МГц, 1 тік = 1 мкс */
#define BOARD_SERVO_ARR      (20000u - 1u) /* 20 мс -> 50 Гц                    */

/* GPIO */
#define BOARD_LED_PORT       GPIOA
#define BOARD_LED_PIN        GPIO_PIN_5   /* LD4 (бортовий)  D13 / CN5-6      */
#define BOARD_BTN_PORT       GPIOA
#define BOARD_BTN_PIN        GPIO_PIN_10  /* EXTI10 спад, pull-up D2 / CN9-3  */
/* Службові виходи для LA (ЛР3, docs/pinout.md §1a) */
#define BOARD_PROBE_LONG_PORT GPIOB
#define BOARD_PROBE_LONG_PIN GPIO_PIN_0   /* довга операція  D10 / CN5-3  (у ЛР2 — PROBE_ADC) */
#define BOARD_PROBE_CTRL_PORT GPIOA
#define BOARD_PROBE_CTRL_PIN GPIO_PIN_9   /* ctrl_task 50 Гц D8  / CN5-1  (у ЛР2 — PROBE_LOOP) */
#define BOARD_PROBE_EVT_PORT GPIOA
#define BOARD_PROBE_EVT_PIN  GPIO_PIN_15  /* реакція кнопки  D7  / CN9-8      */

/* Стендова фікстура (chips/bench-fixture): керуючі виходи */
#define BOARD_STIM_EN_PORT   GPIOA
#define BOARD_STIM_EN_PIN    GPIO_PIN_1   /* дозвіл генератора натискань A1 / CN8-2 */
#define BOARD_FAULT_SDA_PORT GPIOA
#define BOARD_FAULT_SDA_PIN  GPIO_PIN_4   /* «затиснути SDA на GND»     A2 / CN8-3 */

/* Пріоритети NVIC (Cortex-M0+: 4 рівні, 0 — найвищий) */
#define BOARD_IRQ_PRIO_UART  0u           /* байт кожні 87 мкс, буфер 1 байт       */
#define BOARD_IRQ_PRIO_BTN   1u           /* лише мітка часу                        */
                                          /* SysTick — 3 (TICK_INT_PRIORITY)        */

/* Хендли периферії (визначені в Core/Src/main.c, CubeMX) */
extern I2C_HandleTypeDef  hi2c1;
extern SPI_HandleTypeDef  hspi1;
extern UART_HandleTypeDef huart2;
extern ADC_HandleTypeDef  hadc1;
extern TIM_HandleTypeDef  htim3;

#endif
