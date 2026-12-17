#include "Arduino.h"
#include "hal.h"
#include "hardware/gpio.h"
HardwareSerial Serial;
extern "C" bool digitalPinIsAllowed(uint8_t pin) {
    return BOARD_LED_ALLOWED && pin == LED_BUILTIN;
}
extern "C" void pinMode(uint8_t pin, uint8_t mode) {
    if (!digitalPinIsAllowed(pin)) return;
    switch(mode) {
        case OUTPUT: gpio_config(pin,GPIO_OUT); break;
        case INPUT: gpio_config(pin,GPIO_IN); break;
        case INPUT_PULLUP: gpio_config(pin,GPIO_IN_PULLUP); break;
        case INPUT_PULLDOWN: gpio_config(pin,GPIO_IN_PULLDOWN); break;
    }
}
extern "C" void digitalWrite(uint8_t pin,uint8_t value) { if(digitalPinIsAllowed(pin)) gpio_put(pin,value!=LOW); }
extern "C" int digitalRead(uint8_t pin) { return digitalPinIsAllowed(pin) ? gpio_get(pin) : LOW; }
extern "C" unsigned long millis() { return ab_millis(); }
extern "C" __attribute__((weak)) void yield() {}
extern "C" void delay(unsigned long ms) {
    if (!ms) return;
    uint32_t start=ab_millis();
    while ((uint32_t)(ab_millis()-start)<ms) yield();
}
void HardwareSerial::begin(unsigned long baud) { ready=ab_serial_begin(baud); }
int HardwareSerial::available() { return ready ? ab_serial_available() : 0; }
int HardwareSerial::read() { return ready ? ab_serial_read() : -1; }
size_t HardwareSerial::write(uint8_t b) { return ready && ab_serial_write(b) ? 1 : 0; }
size_t HardwareSerial::write(const char *s) {
    size_t n=0; if(s) while(*s && write((uint8_t)*s++)) ++n; return n;
}
size_t HardwareSerial::print(unsigned long n,uint8_t base) {
    if(base<2 || base>36) return 0;
    char buf[sizeof(n)*8+1]; char *p=buf+sizeof(buf); *--p=0;
    do { unsigned d=n%base; *--p=(char)(d<10?'0'+d:'A'+d-10); n/=base; } while(n);
    return write(p);
}
size_t HardwareSerial::print(long n,uint8_t base) {
    if (n<0 && base==10) { size_t count=write((uint8_t)'-'); return count+print(0ul-(unsigned long)n,base); }
    return print((unsigned long)n,base);
}
size_t HardwareSerial::println() { return write("\r\n"); }
void HardwareSerial::flush() { if(ready) ab_serial_flush(); }
