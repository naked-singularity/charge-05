#ifndef CHARGE05_S72_CURRENT_TIMING_H
#define CHARGE05_S72_CURRENT_TIMING_H
/* TCB0 CLKDIV2, 128 samples in nominal 10 ms. Use timer ticks, not CPU
 * cycles or a time unit conversion with a hidden factor of ten. */
#define MEAN_SAMPLES 128U
#define MEAN_RATE_HZ 12800UL
#define MEAN_STEP_TICKS (F_CPU / (2UL * MEAN_RATE_HZ))
#define MEAN_STEP ((uint16_t)MEAN_STEP_TICKS)
#if (F_CPU == 20000000UL && MEAN_STEP_TICKS != 781UL) || (F_CPU == 16000000UL && MEAN_STEP_TICKS != 625UL)
#error "Incorrect current sampling interval"
#endif
#endif
