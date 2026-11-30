# Changelog

## [2.1.5] - 2026-09-28

### Changed

- OMPE-113008: OMPE-113002: Updated to omni.wrapp.package_explorer-2.4.4 to address CVE-2026-69244 (aiohttp >= 3.14.3) and cryptography==50.0.1

## [2.1.4] - 2026-08-27

### Changed

- Version bump

## [2.1.3] - 2026-08-26

### Added

- OMPE-106733 - Added MCP scenario discovery and listing for nested project layouts.

### Changed

- OMPE-106814 - Routed BEV image and WRAPP package file access through storage abstractions to support GCS-backed content.

### Fixed

- OMPE-106640 - `cip payload add` now reports a missing payload JSON instead of registering a nonexistent file.
- OMPE-106637 - Normalized scenario workspace repository URIs to avoid `/./` path segments.
- OMPE-106795 - Preserved absolute and remote install paths instead of incorrectly joining them to the workspace root.
- OMPE-106808 - Made scenario sublayer handling casing-aware and prevented edits from targeting the wrong layer or creating duplicate sublayer directories.
- OMPE-106838 - Resolved pipeline asset handlers from the runtime adapter so validation and processing no longer depend on UI state.
- OMPE-106729, OMPE-106730, OMPE-106728 - Corrected stale-revision details, saved-stage digests, and mutation receipt evidence.

## [2.1.2] - 2026-08-18

### Changed

- OMPE-106199 - Fix issues flagged by SonarQube.

## [2.1.1] - 2026-08-02

### Added

- OMPE-98840 - `ActorType` capability flags refactored into a declarative `_ActorCaps` dataclass; `ActorKind` enum removed.
- OMPE-98840 - `cip waypoints` CLI warns and clears unsupported capability args (`z`, `roll`, `pitch`, `yaw`, `yaw-lock`) per actor type instead of raising.
- `WaypointUtils.sanitize_prim_name` strips characters invalid in USD prim names; applied automatically by `WaypointRenameCommand`.
- `cip waypoints apply --rename ACTOR WP_REF NEW_NAME` renames a waypoint prim; `WP_REF` accepts a full path, 0-based index, or bare prim name.
- `cip waypoints apply --actor ACTOR [kv=...]` sets the actor prim's own position, rotation, yaw, facing, wait-time, and speed; valid for `human` and `navigation_robot` only.
- `--configure` renamed to `--guides`; `facing=` moved to `--actor` (it is a yaw-direction property, not a guide visual).
- `--add` and `--update` now validate actor capabilities: errors for `z`/`roll`/`pitch` on 2D actors, `auto-yaw=true` on 6-DOF actors, or any op on a non-waypoint prim; warnings for `wait-time`/`speed` on unsupported actor types.

### Fixed

- `update_waypoints_yaw` now correctly subtracts the actor's facing offset when computing auto-yaw for human actors whose waypoints do not support `auto_dir`.
- `_set_rotation_component` on a `TypeOrient` xform op now reads and decomposes the existing quaternion before patching a single axis, preserving the other two rotation components.

## [2.1.0] - 2026-06-25

### Added

