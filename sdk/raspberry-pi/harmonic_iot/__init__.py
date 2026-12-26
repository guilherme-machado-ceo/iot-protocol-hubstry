"""
Harmonic IoT Protocol SDK for Raspberry Pi
==========================================

Early software prototype for integrating Raspberry Pi devices with the Harmonic IoT Protocol.

STATUS: INCOMPLETE. This package cannot be imported yet: the ``sensors``,
``communication`` and ``utils`` modules referenced below are not implemented.
No hardware test has been performed.

Copyright (c) 2024-2026 Guilherme Gonçalves Machado
Licensed under the Business Source License 1.1 (see the LICENSE file at the repository root)

Intended usage (not functional yet):
    from harmonic_iot import HarmonicDevice, SensorManager

    device = HarmonicDevice(fundamental_freq=1000)
    device.add_sensor('temperature', 'DS18B20', harmonic_channel=2)
    device.start_communication()
"""

__version__ = "1.0.0"
__author__ = "Guilherme Gonçalves Machado"
__email__ = "guilhermemachado.ceo@hubstry.dev"
__license__ = "BUSL-1.1"

from .device import HarmonicDevice
from .sensors import SensorManager, TemperatureSensor, HumiditySensor, PressureSensor
from .communication import HarmonicProtocol, ChannelManager
from .utils import FFTProcessor, FrequencyAnalyzer

__all__ = [
    'HarmonicDevice',
    'SensorManager',
    'TemperatureSensor',
    'HumiditySensor',
    'PressureSensor',
    'HarmonicProtocol',
    'ChannelManager',
    'FFTProcessor',
    'FrequencyAnalyzer'
]
