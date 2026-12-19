"""Explicit F9 agent-to-Experiment v1 names. All samples already use the declared unit."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType


@dataclass(frozen=True)
class Parameter:
    canonical: str
    unit: str
    aliases: tuple[str, ...]


PARAMETERS = (
    Parameter(
        "speedKmh",
        "km/h",
        (
            "speed_kmh",
            "vehicle_speed_kmh",
            "vehicle_speed_kmph",
            "Vehicle Speed (km/h)",
        ),
    ),
    Parameter(
        "initialSpeedKmh",
        "km/h",
        (
            "initial_speed_kmh",
            "initial_speed_km_h",
            "initial_speed [km/h]",
            "Initial Speed (km/h)",
        ),
    ),
    Parameter("targetSpeedKmh", "km/h", ("target_speed_kmh", "target_speed (km/h)")),
    Parameter(
        "leadVehicleSpeedKmh",
        "km/h",
        (
            "lead_vehicle_speed_kmh",
            "Lead_Vehicle_Speed_kmh",
            "Lead_Vehicle_Speed (km/h)",
        ),
    ),
    Parameter(
        "approachSpeedKmh",
        "km/h",
        (
            "approach_speed_kmh",
            "approach_speed (km/h)",
            "approach_speed [km/h]",
        ),
    ),
    Parameter(
        "friction",
        "dimensionless",
        (
            "friction_coefficient",
            "road_friction_coefficient",
            "Road friction coefficient (mu)",
            "Road Friction Coefficient (mu)",
            "Road Surface Friction Coefficient (mu)",
        ),
    ),
    Parameter(
        "followingDistanceMeters", "m", ("following_distance_m", "following_distance_meters")
    ),
    Parameter(
        "targetFollowingDistanceMeters",
        "m",
        (
            "target_following_distance_m",
            "Following_Distance_Target_m",
            "Target_Following_Distance (m)",
        ),
    ),
    Parameter(
        "visibilityMeters",
        "m",
        (
            "visibility_m",
            "visibility_distance_m",
            "visibility_distance_meters",
            "Visibility Distance (m)",
            "Visibility Distance [m]",
        ),
    ),
    Parameter(
        "obstacleDistanceMeters",
        "m",
        (
            "obstacle_distance_m",
            "obstacle_distance_meters",
            "Obstacle Distance (m)",
        ),
    ),
    Parameter("lateralWindSpeedMps", "m/s", ("lateral_wind_speed_mps", "lateral_wind_speed_m_s")),
    Parameter(
        "lidarPointCloudNoiseStdDevMeters",
        "m",
        (
            "lidar_point_cloud_noise_std_dev_m",
            "Lidar_point_cloud_noise_std_dev (m)",
        ),
    ),
)


def _index(parameters: Sequence[Parameter]) -> dict[str, Parameter]:
    aliases: dict[str, Parameter] = {}
    names: set[str] = set()
    for parameter in parameters:
        if parameter.canonical in names:
            raise ValueError(f"Repeated canonical identifier: {parameter.canonical}")
        names.add(parameter.canonical)
        for alias in parameter.aliases:
            if alias in aliases:
                raise ValueError(f"Ambiguous registry alias: {alias}")
            aliases[alias] = parameter
    return aliases


BY_ALIAS = MappingProxyType(_index(PARAMETERS))


class MappingError(ValueError):
    """Public messages contain only trusted registry names, never raw agent text."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def map_parameters(ranges: dict[str, list[float]]) -> dict[str, list[float]]:
    """Map one scenario atomically, preserving sample order and multiplicity."""
    if not isinstance(ranges, dict) or not ranges:
        raise MappingError("invalid_parameter_range", "Provide at least one parameter sample list.")
    mapped: dict[str, list[float]] = {}
    for alias, values in ranges.items():
        parameter = BY_ALIAS.get(alias)
        if parameter is None:
            raise MappingError(
                "unsupported_parameter",
                "Unknown or ambiguous parameter. Use a registered name with explicit units.",
            )
        name = parameter.canonical
        if name in mapped:
            raise MappingError(
                "duplicate_parameter", f"Multiple inputs map to {name}. Use one alias."
            )
        if not isinstance(values, list) or not values:
            raise MappingError(
                "invalid_parameter_range", f"{name} requires a nonempty sample list."
            )
        for value in values:
            if (
                type(value) not in (int, float)
                or abs(value) > 2**53 - 1
                or not isfinite(value)
                or value < 0
            ):
                raise MappingError(
                    "invalid_parameter_range",
                    f"{name} requires finite {parameter.unit} samples from 0 through {2**53 - 1}.",
                )
        mapped[name] = values.copy()
    return mapped
