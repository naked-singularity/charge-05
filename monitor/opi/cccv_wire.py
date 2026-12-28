"""Experimental CCCV observer wire codec. No live transmission is authorized here."""

CV_COMMAND = 0xA5
CC_COMMAND = 0xA6
CV_MIN_MV, CV_MAX_MV = 10000, 14200
CC_MIN_MA, CC_MAX_MA = 0, 5000
PWM_PERIOD = 4096
CC_DUTY_ZERO, CC_DUTY_SPAN = 380, 1715


def crc8(data):
    """CRC-8 poly 0x07, init 0, no reflection; matches AVR observer."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return crc


def command_packet(kind, value):
    """Build an offline packet; never write to UART from this function."""
    if kind == 'cv':
        command, minimum, maximum = CV_COMMAND, CV_MIN_MV, CV_MAX_MV
    elif kind == 'cc':
        command, minimum, maximum = CC_COMMAND, CC_MIN_MA, CC_MAX_MA
    else:
        raise ValueError('unsupported CCCV command')
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('invalid CCCV setpoint')
    payload = bytes((command, value >> 8, value & 255))
    return payload + bytes((crc8(payload),))


def cc_duty_counts(ma):
    """Mirror experimental AVR nominal integer mapping; not a calibration."""
    if type(ma) is not int or not CC_MIN_MA <= ma <= CC_MAX_MA:
        raise ValueError('invalid current')
    return CC_DUTY_ZERO + (ma * CC_DUTY_SPAN + 2500) // 5000
