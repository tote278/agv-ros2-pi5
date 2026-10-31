#!/usr/bin/env python3
"""Optional INA219/INA226 battery source with a safe unavailable state.

The Waveshare UPS Module 3S profile follows the vendor INA219 example:
0.1-ohm shunt, 0.1 mA current LSB, 2 mW power LSB, calibration 0x1000.
"""

import argparse

from dataclasses import dataclass
from enum import Enum
import math
import time

import smbus
import yaml


class BatteryState(str, Enum):
    AVAILABLE = 'AVAILABLE'
    UNAVAILABLE = 'UNAVAILABLE'


@dataclass(frozen=True)
class BatteryReading:
    state: BatteryState
    voltage: float | None = None
    percent: float | None = None
    current: float | None = None
    power: float | None = None
    detail: str = ''


class UnavailableBatteryProvider:
    def __init__(self, detail='disabled'):
        self.detail = detail

    def sample(self):
        return BatteryReading(BatteryState.UNAVAILABLE, detail=self.detail)


def _word_be(bus, address, register):
    """Read the big-endian 16-bit register returned swapped by SMBus."""
    value = bus.read_word_data(address, register)
    return ((value & 0xFF) << 8) | ((value >> 8) & 0xFF)


def _write_word_be(bus, address, register, value):
    """Write one INA register MSB first without SMBus word ambiguity."""
    bus.write_i2c_block_data(
        address, register, [(value >> 8) & 0xFF, value & 0xFF]
    )


def _signed_16(value):
    return value - 0x10000 if value & 0x8000 else value


def _optional_positive(config, key):
    value = config.get(key)
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f'{key} must be positive when configured')
    return value


def _parse_address(value):
    if isinstance(value, int) and not isinstance(value, bool):
        address = value
    elif isinstance(value, str) and value.lower() != 'auto':
        address = int(value, 0)
    else:
        return value
    if not 0x03 <= address <= 0x77:
        raise ValueError('battery I2C address must be in 0x03..0x77')
    return address


