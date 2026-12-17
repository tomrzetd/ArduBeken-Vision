#pragma once
#include <stdint.h>
#include <stdbool.h>
#ifdef __cplusplus
extern "C" {
#endif
void ab_init(void);
uint32_t ab_millis(void);
bool ab_serial_begin(uint32_t baud);
int ab_serial_available(void);
int ab_serial_read(void);
bool ab_serial_write(uint8_t b);
void ab_serial_flush(void);
#ifdef __cplusplus
}
#endif