- OMPE-93055 - `CreateRenderProductsPrimHandler` for authoring render products from source-stage cameras and graphs.
- OMPE-91216 - Author `LdrColor` RenderVars under Metro camera RenderProducts (parity with AMR sensor AOV authoring).
- OMPE-93059 - `ProcessPayloadPrimHandler` for authoring scenario payload edits to a payload sublayer.
- `PayloadDiscovery` for finding a scenario's payload configs and their per-payload USDs.
- Scenario CLI (`cip scenario` create/duplicate/migrate) now lives in this extension, including `cip scenario migrate` for the multi-payload layout.
- OMPE-70244 - `cip payload` command for creating, editing, validating, deleting, and renaming scenario payload configs from the CLI.
- OMPE-70244 - `cip payload add` subcommand to register a payload into the scenario config; `cip payload create` no longer modifies the scenario stage.
- `cip scenario create` accepts `--add-sublayer` and `--skip-<category>` to customize which sublayer categories are generated.
- Prepare mode shows all payloads in a scenario list with per-payload open, edit, and remove actions, and an Add Payload button.
- OMPE-98840 - `cip waypoints` CLI for headless waypoint authoring on USD stages, with three subcommands:
  - `apply` — flag-based multi-op (`--add`, `--remove`, `--update`, `--configure`, `--reorder`, `--clear`, `--mission-*`); opens the stage once, executes all ops left-to-right, saves once; auto-detects and repairs mission leaks before running ops; `--mission-create` auto-activates the new mission.
  - `repair` — list or fix mission leaks; `--no-fix` lists without saving.
  - `query` — read-only output of actors, missions, and waypoints in one call.
  - Waypoint references accept full USD paths or 0-based integer indices.
  - External waypoints (outside the actor's `Waypoints/` container) warn and skip transform ops; only `wait-time` and `speed` apply.

### Fixed

- OMPE-98840 - Added `omni.cip.waypoints` as an explicit dependency so the extension is loaded before `waypoints_cli` is imported on startup.

### Changed

- OMPE-93059 / OMPE-83781 - `ScenarioAssetHandler` no longer lofts or generates template USD; payload edits go through `ProcessPayloadPrimHandler`. Removed the CIP layer. Source-stage timing metadata (for example `timeCodesPerSecond`) is retained instead of rewritten into lofted templates.
- Support multiple payloads per scenario, referenced as an asset path array on the scenario default prim.
- `cip scenario duplicate` uses the USD API and boundary-aware token replacement to rewrite scenario file contents, handling all USD file types in the folder.
- `WaypointCollisionChecker` deduplicates actor positions across payloads to avoid redundant ray-casts in multi-payload scenarios.
- Removed `StageDurationChecker` from scenario validation rules.
- Bumping to CIP version 2.1.0.

### Fixed

- OMPE-102702 - Ensure `RenderProduct` is typed on the edit target before defining nested `RenderVar`s, so CIP no longer fails on untyped overs when the composed RenderProduct comes from a weaker layer.

## [2.0.18] - 2026-06-15

### Fixed

- OMPE-96702 - Ensure render var compression attributes are applied on Metro cameras.

## [2.0.17] - 2026-06-10

### Fixed

- Improve `PackageDependencyChecker` performance on S3-backed packages by batching independent dependency existence checks with bounded concurrency.

## [2.0.16] - 2026-06-04

### Fixed

- OMPE-96451 - Move test uri handling into class to fix failing ETM tests which don't have access to the test uri toml.
- OMPE-96638 - Download Google Cloud contents to local temp location before running content ingestion pipeline.


## [2.0.15] - 2026-06-03

### Added

- OMPE-91972
  - Add `pick_and_place` robot brain type with `PayloadPickAndPlace`, `PayloadPickAndPlaceMode`, `PayloadPickAndPlacePose`, and `PayloadPickAndPlaceTargetPoses` data classes
  - Add `PayloadSensorSet` data class and `sensorSets` field to `PayloadClientConfig`
  - Update payload schema with `pick_and_place` brain configuration and `sensorSets`

### Changed

- OMPE-91979 - Refactored robot brain construction around a per-type builder registry on `PayloadRobotBrain`, added support for the `pick_and_place` brain, and dropped the empty `omni:simready:robot:waypoints` relationship from the robot asset handler.
- OMPE-91979 - Robot asset handler no longer authors an empty `omni:simready:robot:waypoints` relationship; the waypoints UI creates the relationship on demand.
- OMPE-96261 - `ScenarioAssetHandler` applies `CameraExposurePrimHandler` so scenario cameras get default exposure attributes even when exposure API schemas are already applied.

### Fixed

- OMPE-95483 - Fixed issues around CLI requiring a .wrapp_repo.config and CollectionType.COPY requiring a folder to initialize from.

## [2.0.14] - 2026-05-27

### Fixed

- OMPE-94855 - Disabled `JointStateChecker` for the robot asset handler.

## [2.0.13] - 2026-05-26

### Changed

- OMPE-95185 - Check image path in occupancy YAML file to ensure it is valid.

## [2.0.12] - 2026-05-19

### Changed

- OMPE-94309 - Fixed issue preventing resolving the next version to use, updated to bump minor version.

## [2.0.11] - 2026-05-14

### Added

- OMPE-93833
  - Added Metro prim handlers: `MetroCameraPrimHandler`, `MetroRenderProductPrimHandler`, `MetroRenderVarPrimHandler`
  - Added `RenderProductPrimHandler` that copies render vars under their owning render product and adds a default render var (`LdrColor` for camera-targeted RPs, `GenericModelOutput` for lidar-targeted RPs) when missing.
  - Re-Added `PayloadSensorGrouping.METRO_CALIBRATION` — option to sort metro sensors by calibration.
  - Added `PayloadSensorGrouping.ALL` — collapses every render sensor into a single "Sensors" group regardless of camera type.

### Changed

- OMPE-93833
  - MetroSensor actors no longer have default compression in the payload.
  - MetroSensor actors will, by default, be sorted by `PayloadSensorGrouping.TYPE`.
  - Updated the default MetroSensor compression to H264, gopLength=1 and forceIdrFames=True.
  - Split `MetropolisChecker` into `MetropolisCameraChecker` and `MetropolisRenderProductChecker`.
    - Drop overlapping camera-rel / orderedVars-shape checks now covered by the standard `RenderProductChecker`.
    - Demote handler-repairable issues (resolution, semanticFilter, "must be a child of RP") to warnings.
    - Add a single "must target a valid Metro Camera" check using `is_metro_camera`.
  - Updated `RenderProductChecker`
    - Warns on render vars that aren't children of their targeting RP as warnings and offers a fix.
    - Warns when a RP is missing its expected default render var (`LdrColor` for camera RPs, `GenericModelOutput` for lidar RPs) and offers a fix.
  - Added shared UsdRender helpers in `UsdRenderUtils`

## [2.0.10] - 2026-05-15

### Changed

- Bumped version to fix publish

## [2.0.9] - 2026-05-11

### Added

- OMPE-91875 - `PayloadValidator` warns when an `RGB_CAMERA` sensor has no AOVs and offers a `PayloadFix` to append `LdrColor`.

### Changed

- OMPE-93318 - Fix crash and optimize `PackageDependencyChecker` by using CheckDependencies instead of CheckStage

### Fixed

- OMPE-93285 - Skip deactivated prims in `can_handle` for `AddBehaviorCollisionPrimHandler` and `ApplyIsaacRobotSchemaPrimHandler`
- Disable `DanglingRelationshipPrimHandler` and `ApplyIsaacRobotSchemaPrimHandler` from mega handlers.
- OMPE-93304 - `ScenarioAssetHandler` now reads cameras, render products, and render vars from the source stage (where wrapp-packaged content is composed) instead of the asset stage. Fixes missing AOVs, dangling render var relationships, empty metro `rtspPath` maps, and unresolved camera→render-product rewrites on packaged scenario inputs.

## [2.0.8] - 2026-05-08

### Changed

- OMPE-93053 - Demoted `Usd:Physics` validator failures to warnings in `human`, `prop`, and `robot` asset handlers

### Added

- OMPE-93056 - Added `RenderVarPrimHandler` that authors compression on `UsdRender.Var` prims based on `sourceName`. Registered in `RobotAssetHandler` and `ScenarioAssetHandler`.


## [2.0.7] - 2026-05-06

### Changed

- OMPE-92391 - Prim handler refactor
  - Reorganized all six asset handlers (`assembly`, `environment`, `human`, `prop`, `robot`, `scenario`) onto the new core prim handler model with string-name validator profiles.
  - `prop_asset_handler` drops its own `Collision`/`RigidBody` registrations (now handled by `PhysicsComplexityVariantPrimHandler`).
  - `robot_asset_handler`: five sensor-attribute handlers converted to `BasePrimHandler` + `async process`; `AuthorIMUSensorAttributes.can_handle` keys on `IsaacImuSensor` type; `CreateRenderProductsPrimHandler` caches lookups during `can_handle`.
  - `human_asset_handler` extracts `ApplyDigitalHumanAPI`, `DeleteBlendShapes`, `AddWaypointsRel`, and `AddAnimationPose` prim handlers from private methods.
  - Added Mega prim handlers `AddBehaviorCollision` (skeleton body collider + avoidance trigger), `ApplyIsaacRobotSchema` (workaround for `isaacsim.robot.schema` 5.1.2 missing auto-population), `OmniSensorAPI` (camera tickRate).
  - Validation reorg: render-product checkers moved `Mega:RenderProduct` → `Mega:Sensors`; `RelativePathChecker` moved `Mega:AtomicAsset` → `Mega:Assembly`; several rules switched to disabled-by-default; removed empty stubs `DuplicatePrototypeChecker` / `UpstreamPayloadChecker`.
  - `StageDurationChecker` auto-fix now scoped to the root layer (`at=[stage.GetRootLayer()]`).
- OMPE-92773 - Move testing uri strings to toml not delivered part of ext or package
- Updated kit to 110.1.1+production to line up with IsaacSim 6, added isaacsim.robot.schema

## [2.0.6] - 2026-05-02

### Changed

- OMPE-91972 - Remove sorting of Metropolis cameras by calibration file; group render products directly by type/frequency/FOV/direction or per-sensor name
- OMPE-91972 - Replace `MegaIsaacSensorSchema.MegaIsaacImuSensor` with `IsaacImuSensor` string type check

## [2.0.5] - 2026-04-29

### Changed

- OMPE-91563 - Update to kit 110.1.0+feature for public release

## [2.0.4] - 2026-04-23

### Changed

- OMPE-90410 - Update omni.mega.schema to use new Mega prefixes.
- OMPE-90399
  - Adds StageDurationChecker to validate that the stage duration is sufficient to cover a payload time
  - Adds MetropolisIsaacSimChecker to validate that all Metropolis cameras have a OmniGraph
  - Moves the Metropolis checkers to a separate file
  - Adds IsaacROSClockChecker to validate that a ROS Clock OmniGraph exists in a Scenario
  - Moves scenario payload rules into omni.cip.mega.validation
  - Updates AssetPathAttributeChecker to allow arrays, if specified
  - Updates OccupancyMapChecker to use arrays
  - Fixes a bug in PackageVersionChecker
  - Update PhysicsSceneChecker to require only one PhysicsScene per scenario
- OMPE-90646 - Update MdlMissingPathChecker to only warn if a texture path is unresolved in the MDL file but overridden on the stage

## [2.0.3] - 2026-04-22

### Changed

- OMPE-90410 - Remove isaacsim.robot.schema, to restore correct functionality.

## [2.0.2] - 2026-04-21

### Changed

- OMPE-90410 - Remove Isaac Schemas from omni.mega.schema in favor of isaacsim.robot.schema. Remove indirect ujitso dependencies.

## [2.0.1] - 2026-04-15

### Changed
- OMPE-90119 - Fixed a Python error when publishing a scenario with `VSS Actuation Bridge` actor.
- OMPE-89197 - Use wrapp.mirror during publishing to keep wrapp dependencies

## [2.0.0] - 2025-11-04

### Changed

- Merged `omni.cip.mega.asset_validator` into this extension: Mega Asset Validator rules now live in the Python package `omni.cip.mega.validation` (standalone extension removed). Extension dependencies now include `omni.physx.asset_validator` and optional `omni.asset_validator.ui`.
- OMPE-83845 - Force Semantic AOV to use blosc compression
- OMPE-83845 - Setting better default LdrColor compression
- OMPE-76266 - Apply default compression for LdrColor and GenericModelOutput
- OMPE-76266 - Added PayloadSensorGrouping to allow for multiple ways of organizing sensor sets
- OMPE-82611 - Robot, human and prop handlers now collect; Kind and Extent is handled in a prim handler rather than a validator
- OMPE-81863 - RobotAssetHandler will now create necessary attributes for newer sensor schemas
- OMPE-76266 - ScenarioPayload now sorts sensors by type, frequency, field of view and direction (azimuth, zenith).
- OMPE-76266 - ScenarioAssetHandler now enforces SensorSet functionality; RenderVars under RenderProducts, compression attributes on RenderVars
- OMPE-76237 - Updated robot asset handler to handle IsaacSim assets
- OMPE-75617 - Fix malformed scenario payload path on Windows.
- OMPE-74682 - Add physicsComplexity and physicsFidelity to Mega prop asset handler
- OMPE-77285 - Update `omni.wrapp.package_explorer` to 2.2.0.
- OMPE-72351 - Add call to wait for next kit app update to allow thumbnail to generate before creating snapshot, add back Deploy cancel button.
- OMPE-71967 - Change the default vssMaxRetries to 12.
- OMPE-61687 - Update batch to read wrapp packages, update publish to use Workspace config.
- OMPE-72909 - File Picker uses the parent directory of the current value as its initial browsing directory.
- OMPE-72866 - Update PayloadValidator aov failure messages to be clearer.
- OMPE-70240 - Fixes to PayloadValidator API: stricter frequency validation and lidar2dConfig error handling
- OMPE-72550 - Remove `None` (no brain, simulation only) option from MetroSensor Brain table.
- OMPE-72675 - Added helper functions to ScenarioPayload to find file paths
- OMPE-72551 - Decreased default average speed used to calculate mission duration from 0.5 to 0.35
- OMPE-72362 - Use the default duration value when no payload config JSON is provided
- OMPE-72297 - Sync Scenario Global Settings with the stage when there is no Scenario JSON provided
- OMPE-70240 - Fixed issue with brain_mode attribute in schema
- OMPE-70220 - Add ValidationResultsDialog
- OMPE-70240 - Implement PayloadChecker validator and PayloadValidator API
- OMPE-68654 - Read the omni:sensor:tickRate property on USD prims for specifying the Payload Camera/Sensor frequency
- OMPE-70227 - Update waypoint visualization script to support loading from ScenarioPayload
- OMPE-70227/OMPE-67521/OMPE-70432: Add waypoint placement checker and waypoint visualization script
- OMPE-70741 - Fix recursive callback on init UI status
- OMPE-70229 - Add Deployment URI field and warn user on mismatch with deployment settings.
- OMPE-70435 - Added `WaypointCollisionChecker` to validate all waypoints and commands have a collision underneath.
- OMPE-64924 - Support VSS brain and No-Brain for MetroSensorBridge actor.
- OMPE-70642 - Default scenario min duration time to 30 seconds
- OMPE-70241 - Reorganize ui into 3 tabs: prepare, validate, process. Moving Scenario Payload Editor to prepare tab.
- OMPE-70242, OMPE-70226 - Warn if Duration is less than estimated mission time
- OMPE-68313 - Fix issues caught by sonar
- OMPE-68506 - Force lidar frequency to 10 Hz for GA1
- Ensure calibration_file is set when metropolis actor exists in the Scenario Payload
- OMPE-68001 - Disabled LayerSpecChecker in human asset handler.
- OMPE-68134 - Find SubUSDs folder (case-insensitive) when creating scenario cip layer.
- OMPE-67820 - Improved visual hints in the Payload Config UI.
- OMPE-67080 - Update PhysX validator CookingApproximationChecker name. Remove warnings.
- OMPE-67604 - Package the Script for Metropolis camera group definition pipeline - BEV_grouping.py
- OMPE-67779 - Add waypoints.py script for managing Robot and Digital Human waypoints.
- OMPE-66741 - Always retrieve Digital Human custom data from stage, instead of the payload file.
- Bump version for CIP 2.0.0

## [1.3.14] - 2025-10-04

### Changed

- OMPE-60493 - Support digital human waypoints in scenarios.

## [1.3.13] - 2025-10-02

### Changed

- OMPE-65792 - Add NormalsExistChecker to validation warn list

## [1.3.12] - 2025-10-02

### Changed

- Reverting fix for OMPE-66052

## [1.3.11] - 2025-10-01

### Changed

- OMPE-66052 - Properly discover and disable `RenderVars` in `RenderProducts` in `ScenarioAssetHandler`

## [1.3.10] - 2025-10-01

### Changed

- OMPE-65762 - Removed Feature flag for Props and Environments

## [1.3.9] - 2025-09-30

### Changed

- OMPE-65836 - Updated default value of `vss_summary_dir` in `ScenarioPayload`

## [1.3.8] - 2025-09-29

### Added

- OMPE-47457 - Added PhysX validators
- OMPE-65750 - Disable KindChecker and TypeChecker, Add correct kind to human
- OMPE-64443 - Remove unnecessary map_file functions

## [1.3.7] - 2025-09-29

- OMPE-XXXXX - Fixed scenario payload parse bug

## [1.3.6] - 2025-09-18

### Added

- OMPE-60383 - Populate `save_directory` custom data for each Actor in JSON text field UI.
- Fixed file write failures to Omniverse Nucleus.
- OMPE-59697 - Remove `dump: false` from the Actor CustomData.
- OMPE-59697 - Enhance scenario payload config source data handling without altering the original data.
- OMPE-60855 - Update omni.wrapp.package_explorer to 1.4.3 to adopt wrapp-api 2.1.0-a102 for compatibility with Kit 107.3.
- OMPE-60003 - Removed gitlab import from top of batch, fixed auto docs issues, fixed undefined local var, fixed naming issue in __all__ declaration.
- OMPE-61651 - Scenario asset handler will update `rstpPath` string when writing.
- OMPE-61283 - Fixed an issue that KAT raises errors when omni.cip.mega.ui is set to autoload.
- Updated Overview.md
- OMPE-61113 - Support the `environment` asset type. Deprecate `project_layout.txt` and replace it with the `asset_type_path_mappings` carb setting.
- OMPE-62001 - Update omni.wrapp.package_explorer to 1.4.4 to fix a refresh issue on Package Explorer when no valid WRAPP repository path is configured.
- OMPE-62812 - Update omni.wrapp.package_explorer to 1.4.5 to allow duplicate repository URLs in the WRAPP settings dialog.
- OMPE-63219 - Avoid applying a delta payload from an invalid JSON path in the Scenario Payload Config window.
- OMPE-63078 - Install environment type assets to `./assemblies`
- OMPE-63503 - Change metro save_directory name to `ground-truth`. Remove the `CI_JOB_ID` strings from the `save_directory` custom data. Remove `save_directory` for AgentSim. Update `calibration_file` in Metro Actor Brains.
- OMPE-63541 - `ScenarioPayload` handles `yaw` and `theta` as radians instead of degrees
- OMPE-63542 - `ScenarioPayload` adds `vss_summary_dir` and `asset_json` to Metro actors by default
- OMPE-63543 - `ScenarioPayload` sets better defaults for `simControlUrl`, `simStateUrl`, and `bridgeUrl` for metro and agen sims
- OMPE-63907 - Update omni.wrapp.package_explorer to 2.0.0 to adopt omni.wrapp_api-2.1.0-a103 and allow `s3://` path in repo settings dialog UI.
- OMPE-63813 - Add Asset Json and VSS Dir string fields in Brain table
- OMPE-64089 - Add doc strings for omni.cip.mega.ui
- OMPE-64331 - Add Waypoint Support for KION_FORKLIFT
- OMPE-64340 - Scenario asset handler correctly handles case where `_cip` layer already exists

### Changed

- OMPE-60837 - Updated extension's kit write target without *, omni.cip.core now requires the platform write target

## [1.3.5] - 2025-09-04

### Changed

- OMPE-61116 - Scenario Payload UI window now expands correctly if all sections are expanded
- OMPE-61117 - Make Scenario Payload UI window does not get docked to bottom pane after the first launch
- OMPE-61283 - Added support for `vss` brain type and `vss_summary_data` customData in `ScenarioPayload`.
- OMPE-61283 - Update Actors' rtsp_path string before exporting Scenario Payload JSON.
- OMPE-61283 - Fixed an issue that KAT raises errors when omni.cip.mega.ui is set to autoload.
- OMPE-61113 - Support the `environment` asset type. Deprecate `project_layout.txt` and replace it with the `asset_type_path_mappings` carb setting.

## [1.3.4] - 2025-08-27

### Changed

- OMPE-43214 - Enforce timeCodePerSecond from the payload.
- OMPE-59712 - Added option to disable render product lofting

## [1.3.3] - 2025-08-26

### Changed

- OMPE-60855 - Update omni.wrapp.package_explorer to 1.4.3 to adopt wrapp-api 2.1.0-a102 for compatibility with Kit 107.3.
- OMPE-59697 - Enhance scenario payload config source data handling without altering the original data.
- OMPE-59810 - Add Payload Config UI doc

## [1.3.2] - 2025-08-22

### Changed

- OMPE-60837 - Updated extension's kit write target without *, omni.cip.core now requires the platform write target

## [1.3.1] - 2025-08-19

### Added

- OMPE-60383 - Populate `save_directory` custom data for each Actor in JSON text field UI.
- Fixed file write failures to Omniverse Nucleus.
- OMPE-59697 - Remove `dump: false` from the Actor CustomData.

## [1.3.0] - 2025-08-19

### Changed

- Bump version for CIP 1.5.0-pre

## [1.2.13] - 2025-08-18

### Added

- OMPE-60115 - Add `MEGA_SCENARIO_ROOT` token to payload paths
- OMPE-59623 - Add `save_directory` field in Scenario Config UI

## [1.2.12] - 2025-08-16

### Added

- OMPE-60047 - Updates to `ScenarioPayload` generation
  - Added `spatial_ai` brain to `MetroSensor` actors
  - Removed `save_directory` from `AgentSim` actors
  - Added exception when a payload tries to export something other than a json.

## [1.2.11] - 2025-08-15

### Added

- OMPE-59697
  - `ScenarioPayload` can now write save_directory metadata from the stage when passed url
  - Metropolis customData is written when a `MetroSensor` is found
  - added qcodeMap input to `PayloadActorData`

## [1.2.10] - 2025-08-15

### Changed

- OMPE-59980 - Disabled `UnicodeNameChecker` and `UsdLuxSchemaChecker` in `ScenarioAssetHandler`

## [1.2.9] - 2025-08-13

### Changed

- OMPE-51476 - Updated scenario validators in scenario asset handler

## [1.2.8] - 2025-08-13

### Changed

- OMPE-59692 - Fixed logic in ScenarioPayload when looking for the fallback location of MetroSensors
- OMPE-59622 - Add toggle to allow overriding deployment and data paths

## [1.2.7] - 2025-08-13

### Changed

- OMPE-52759 - Updated Environment, Assembly, Prop and Robot asset handlers to be pass through handlers and added validatons and prim handlers.

## [1.2.6] - 2025-08-12

### Changed

- OMPE-59356 - Update wrapp to 2.1.0-a101 to fix windows path issue

## [1.2.5] - 2025-08-07

### Changed

- OMPE-58643 - Make extensions write their kit / python targets

## [1.2.4] - 2025-08-04

### Changed

- OMPE-58622 - Update MegaConfig to collect references
- OMPE-54585 - Validate scenario payload config

## [1.2.3] - 2025-08-04

### Changed

- OMPE-57783 - Make handler process functions async to allow using async omni.client and wrapp and other methods

## [1.2.2] - 2025-08-04

### Changed

- OMPE-54557 - Update ScenarioPayload libraries with new structure
- OMPE-54625 - Update Scenario Payload Config UI to work with new Scenario Payload format

## [1.2.1] - 2025-08-01

### Changed

- OMPE-57210 - Code cleanup, expand validator rule assignment, update pass thru to use BaseAssetHandler

## [1.2.0] - 2025-06-24

### Changed

- Bump version for CIP 1.4.2-pre

## [1.1.24] - 2025-06-13

- OMPE-51215 - Sets asset uri mode as default for robot asset type

## [1.1.23] - 2025-06-13

### Changed

- OMPE-51644, OMPE-51645 - Remove scenario validators that may cause crash with invalid layers

## [1.1.22] - 2025-06-12

### Changed

- OMPE-51647 - Revert usage of PhysX validators

## [1.1.21] - 2025-06-10

### Changed

- OMPE-51048 - Reduced the number of refresh_sensors_view calls triggered by stage hierarchy change events in ScenarioPayloadUi.

## [1.1.20] - 2025-06-09

### Changed

- OMPE-51179 - Updated extension dependency version requirements to prevent loading major version changes in dependencies.

## [1.1.19] - 2025-06-07

### Changed

- OMPE-51179 - Updated extension dependency version requirements to prevent loading major version changes in dependencies.

## [1.1.18] - 2025-06-03

### Changed

- OMPE-48894 - Updated to use omni.wrapp.package_explorer-1.3.6 and omni.wrapp_api-2.0.0-a915 to fix windows async infinite loop

## [1.1.17] - 2025-05-29

### Added

- OMPE-49950 - update omni.cip.wrapp_ui to 1.3.4. update omni.cip.workspace to 1.2.1

## [1.1.16] - 2025-05-28

### Added

- OMPE-47457 - added PhysX validators

## [1.1.15] - 2025-05-28

### Changed

- OMPE-49793 - update omni.cip.wrapp_ui to 1.3.3

## [1.1.14] - 2025-05-22

### Changed

- OMPE-49570 - loosen dep requirements to better support loading in IsaacSim

## [1.1.13] - 2025-05-22

### Changed

- OMPE-48590 Filter kit cameras from Scenario Payload Window

## [1.1.12] - 2025-05-22

### Changed

- OMPE-49397 Change NonVisualSensorOldCapabilityChecker to warning

## [1.1.11] - 2025-05-21

### Changed

- OMPE-49294 - update to respect leading v settings, off for Mega

## [1.1.10] - 2025-05-20

### Changed

- OMPE-49286 Change ScenarioConfigChecker to warning

## [1.1.9] - 2025-05-19

### Changed

- OMPE-48837 - Added omni.cip.workspace to share project and workspace state

## [1.1.8] - 2025-05-18

### Changed

- Fixed unsubscribe stage change event error in Scenario Payload Config Window

## [1.1.7] - 2025-05-18

### Changed

- OMPE-46965, OMPE-48840 PackageDependencyChecker updates

## [1.1.6] - 2025-05-15

### Changed

- OMPE-48469 - Scenario Payload UI only builds when scenario type is selected

## [1.1.5] - 2025-05-15

### Changed

- OMPE-48202 - Renamed get_icon_dir to get_icon_path

## [1.1.4] - 2025-05-14

### Changed

- OMPE-48467 - Scenario Payload UI is hidden when first time loading App and asset type is not set to scenario
- OMPE-48467 - Scenario Payload UI updates the sensors list when new sensors are added to the stage

## [1.1.3] - 2025-05-09

### Changed

- OMPE-45834 - Moved RuntimeAdapter initialization to ext startup, added wrapp project config init

## [1.1.2-pre] - 2025-04-29

### Changed

- OMPE-44770 - Update to asset_validator 0.24.0, and omni.cip.core version

## [1.1.1-pre] - 2025-04-28

### Changed

- OMPE-44741 - Update to asset_validator 0.23.1

## [1.1.0-pre] - 2025-04-27

### Changed

- OMPE-37379 - Build and release adapter plugins separately and publish extensions

## [1.0.0-pre] - 2024-10-14

### Added

- OMPE-25538 - Initial version based off of omni.cip.core reference adapter
- OMPE-43467 OMPE-43214 - Convert IsaacImuSensor to MegaIMUSensorAPI, add required attributes and APIs for sensors
