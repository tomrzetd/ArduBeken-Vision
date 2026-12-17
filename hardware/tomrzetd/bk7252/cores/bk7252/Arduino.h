#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include "pins_arduino.h"
#define LOW 0
#define HIGH 1
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define INPUT_PULLDOWN 3
typedef uint8_t byte;
#ifdef __cplusplus
extern "C" {
#endif
void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t value);
int digitalRead(uint8_t pin);
unsigned long millis(void);
void delay(unsigned long ms);
void yield(void);
bool digitalPinIsAllowed(uint8_t pin);
#ifdef __cplusplus
}
class HardwareSerial {
public:
    void begin(unsigned long baud);
    int available();
    int read();
    size_t write(uint8_t b);
    size_t write(const char *s);
    size_t print(const char *s) { return write(s); }
    size_t print(unsigned long n, uint8_t base=10);
    size_t print(long n, uint8_t base=10);
    size_t print(int n, uint8_t base=10) { return print((long)n,base); }
    size_t print(unsigned int n, uint8_t base=10) { return print((unsigned long)n,base); }
    size_t println();
    template<class T> size_t println(T n) { return print(n)+println(); }
    void flush();
    explicit operator bool() const { return ready; }
private:
    bool ready = false;
};
extern HardwareSerial Serial;
void setup();
void loop();
#define DEC 10
#define HEX 16
#define BIN 2
#endif