class InaBatteryProvider:
    INA219_CONFIG = 0x00
    INA219_SHUNT_VOLTAGE = 0x01
    INA219_BUS_VOLTAGE = 0x02
    INA219_POWER = 0x03
    INA219_CURRENT = 0x04
    INA219_CALIBRATION = 0x05

    # Official Waveshare UPS Module 3S / INA219.py, 32 V / 2 A profile.
    WAVESHARE_3S_CONFIG = 0x399F
    WAVESHARE_3S_CALIBRATION = 0x1000
    WAVESHARE_3S_SHUNT_OHMS = 0.1
    WAVESHARE_3S_CURRENT_LSB_A = 0.0001
    WAVESHARE_3S_POWER_LSB_W = 0.002

    INA226_MANUFACTURER_ID = 0x5449
    INA226_DIE_ID_MASK = 0xFFF0
    INA226_DIE_ID = 0x2260

    def __init__(self, config, logger=None, bus_factory=smbus.SMBus):
        self.kind = str(config.get('type', '')).lower()
        if self.kind not in ('ina219', 'ina226'):
            raise ValueError('battery.type must be ina219 or ina226')
        self.bus_number = int(config.get('bus', 1))
        self.address_setting = _parse_address(config.get('address'))
        if self.address_setting is None:
            raise ValueError('battery.address is required when enabled')
        if self.address_setting == 'auto' and self.kind != 'ina226':
            raise ValueError(
                'INA219 cannot be safely auto-detected; configure its address'
            )
        self.cells = config.get('battery_cells')
        self.full_voltage = _optional_positive(
            config, 'battery_full_voltage'
        )
        self.empty_voltage = _optional_positive(
            config, 'battery_empty_voltage'
        )
        if (self.full_voltage is None) != (self.empty_voltage is None):
            raise ValueError(
                'battery_full_voltage and battery_empty_voltage must be set together'
            )
        if (self.full_voltage is not None and
                self.full_voltage <= self.empty_voltage):
            raise ValueError('battery_full_voltage must exceed empty voltage')
        self.shunt_ohms = _optional_positive(
            config, 'shunt_resistance_ohms'
        )
        self.calibration_profile = str(
            config.get('ina219_calibration_profile', 'none')
        ).lower()
        if self.calibration_profile not in ('none', 'waveshare_ups_3s'):
            raise ValueError(
                'ina219_calibration_profile must be none or waveshare_ups_3s'
            )
        if self.kind != 'ina219' and self.calibration_profile != 'none':
            raise ValueError('INA219 calibration profile used with non-INA219 sensor')
        if self.calibration_profile == 'waveshare_ups_3s':
            if (self.shunt_ohms is not None and
                    not math.isclose(
                        self.shunt_ohms,
                        self.WAVESHARE_3S_SHUNT_OHMS,
                        rel_tol=0.0,
                        abs_tol=1e-9,
                    )):
                raise ValueError(
                    'waveshare_ups_3s profile requires a 0.1-ohm shunt'
                )
            self.shunt_ohms = self.WAVESHARE_3S_SHUNT_OHMS
        self.plausible_min_voltage = float(
            config.get('plausible_min_voltage', 0.1)
        )
        self.plausible_max_voltage = float(
            config.get('plausible_max_voltage', 60.0)
        )
        if (not math.isfinite(self.plausible_min_voltage) or
                not math.isfinite(self.plausible_max_voltage) or
                self.plausible_min_voltage <= 0.0 or
                self.plausible_max_voltage <= self.plausible_min_voltage):
            raise ValueError('invalid plausible battery-voltage interval')
        self.alpha = float(config.get('smoothing_alpha', 0.2))
        if not 0.0 < self.alpha <= 1.0:
            raise ValueError('smoothing_alpha must be in (0, 1]')
        self.retry_seconds = float(config.get('retry_seconds', 10.0))
        if self.retry_seconds <= 0.0:
            raise ValueError('retry_seconds must be positive')
        self.logger = logger
        self.bus_factory = bus_factory
        self.bus = None
        self.address = None
        self.next_retry = 0.0
        self.smoothed_voltage = None

    def _log_warning(self, text):
        if self.logger is not None:
            self.logger.warning(text)

    def _close(self):
        if self.bus is not None:
            try:
                self.bus.close()
            except (AttributeError, OSError):
                pass
        self.bus = None
        self.address = None

    def _is_ina226(self, address):
        manufacturer = _word_be(self.bus, address, 0xFE)
        die_id = _word_be(self.bus, address, 0xFF)
        return (
            manufacturer == self.INA226_MANUFACTURER_ID and
            die_id & self.INA226_DIE_ID_MASK == self.INA226_DIE_ID
        )

    def _open(self):
        self.bus = self.bus_factory(self.bus_number)
        if self.address_setting == 'auto':
            matches = []
            for address in range(0x40, 0x50):
                try:
                    if self._is_ina226(address):
                        matches.append(address)
                except OSError:
                    continue
            if len(matches) != 1:
                raise OSError(
                    f'INA226 auto-detect found {len(matches)} verified devices'
                )
            self.address = matches[0]
        else:
            self.address = self.address_setting
            if self.kind == 'ina226' and not self._is_ina226(self.address):
                raise OSError(
                    f'no verified INA226 at 0x{self.address:02X}'
                )
        if self.kind == 'ina219':
            # A readable bus-voltage register proves that the configured I2C
            # address responds. INA219 has no chip-ID register.
            _word_be(self.bus, self.address, self.INA219_BUS_VOLTAGE)
            if self.calibration_profile == 'waveshare_ups_3s':
                self._configure_waveshare_3s()

    def _configure_waveshare_3s(self):
        _write_word_be(
            self.bus,
            self.address,
            self.INA219_CALIBRATION,
            self.WAVESHARE_3S_CALIBRATION,
        )
        _write_word_be(
            self.bus,
            self.address,
            self.INA219_CONFIG,
            self.WAVESHARE_3S_CONFIG,
        )

    def _read_voltage_and_current(self):
        if self.kind == 'ina219':
            if self.calibration_profile == 'waveshare_ups_3s':
                calibration = _word_be(
                    self.bus, self.address, self.INA219_CALIBRATION
                )
                if calibration != self.WAVESHARE_3S_CALIBRATION:
                    self._configure_waveshare_3s()
            bus_raw = _word_be(
                self.bus, self.address, self.INA219_BUS_VOLTAGE
            )
            voltage = (bus_raw >> 3) * 0.004
            shunt_voltage = (
                _signed_16(_word_be(
                    self.bus, self.address, self.INA219_SHUNT_VOLTAGE
                )) * 10e-6
            )
            if self.calibration_profile == 'waveshare_ups_3s':
                current = _signed_16(_word_be(
                    self.bus, self.address, self.INA219_CURRENT
                )) * self.WAVESHARE_3S_CURRENT_LSB_A
                power = _signed_16(_word_be(
                    self.bus, self.address, self.INA219_POWER
                )) * self.WAVESHARE_3S_POWER_LSB_W
            else:
                current = (
                    shunt_voltage / self.shunt_ohms
                    if self.shunt_ohms is not None else None
                )
                power = None
        else:
            voltage = _word_be(self.bus, self.address, 0x02) * 0.00125
            shunt_voltage = (
                _signed_16(_word_be(self.bus, self.address, 0x01)) * 2.5e-6
            )
            current = (
                shunt_voltage / self.shunt_ohms
                if self.shunt_ohms is not None else None
            )
            power = None
        if (not math.isfinite(voltage) or
                not self.plausible_min_voltage <= voltage <= self.plausible_max_voltage):
            raise OSError(f'invalid battery voltage {voltage!r}')
        if current is not None and (not math.isfinite(current) or abs(current) > 4.0):
            current = None
            power = None
        if power is not None and (not math.isfinite(power) or abs(power) > 60.0):
            power = None
        return voltage, current, power

    def sample(self):
        now = time.monotonic()
        if self.bus is None and now < self.next_retry:
            return BatteryReading(
                BatteryState.UNAVAILABLE, detail='sensor retry pending'
            )
        try:
            if self.bus is None:
                self._open()
            voltage, current, power = self._read_voltage_and_current()
            if self.smoothed_voltage is None:
                self.smoothed_voltage = voltage
            else:
                self.smoothed_voltage += self.alpha * (
                    voltage - self.smoothed_voltage
                )
            percent = None
            if self.full_voltage is not None:
                percent = 100.0 * (
                    self.smoothed_voltage - self.empty_voltage
                ) / (self.full_voltage - self.empty_voltage)
                percent = max(0.0, min(100.0, percent))
            return BatteryReading(
                BatteryState.AVAILABLE,
                voltage=self.smoothed_voltage,
                percent=percent,
                current=current,
                power=power,
                detail=f'{self.kind.upper()} bus={self.bus_number} '
                       f'address=0x{self.address:02X}',
            )
        except (OSError, ValueError) as error:
            self._close()
            self.next_retry = now + self.retry_seconds
            self._log_warning(
                f'Battery sensor unavailable ({error}); '
                f'retry in {self.retry_seconds:g} s'
            )
            return BatteryReading(
                BatteryState.UNAVAILABLE, detail=str(error)
            )


