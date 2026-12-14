#!/usr/bin/env python3
"""Exclusive H3 GPIO fixture, default off; no implicit activation or PWM."""
import argparse
import signal
import time

OFF, A, B, BOTH = 0, 1, 2, 3
PINS = (7, 8, 9)  # H3 PA7/PA8/PA9; physical 29/31/33


class Fixture:
    def __init__(self, write, release=lambda: None):
        self.write, self.release = write, release
        self.mask = OFF
        self.failed = False
        self.closed = False

    def set(self, mask):
        if self.failed or self.closed:
            raise RuntimeError("fixture unavailable")
        if type(mask) is not int or mask not in (OFF, A, B, BOTH):
            raise ValueError("invalid fixture mask")
        if mask == self.mask:
            return
        try:
            # Disable first, set directions, enable last; never enable on an
            # intermediate mask. Gate-source pulldowns discharge the MOSFETs.
            self.write(0, 0, 0)
            if mask:
                self.write(int(bool(mask & A)), int(bool(mask & B)), 0)
                self.write(int(bool(mask & A)), int(bool(mask & B)), 1)
            self.mask = mask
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
            try:
                self.release()
            except (OSError, RuntimeError):
                self.failed = True
            finally:
                self.mask = OFF

    @classmethod
    def open(cls, path):
        # Explicit device selected by operator after gpioinfo; refuse wrong
        # controller, never guess gpiochip enumeration or use sysfs export.
        import gpiod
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
            return cls(write, req.release)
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
        return cls(lambda a,b,en: lines.set_values([a,b,en]), release)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chip", required=True)
    ap.add_argument("--test", choices=("A","B"), required=True)
    ap.add_argument("--no-load", action="store_true",
                    help="confirm both strips physically disconnected")
    ap.add_argument("--seconds", type=int, default=8, choices=range(1,11))
    args = ap.parse_args()
    if not args.no_load:
        ap.error("disconnect both strips physically before this gate-only test")
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    fixture = Fixture.open(args.chip)
    try:
        print("Both OFF; measuring idle VGS for 3 s", flush=True)
        time.sleep(3)
        fixture.set(A if args.test == "A" else B)
        print(f"Channel {args.test} ON for {args.seconds} s; measure both VGS", flush=True)
        time.sleep(args.seconds)
    except KeyboardInterrupt:
        pass
    finally:
        fixture.close()
        print("OFF requested; verify VGS", flush=True)


if __name__ == "__main__":
    main()
