"""Independent diagnostic UART v1 and 14-slot v2 cycle decoder."""
from dataclasses import dataclass
import struct

SYNC = b"\xa5\x5a"
HEADER = struct.Struct("<BBHIHB")
MAX_COUNT = 32
CYCLE_MUX = (4,5,4,5,4,5,4,5,4,5,6,7,1,2)  # legacy v2
CYCLE_MUX_V3 = (4,4,4,4,4,4,4,4,4,4,6,7,1,2)  # ACS stays on DUT MCU
CYCLE_HEADER = struct.Struct("<BHIH")


def crc16(data):
    crc = 0xffff
    for value in data:
        crc ^= value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xffff
    return crc


@dataclass(frozen=True)
class Frame:
    channel: int
    sequence: int
    tick: int
    period: int
    samples: tuple


@dataclass(frozen=True)
class Cycle:
    sequence: int
    tick: int
    dropped: int
    samples: tuple


class Decoder:
    def __init__(self):
        self.buffer = bytearray()
        self.crc_errors = 0
        self.invalid = 0
        self.gaps = 0
        self.last_sequence = None
        self.last_end_tick = {}
        self.sample_gaps = 0
        self.tick_discontinuities = 0

    def feed(self, chunk):
        self.buffer.extend(chunk)
        output = []
        while True:
            pos = self.buffer.find(SYNC)
            if pos < 0:
                self.buffer[:] = self.buffer[-1:] if self.buffer.endswith(b"\xa5") else b""
                break
            del self.buffer[:pos]
            if len(self.buffer) < 3:
                break
            if self.buffer[2] in (2, 3):
                cycle_mux = CYCLE_MUX_V3 if self.buffer[2] == 3 else CYCLE_MUX
                length = 2 + CYCLE_HEADER.size + 2 * len(cycle_mux) + 2
                if len(self.buffer) < length:
                    break
                version, seq, tick, dropped = CYCLE_HEADER.unpack_from(self.buffer, 2)
                body = bytes(self.buffer[2:length-2])
                received, = struct.unpack_from('<H', self.buffer, length-2)
                if crc16(body) != received:
                    self.crc_errors += 1
                    del self.buffer[0]
                    continue
                values = struct.unpack_from('<'+'H'*len(cycle_mux), self.buffer, 2+CYCLE_HEADER.size)
                if any(value > 1023 for value in values):
                    self.invalid += 1
                    del self.buffer[:length]
                    continue
                if self.last_sequence is not None:
                    self.gaps += (seq - self.last_sequence - 1) & 0xffff
                self.last_sequence = seq
                output.append(Cycle(seq, tick, dropped, tuple(zip(cycle_mux, values))))
                del self.buffer[:length]
                continue
            if len(self.buffer) < 2 + HEADER.size:
                break
            version, channel, seq, tick, period, count = HEADER.unpack_from(self.buffer, 2)
            if version != 1 or not 1 <= count <= MAX_COUNT or period == 0:
                self.invalid += 1
                del self.buffer[0]
                continue
            length = 2 + HEADER.size + 2 * count + 2
            if len(self.buffer) < length:
                break
            body = bytes(self.buffer[2:length - 2])
            received, = struct.unpack_from('<H', self.buffer, length - 2)
            if crc16(body) != received:
                self.crc_errors += 1
                del self.buffer[0]
                continue
            values = struct.unpack_from('<' + 'H' * count, self.buffer, 2 + HEADER.size)
            if any(value > 1023 for value in values):
                self.invalid += 1
                del self.buffer[:length]
                continue
            if self.last_sequence is not None:
                self.gaps += (seq - self.last_sequence - 1) & 0xffff
            self.last_sequence = seq
            if channel in self.last_end_tick:
                delta = (tick - self.last_end_tick[channel]) & 0xffffffff
                if delta != period:
                    self.tick_discontinuities += 1
                    if delta > period and delta % period == 0 and delta < 0x80000000:
                        self.sample_gaps += delta // period - 1
            self.last_end_tick[channel] = (tick + (count - 1) * period) & 0xffffffff
            output.append(Frame(channel, seq, tick, period, values))
            del self.buffer[:length]
        return output
