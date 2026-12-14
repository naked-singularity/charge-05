#ifndef CHARGE05_S72_CHARGE_H
#define CHARGE05_S72_CHARGE_H
#include <stdint.h>

/* Host-only profile kernel; no automatic arming, actuator or ADC access.
 * Configuration is explicit. No operational battery settings compiled in.
 * vbat is a qualified BATTERY measurement, not blindly substituted PSU VOUT.
 * The caller owns permission, sample validity/freshness, reverse current,
 * independent safety and a real elapsed-time source. */
enum { CHARGE_OFF, CHARGE_BULK, CHARGE_ABS, CHARGE_FLOAT, CHARGE_INHIBIT };
enum { CHARGE_NONE, CHARGE_STOP, CHARGE_UNSAFE, CHARGE_BAD_CONFIG,
       CHARGE_ABS_COMPLETE, CHARGE_ABS_TIMEOUT };
typedef struct {
    uint16_t abs_mv, float_mv, rebulk_mv, band_mv;
    uint16_t bulk_s, abs_valid_s, abs_wall_s, rebulk_s;
} ChargeConfig;
typedef struct {
    uint16_t qualified_s, wall_s;
    uint8_t state, reason;
} ChargeProfile;

static inline uint8_t charge_config_ok(const ChargeConfig *c)
{
    return c->rebulk_mv>=10000U && c->rebulk_mv<c->float_mv &&
           c->float_mv<c->abs_mv && c->abs_mv<=14200U &&
           c->band_mv && c->band_mv<c->float_mv-c->rebulk_mv &&
           c->band_mv<c->abs_mv-c->float_mv && c->bulk_s &&
           c->abs_valid_s && c->abs_wall_s>=c->abs_valid_s && c->rebulk_s;
}
static inline void charge_enter(ChargeProfile *s,uint8_t state,uint8_t reason)
{
    s->qualified_s=0; s->wall_s=0; s->state=state; s->reason=reason;
}
static inline uint16_t charge_target(const ChargeProfile *s,const ChargeConfig *c)
{
    switch(s->state) {
    case CHARGE_BULK: case CHARGE_ABS: return c->abs_mv;
    case CHARGE_FLOAT: return c->float_mv;
    default: return 0;
    }
}
/* Call only on a new, explicit authorization edge; never on periodic SET.
 * Conservative reset/start: above rebulk threshold start FLOAT rather
 * than repeating a full absorption due to power cycling. */
static inline uint8_t charge_start(ChargeProfile *s,const ChargeConfig *c,
                                  uint16_t vbat,uint8_t permitted)
{
    if(s->state!=CHARGE_OFF) return 0;
    if(!charge_config_ok(c)) { charge_enter(s,CHARGE_INHIBIT,CHARGE_BAD_CONFIG); return 0; }
    if(!permitted || !vbat || vbat==UINT16_MAX) {
        charge_enter(s,CHARGE_INHIBIT,CHARGE_UNSAFE); return 0;
    }
    charge_enter(s,vbat<=c->rebulk_mv?CHARGE_BULK:CHARGE_FLOAT,CHARGE_NONE);
    return 1;
}
/* STOP is not an electrical disconnect. A latched inhibit is intentionally
 * not cleared by STOP; explicit reset/commissioning is outside this kernel. */
static inline void charge_stop(ChargeProfile *s)
{
    if(s->state!=CHARGE_INHIBIT) charge_enter(s,CHARGE_OFF,CHARGE_STOP);
}
/* Every sample: safety gate acts immediately even without a time tick.
 * second=1 ONLY once per elapsed full second, no replay/catch-up. For
 * qualification, caller must attest conditions held throughout that second:
 * at_abs: actual qualified Vbat in configured band; own_charge: own
 * positive charging current above the qualified noise floor throughout
 * the second. Bulk recognizes voltage even with an external source;
 * Absorption credits time only when both conditions hold.
 * below_rebulk: Vbat <= configured threshold.
 * Gaps/unsafe sensing revoke permission. Tick scheduling is NOT integrated.
 * Wall time is independent of qualified time; no false full-SOC assertion. */
static inline uint16_t charge_update(ChargeProfile *s,const ChargeConfig *c,
    uint16_t vbat,uint8_t permitted,uint8_t second,uint8_t at_abs,
    uint8_t own_charge,uint8_t below_rebulk)
{
    if(s->state==CHARGE_OFF || s->state==CHARGE_INHIBIT) return 0;
    if(!permitted || !vbat || vbat==UINT16_MAX) {
        charge_enter(s,CHARGE_INHIBIT,CHARGE_UNSAFE); return 0;
    }
    /* Configuration is immutable between start and stop. */
    uint16_t lo=c->abs_mv-c->band_mv, hi=c->abs_mv+c->band_mv;
    uint8_t at=at_abs && vbat>=lo && vbat<=hi;
    uint8_t low=below_rebulk && vbat<=c->rebulk_mv;
    if(s->state==CHARGE_BULK) {
        if(!at) s->qualified_s=0;
        else if(second && ++s->qualified_s>=c->bulk_s)
            charge_enter(s,CHARGE_ABS,CHARGE_NONE);
    } else if(s->state==CHARGE_ABS && second) {
        ++s->wall_s;
        if(at && own_charge) ++s->qualified_s;
        if(s->qualified_s>=c->abs_valid_s)
            charge_enter(s,CHARGE_FLOAT,CHARGE_ABS_COMPLETE);
        else if(s->wall_s>=c->abs_wall_s)
            charge_enter(s,CHARGE_FLOAT,CHARGE_ABS_TIMEOUT);
    } else if(s->state==CHARGE_FLOAT) {
        if(!low) s->qualified_s=0;
        else if(second && ++s->qualified_s>=c->rebulk_s)
            charge_enter(s,CHARGE_BULK,CHARGE_NONE);
    }
    return charge_target(s,c);
}
#endif
