"""Explicit opt-in Linux UART2 reader for the independent diagnostic MCU.

This module does not change pinmux, start a service or touch UART3.
Requires an already configured UART2 overlay and a 3.3V-safe physical link.
"""
import os
import select
import termios

from .independent_diag_wire import Decoder


class DiagnosticUART:
    def __init__(self, path='/dev/ttyS2', baud=1000000):
        if path != '/dev/ttyS2':
            raise ValueError('diagnostic port must be /dev/ttyS2')
        if baud not in (1000000, 2000000):
            raise ValueError('unsupported baud')
        self.path = path
        self.baud = baud
        self.fd = None
        self.original = None
        self.decoder = Decoder()

    def open(self):
        if self.fd is not None:
            raise RuntimeError('already open')
        fd = os.open(self.path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            original = termios.tcgetattr(fd)
            attrs = termios.tcgetattr(fd)
            attrs[0] = 0
            attrs[1] = 0
            attrs[2] = (attrs[2] & ~(termios.CSIZE | termios.PARENB | termios.CSTOPB)) | termios.CS8 | termios.CLOCAL | termios.CREAD
            attrs[3] = 0
            attrs[6][termios.VMIN] = 0
            attrs[6][termios.VTIME] = 0
            speed = getattr(termios, 'B' + str(self.baud))
            attrs[4] = speed
            attrs[5] = speed
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except BaseException:
            os.close(fd)
            raise
        self.fd, self.original = fd, original
        return self

    def read(self, timeout=0.1):
        if self.fd is None:
            raise RuntimeError('not open')
        if not select.select([self.fd], [], [], timeout)[0]:
            return []
        try:
            return self.decoder.feed(os.read(self.fd, 65536))
        except BlockingIOError:
            return []

    def close(self):
        if self.fd is not None:
            try:
                termios.tcsetattr(self.fd, termios.TCSANOW, self.original)
            finally:
                os.close(self.fd)
                self.fd = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *_):
        self.close()
