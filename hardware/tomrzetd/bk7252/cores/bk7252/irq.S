.syntax unified
.arm
.text
.align 2
.global ab_irq
.type ab_irq,%function
ab_irq:
    /* boot_vectors.S has already saved r0,r1. Maintain 8-byte alignment. */
    push {r2,r3,r12,lr}
    bl ab_tick_irq
    pop {r2,r3,r12,lr}
    pop {r0,r1}
    subs pc,lr,#4
.global ab_trap
.type ab_trap,%function
ab_trap:
    mrs r0,cpsr
    orr r0,r0,#0xc0
    msr cpsr_c,r0
1:  b 1b
