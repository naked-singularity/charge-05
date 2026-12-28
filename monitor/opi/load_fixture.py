#!/usr/bin/env python3
"""Exclusive H3 GPIO fixture, optional hardware PWM0 on PA5, default off."""
import argparse
import signal
import time
from pathlib import Path

OFF, A, B, BOTH = 0, 1, 2, 3
LOAD_DUTIES = tuple(range(0, 101, 10))
PINS = (7, 8, 9)  # H3 PA7/PA8/PA9; physical 29/31/33


PWM_PERIODS = {10_000_000: 100, 2_000_000: 500, 1_000_000: 1000}


class HardwarePWM:
    """Linux PWM sysfs: root-owned service helper exports and zeros PWM0."""
    def __init__(self, directory):
        self.directory = Path(directory)
        self.period_ns = int((self.directory / 'period').read_text())
        if self.period_ns not in PWM_PERIODS:
            raise ValueError('PWM0 period must be 100, 500 or 1000 Hz')
        self.hz = PWM_PERIODS[self.period_ns]
        if (self.directory / 'polarity').read_text().strip() != 'inversed':
            raise ValueError('PWM0 polarity must be inversed for C945 driver')
        if (self.directory / 'enable').read_text().strip() != '1':
            raise ValueError('PWM0 must be enabled at zero duty by service helper')
        self.set(0)

    def set(self, duty):
        if type(duty) is not int or not 0 <= duty <= 100:
            raise ValueError('invalid PWM duty')
        (self.directory / 'duty_cycle').write_text(str(self.period_ns*duty//100)+'\n')

    @classmethod
    def open(cls):
        chips = [p for p in Path('/sys/class/pwm').glob('pwmchip*')
                 if '1c21400' in str((p/'device').resolve())]
        if len(chips) != 1:
            raise ValueError('expected exactly one H3 PWM controller 1c21400')
        return cls(chips[0]/'pwm0')


class Fixture:
    def __init__(self, write, release=lambda: None, pwm=None, *, single=False):
        if single and pwm is None:
            raise ValueError('single load requires PWM0')
        self.single = single
        self.write, self.release = write, release
        self.mask = OFF
        self.duty = 0
        self.pwm = pwm
        self.failed = False
        self.closed = False

    def set(self, mask, duty=100):
        self._set(mask, duty, fine=False)

    def set_virtual(self, duty):
        if not self.single or getattr(self.pwm, 'hz', None) != 500:
            raise ValueError('virtual load requires single-load PWM0 at 500 Hz')
        self._set(BOTH, duty, fine=True)

    def _set(self, mask, duty, *, fine):
        if self.failed or self.closed:
            raise RuntimeError("fixture unavailable")
        if type(mask) is not int or mask not in (OFF, A, B, BOTH):
            raise ValueError("invalid fixture mask")
        if type(duty) is not int or not 0 <= duty <= 100:
            raise ValueError('invalid duty')
        if mask == OFF or duty == 0:
            mask, duty = OFF, 0
        if self.single and (mask not in (OFF, BOTH) or not fine and duty not in LOAD_DUTIES):
            raise ValueError('single load accepts OFF or combined load at 10% steps')
        if self.pwm is None and duty not in (0,100):
            raise ValueError('fractional PWM requires PWM0')
        if mask == self.mask and duty == self.duty:
            return
        try:
            # Disable first, set directions, enable last; never enable on an
            # intermediate mask. Gate-source pulldowns discharge the MOSFETs.
            if self.pwm is not None and mask == self.mask:
                self.pwm.set(duty)
            else:
                # PA7/8 LOW before stopping PWM; PA9 always LOW in PWM mode.
                self.write(0, 0, 0)
                if self.pwm is not None:
                    self.pwm.set(0)
                if mask:
                    self.write(int(bool(mask & A)), int(bool(mask & B)), 0)
                    if self.pwm is not None:
                        self.pwm.set(duty)
                    else:
                        self.write(int(bool(mask & A)), int(bool(mask & B)), 1)
            self.mask, self.duty = mask, duty
        except (OSError, RuntimeError):
            self.failed = True
            self.close()
            raise

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.write(0, 0, 0)
        except (OSError, RuntimeError):
            self.failed = True
        finally:
            if self.pwm is not None:
                try:
                    self.pwm.set(0)
                except (OSError, RuntimeError):
                    self.failed = True
            try:
                self.release()
            except (OSError, RuntimeError):
                self.failed = True
            finally:
                self.mask, self.duty = OFF, 0

    @classmethod
    def open_single(cls):
        return cls(lambda *_: None, pwm=HardwarePWM.open(), single=True)

    @classmethod
    def open(cls, path, hardware_pwm=False):
        # Explicit device selected by operator after gpioinfo; refuse wrong
        # controller, never guess gpiochip enumeration or use sysfs export.
        import gpiod
        pwm = HardwarePWM.open() if hardware_pwm else None
        if hasattr(gpiod, "request_lines"):
            from gpiod.line import Direction, Value
            with gpiod.Chip(path) as chip:
                if "1c20800" not in chip.get_info().label:
                    raise ValueError("expected H3 main pinctrl 1c20800")
            req = gpiod.request_lines(path, consumer="charge05-load",
                config={PINS: gpiod.LineSettings(direction=Direction.OUTPUT,
                                                output_value=Value.INACTIVE)})
            def write(a,b,en):
                req.set_values(dict(zip(PINS, (Value.ACTIVE if x else Value.INACTIVE
                                              for x in (a,b,en)))))
            return cls(write, req.release, pwm)
        chip = gpiod.Chip(path)
        try:
            if "1c20800" not in chip.label():
                raise ValueError("expected H3 main pinctrl 1c20800")
            lines = chip.get_lines(list(PINS))
            lines.request(consumer="charge05-load", type=gpiod.LINE_REQ_DIR_OUT,
                          default_vals=[0,0,0])
        except BaseException:
            chip.close()
            raise
        def release():
            try:
                lines.release()
            finally:
                chip.close()
        return cls(lambda a,b,en: lines.set_values([a,b,en]), release, pwm)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chip", required=True)
    ap.add_argument("--test", choices=("A","B"), required=True)
    ap.add_argument("--hardware-pwm", action="store_true")
    ap.add_argument("--duty", type=int, choices=(25,50,75,100), default=100)
    ap.add_argument("--no-load", action="store_true",
                    help="confirm both strips physically disconnected")
    ap.add_argument("--seconds", type=int, default=8, choices=range(1,11))
    args = ap.parse_args()
    if not args.no_load:
        ap.error("disconnect both strips physically before this gate-only test")
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    if args.duty != 100 and not args.hardware_pwm:
        ap.error('fractional duty requires --hardware-pwm')
    fixture = Fixture.open(args.chip, args.hardware_pwm)
    try:
        print("Both OFF; measuring idle VGS for 3 s", flush=True)
        time.sleep(3)
        fixture.set(A if args.test == "A" else B, args.duty)
        print(f"Channel {args.test} ON for {args.seconds} s; measure both VGS", flush=True)
        time.sleep(args.seconds)
    except KeyboardInterrupt:
        pass
    finally:
        fixture.close()
        print("OFF requested; verify VGS", flush=True)


if __name__ == "__main__":
    main()