def load_battery_provider(path, logger=None):
    try:
        with open(path, encoding='utf-8') as stream:
            document = yaml.safe_load(stream) or {}
        config = document.get('battery', {})
        if not bool(config.get('enabled', False)):
            return UnavailableBatteryProvider('disabled by configuration')
        return InaBatteryProvider(config, logger=logger)
    except (OSError, TypeError, ValueError, yaml.YAMLError) as error:
        if logger is not None:
            logger.warning(f'Battery configuration unavailable: {error}')
        return UnavailableBatteryProvider(f'configuration error: {error}')


def _diagnostic_registers(provider):
    if provider.kind != 'ina219' or provider.bus is None:
        return {}
    names = (
        ('config', provider.INA219_CONFIG),
        ('shunt', provider.INA219_SHUNT_VOLTAGE),
        ('bus', provider.INA219_BUS_VOLTAGE),
        ('power', provider.INA219_POWER),
        ('current', provider.INA219_CURRENT),
        ('calibration', provider.INA219_CALIBRATION),
    )
    return {
        name: _word_be(provider.bus, provider.address, register)
        for name, register in names
    }


def diagnostic_main():
    parser = argparse.ArgumentParser(
        description='Read one real INA219/INA226 battery sample safely.'
    )
    parser.add_argument('--bus', type=int, default=1)
    parser.add_argument('--address', type=lambda value: int(value, 0), required=True)
    parser.add_argument('--type', choices=('ina219', 'ina226'), default='ina219')
    parser.add_argument('--once', action='store_true', help='read one sample (default)')
    args = parser.parse_args()
    config = {
        'type': args.type,
        'bus': args.bus,
        'address': args.address,
        'battery_cells': 3,
        'battery_full_voltage': 12.6,
        'battery_empty_voltage': 9.0,
        'smoothing_alpha': 0.15,
        'retry_seconds': 1.0,
        'plausible_min_voltage': 8.0,
        'plausible_max_voltage': 13.2,
    }
    if args.type == 'ina219':
        config['ina219_calibration_profile'] = 'waveshare_ups_3s'
        config['shunt_resistance_ohms'] = 0.1
    provider = InaBatteryProvider(config)
    reading = provider.sample()
    print(f'sensor={args.type.upper()}')
    print(f'bus={args.bus}')
    print(f'address=0x{args.address:02X}')
    for name, value in _diagnostic_registers(provider).items():
        print(f'raw_{name}=0x{value:04X}')
    if reading.state is not BatteryState.AVAILABLE:
        print(f'state={reading.state.value}')
        print(f'error={reading.detail}')
        raise SystemExit(1)
    print(f'voltage={reading.voltage:.3f} V')
    print(
        f'percentage={reading.percent:.1f} %'
        if reading.percent is not None else 'percentage=N/A'
    )
    print(
        f'current={reading.current:.3f} A'
        if reading.current is not None else 'current=N/A'
    )
    print(
        f'power={reading.power:.3f} W'
        if reading.power is not None else 'power=N/A'
    )


if __name__ == '__main__':
    diagnostic_main()
