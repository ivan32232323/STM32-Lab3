/** stm32c0xx_it.c — обробники переривань Cortex-M0+ (ЛР3: + EXTI кнопки, USART2 RX) */
#include "main.h"
#include "platform_isr.h"

void NMI_Handler(void)       { while (1) { } }
void HardFault_Handler(void) { while (1) { } }
void SVC_Handler(void)       { }
void PendSV_Handler(void)    { }
void SysTick_Handler(void)   { HAL_IncTick(); }

/* Кнопка MODE, PA10 -> EXTI10 (лінії 4..15 мають спільний вектор).
 * Сам обробник лише фіксує мітку часу (Platform/platform.c). */
void EXTI4_15_IRQHandler(void) { HAL_GPIO_EXTI_IRQHandler(BOARD_BTN_PIN); }

/* USART2: RXNE -> кільцевий буфер, ORE -> лічильник */
void USART2_IRQHandler(void) { plat_uart_isr(); }
