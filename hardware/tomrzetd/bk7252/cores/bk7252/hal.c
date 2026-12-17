/* Minimal bare-metal HAL. Register maps from pinned bk7252-cam. */
#include "hal.h"
#include "hardware/gpio.h"
#include "hardware/icu.h"
#include "soc/uart.h"
#include "soc/timer.h"
#include "boot.h"
#include <stdint.h>
static volatile uint32_t ticks;
extern void ab_irq(void), ab_trap(void);
static bool serial_on;
void ab_tick_irq(void) {
    uint32_t status = hw_icu->irq_status.v;
    hw_icu->irq_status.v = status & ICU_INT_IRQ_MASK;
    if ((status & IRQ_SOURCE_TIMER) && (hw_timer_bank0->ctrl.int_status & 1u)) {
        /* Enable timer 0, clear its W1C status; divider stays zero. */
        hw_timer_bank0->ctrl.v = 1u | (1u << 7);
        ++ticks;
    }
}
void ab_init(void) {
    volatile uintptr_t *vectors = (volatile uintptr_t *)RAM_VECTORS_IRQ_ADDR;
    for (unsigned i=0;i<7;++i) vectors[i] = (uintptr_t)ab_trap;
    vectors[0] = (uintptr_t)ab_irq;
    hw_icu->global_int_en.v = 0;
    hw_icu->irq_enable.v = 0;
    hw_icu->irq_raw_status.v = hw_icu->irq_raw_status.v;
    hw_icu->irq_status.v = hw_icu->irq_status.v;
    /* Bare-metal v0.1 has no watchdog service; power down ARM WDT. */
    hw_icu->peri_clk_pwd.arm_wdt = 1;
    hw_icu->peri_clk_pwd.timer_26m = 0;
    hw_icu->peri_clk_pwd.timer_32k = 0;
    hw_timer_bank0->ctrl.v = 7u << 7;
    hw_timer_bank1->ctrl.v = 7u << 7;
    hw_timer_bank0->counter[0] = TIMER_BANK_0_FREQ / 1000u;
    ticks = 0;
    hw_timer_bank0->ctrl.v = 1u;
    hw_icu->irq_enable.v = IRQ_SOURCE_TIMER;
    hw_icu->global_int_en.v = 1u;
    /* ARMv5: only IRQ enabled, FIQ masked. */
    uint32_t flags;
    __asm__ volatile("mrs %0,cpsr\n\tbic %0,%0,#0x80\n\tmsr cpsr_c,%0" : "=&r"(flags) :: "memory","cc");
}
uint32_t ab_millis(void) { return ticks; }
bool ab_serial_begin(uint32_t baud) {
    if (!baud || baud > XTAL_CLOCK_HZ || XTAL_CLOCK_HZ/baud > 8191u) return false;
    icu_uart1_power_down();
    gpio_config_function(GPIO_FUNC_UART1);
    icu_uart1_clk(PERI_CLK_26M_XTAL);
    icu_uart1_power_up();
    hw_write_fields(hw_uart1->config, .tx_enable=1,.rx_enable=1,.data_length=3,.clk_div=XTAL_CLOCK_HZ/baud);
    hw_write_fields(hw_uart1->fifo_config, .tx_fifo_threshold=0x40,.rx_fifo_threshold=0x10);
    hw_uart1->flow_config.v=0; hw_uart1->wakeup_config.v=0;
    hw_uart1->int_enable.v=0; hw_uart1->int_status.v=hw_uart1->int_status.v;
    serial_on=true; return true;
}
int ab_serial_available(void) { return serial_on ? hw_uart1->fifo_status.rx_fifo_count : 0; }
int ab_serial_read(void) { return serial_on && hw_uart1->fifo_status.rd_ready ? (int)hw_uart1->fifo_data.rx : -1; }
bool ab_serial_write(uint8_t b) {
    if (!serial_on) return false;
    uint32_t start=ab_millis();
    while(hw_uart1->fifo_status.tx_fifo_count>=128u || !hw_uart1->fifo_status.wr_ready)
        if ((uint32_t)(ab_millis()-start)>=1000u) return false;
    hw_uart1->fifo_data.v=b; return true;
}
void ab_serial_flush(void) {
    if(!serial_on) return;
    uint32_t start=ab_millis();
    while(!hw_uart1->fifo_status.tx_fifo_empty)
        if ((uint32_t)(ab_millis()-start)>=1000u) return;
}
