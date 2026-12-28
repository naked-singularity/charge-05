"""ADS1015 read-only measurement client; opt-in, never used by control loop.

Linux i2c-dev I2C_SLAVE ioctl. Requires a correctly powered 3.3V ADS1015.
Each conversion is polled until OS bit indicates ready; time is host monotonic.
"""
import fcntl
import os
import struct
import time

I2C_SLAVE = 0x0703
CONFIG = 0x01
CONVERSION = 0x00


class ADS1015:
    def __init__(self, path='/dev/i2c-0', address=0x48):
        if path != '/dev/i2c-0' or not 0x48 <= address <= 0x4b:
            raise ValueError('invalid ADS1015 bus or address')
        self.path, self.address, self.fd = path, address, None

    def open(self):
        fd = os.open(self.path, os.O_RDWR | os.O_CLOEXEC)
        try:
            fcntl.ioctl(fd, I2C_SLAVE, self.address)
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd
        return self

    def _register(self, index):
        os.write(self.fd, bytes([index]))
        raw = os.read(self.fd, 2)
        if len(raw) != 2:
            raise OSError('short I2C read')
        return struct.unpack('>H', raw)[0]

    def sample(self, channel, timeout=0.05):
        if self.fd is None:
            raise RuntimeError('not open')
        if not 0 <= channel <= 3:
            raise ValueError('invalid channel')
        # OS=1 single-shot, MUX=100+channel, PGA=+/-2.048V,
        # MODE=1, DR=3300SPS, comparator disabled.
        config = 0x8000 | ((4 + channel) << 12) | 0x0400 | 0x0100 | 0x00e0 | 0x0003
        os.write(self.fd, struct.pack('>BH', CONFIG, config))
        start = time.monotonic()
        while not (self._register(CONFIG) & 0x8000):
            if time.monotonic() - start > timeout:
                raise TimeoutError('ADS1015 conversion timed out')
            time.sleep(0.0002)
        raw = self._register(CONVERSION) >> 4
        if raw & 0x800:
            raw -= 4096
        return time.monotonic_ns(), raw, raw * 0.001

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *_):
        self.close()
