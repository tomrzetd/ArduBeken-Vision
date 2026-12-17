#include "Arduino.h"
#include "hal.h"
#include <errno.h>
extern "C" {
void __libc_init_array(void);
extern char _heap_start, _stack_begin;
void _init() {}
void _fini() {}
void *_sbrk(ptrdiff_t n) {
    static uintptr_t pos=(uintptr_t)&_heap_start;
    uintptr_t lo=(uintptr_t)&_heap_start, hi=(uintptr_t)&_stack_begin;
    if ((n>=0 && (uintptr_t)n>hi-pos) || (n<0 && (0u-(uintptr_t)n)>pos-lo)) { errno=ENOMEM; return (void*)-1; }
    uintptr_t old=pos; pos+=(uintptr_t)n; return (void*)old;
}
void _exit(int) { for(;;) {} }
void _start() {
    ab_init();
    __libc_init_array();
    setup();
    for(;;) { loop(); yield(); }
}
}
