#include "Arduino.h"
#include "hal.h"
#include "hardware/gpio.h"
#include <assert.h>
#include <string>
#include <limits.h>
static std::string out;
static uint32_t tick=0;
static int gpioCalls=0;
extern "C" {
void gpio_config(gpio_num_t,gpio_dir_t){++gpioCalls;}
void gpio_put(gpio_num_t,bool){++gpioCalls;}
uint8_t gpio_get(gpio_num_t){++gpioCalls;return 1;}
bool ab_serial_begin(uint32_t b){return b==115200;}
int ab_serial_available(){return 1;}
int ab_serial_read(){return 'x';}
bool ab_serial_write(uint8_t b){out+=(char)b;return true;}
void ab_serial_flush(){}
uint32_t ab_millis(){return tick;}
void yield(){++tick;}
}
int main(){
    Serial.begin(0);assert(!Serial);
    Serial.begin(115200);assert(Serial);
    Serial.println("ok");Serial.println(-123);Serial.print(255,HEX);
    assert(out=="ok\r\n-123\r\nFF");
    assert(Serial.read()=='x');
    assert(!digitalPinIsAllowed(10));pinMode(10,OUTPUT);digitalWrite(10,HIGH);assert(gpioCalls==0);
    pinMode(LED_BUILTIN,OUTPUT);digitalWrite(LED_BUILTIN,LOW);
    assert(gpioCalls==(BOARD_LED_ALLOWED?2:0));
    tick=0xfffffffe;delay(5);assert(tick==3);
    return 0;
}
