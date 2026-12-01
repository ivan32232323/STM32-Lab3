/**
 * platform_isr.h — точки входу Platform/ для Core/ (обробники переривань і
 * старт). App/ цей заголовок не включає (tools/check_deps.py).
 */
#ifndef PLATFORM_ISR_H
#define PLATFORM_ISR_H

void plat_uart_isr(void);     /* з USART2_IRQHandler                      */
void plat_stack_paint(void);  /* першим рядком main(), до HAL_Init()       */

#endif
