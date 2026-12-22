"""Domain exceptions for the water network monitoring twin."""


class WaterTwinError(Exception):
    """Base exception for expected application errors."""


class ConfigurationError(WaterTwinError, ValueError):
    """Raised when a network or telemetry document is invalid."""


class TelemetryError(WaterTwinError, ValueError):
    """Raised when telemetry cannot be safely interpreted."""
