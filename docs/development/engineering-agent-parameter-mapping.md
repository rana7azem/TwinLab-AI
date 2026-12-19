# F9 Engineering Agent parameter mapping

The F9 preview for either planner maps each scenario's agent `parameter_ranges` into
Experiment v1 `specification.scenarios[].parameterDefinition`. The registry in
`backend/app/modules/agents/engineering_agent/parameter_mapping.py` defines local naming
conventions for agent proposals. Experiment v1 itself allows other parameter names.
Manual drafts and existing proposal snapshots do not pass through this registry.
Acceptance uses the reviewed snapshot without planning or mapping again.

## Supported discrete samples

The F9 Gemini tool requests the first alias for each quantity or the explicit rejection marker `unsupported_constraint`. The F9 adapter also resolves exact canonical identifiers before duplicate detection. The historical research planner retains its original schema.

Use an exact, case-sensitive input alias in the stated unit. The table includes
spellings observed in saved research drafts under `backend/benchmarks/results/`.
No unit conversions, fuzzy matching or unit inference from objective text occur.

| Output identifier | Unit | Accepted agent aliases |
| --- | --- | --- |
| `speedKmh` | km/h | `speed_kmh`, `vehicle_speed_kmh`, `vehicle_speed_kmph`, `Vehicle Speed (km/h)` |
| `initialSpeedKmh` | km/h | `initial_speed_kmh`, `initial_speed_km_h`, `initial_speed [km/h]`, `Initial Speed (km/h)` |
| `targetSpeedKmh` | km/h | `target_speed_kmh`, `target_speed (km/h)` |
| `leadVehicleSpeedKmh` | km/h | `lead_vehicle_speed_kmh`, `Lead_Vehicle_Speed_kmh`, `Lead_Vehicle_Speed (km/h)` |
| `approachSpeedKmh` | km/h | `approach_speed_kmh`, `approach_speed (km/h)`, `approach_speed [km/h]` |
| `friction` | dimensionless | `friction_coefficient`, `road_friction_coefficient`, `Road friction coefficient (mu)`, `Road Friction Coefficient (mu)`, `Road Surface Friction Coefficient (mu)` |
| `followingDistanceMeters` | m | `following_distance_m`, `following_distance_meters` |
| `targetFollowingDistanceMeters` | m | `target_following_distance_m`, `Following_Distance_Target_m`, `Target_Following_Distance (m)` |
| `visibilityMeters` | m | `visibility_m`, `visibility_distance_m`, `visibility_distance_meters`, `Visibility Distance (m)`, `Visibility Distance [m]` |
| `obstacleDistanceMeters` | m | `obstacle_distance_m`, `obstacle_distance_meters`, `Obstacle Distance (m)` |
| `lateralWindSpeedMps` | m/s | `lateral_wind_speed_mps`, `lateral_wind_speed_m_s` |
| `lidarPointCloudNoiseStdDevMeters` | m | `lidar_point_cloud_noise_std_dev_m`, `Lidar_point_cloud_noise_std_dev (m)` |

Initial, target, lead-vehicle and approach speeds describe different quantities.
Following distance and target following distance can coexist. Lateral wind speed is
an unsigned magnitude. The LiDAR entry describes point-cloud noise standard deviation
in metres. Generic sensor noise, normalized noise levels, signed wind components,
bare speed and unspecified distance units have no mapping.

## Validation and review

* Each scenario needs at least one parameter. Supply a nonempty list of finite,
  nonnegative numbers per alias. Booleans, strings and min/max objects fail.
  The upper bound of `2^53 - 1` protects integer precision in browser numeric fields.
* The mapper copies samples in input order, including repeats. It never infers
  steps, expands a grid or replaces the proposed run count with a product.
  For example, `following_distance_m: [20, 10, 10]` becomes
  `followingDistanceMeters: [20, 10, 10]` even with a seven-run budget.
* A repeated alias in the registry fails at initialization. Two aliases for the
  same output in one scenario reject the whole proposal, even with equal samples.
  Separate scenarios may share identifiers.
* Preview returns HTTP 422 for an unknown or ambiguous alias (`unsupported_parameter`),
  duplicate output (`duplicate_parameter`) or malformed samples (`invalid_parameter_range`).
  Upstream agent validation can also reject a plan before mapping.
* Structural checks do not establish physical feasibility, sensor models, simulator
  support or safety. Friction has no assumed physical ceiling of one. An engineer
  must confirm applicability, units, constraints and execution support before use.
  Adding a mapping does not change the deterministic templates or enable Gemini.
