# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#

from enum import Enum

from ._api import Requirement
from ._parameters import Parameters
from ._examples import Examples


class Requirements(Requirement, Enum):
    """
    An enumeration of all requirements.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    PKG_HASH_001 = (
        "com.nvidia.simready.PKG.HASH.001",
        None,
        "hash-object-format",
        "Hash fields MUST be objects containing at least a `sha256` key with lowercase hexadecimal value. Implementations SHOULD also include `blake3` and/or `blake2b` when available, for performance. When `content_hash` or `package_hash` are present, their `sha256` values MUST be computed using the deterministic algorithms defined in this requirement.",
        "packaging/packaging_core/requirements/hash-object-format.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    PKG_META_001 = (
        "com.nvidia.simready.PKG.META.001",
        None,
        "metadata-files",
        "Metadata files MUST be JSON with UTF-8 encoding, use reverse domain naming, and follow write-once semantics",
        "packaging/packaging_core/requirements/metadata-files.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    PKG_DEF_001 = (
        "com.nvidia.simready.PKG.DEF.001",
        None,
        "package-definition",
        "Each package MUST have exactly one valid package definition with a globally unique, case-insensitive, immutable identity, placed at the package root alongside a `.metadata/` folder",
        "packaging/packaging_core/requirements/package-definition.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    PKG_CONF_002 = (
        "com.nvidia.simready.PKG.CONF.002",
        None,
        "root-usds",
        "Packages MAY include an OpenUSD root layers metadata file declaring the top-level USD entry points that should be validated as self-contained assets",
        "packaging/conformance_metadata/requirements/root-usds.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
        (),
    )
    PKG_CONF_001 = (
        "com.nvidia.simready.PKG.CONF.001",
        None,
        "conformance-metadata",
        "Packages MAY include conformance metadata files recording SimReady Foundations validation results, following defined naming and JSON schema conventions",
        "packaging/conformance_metadata/requirements/conformance-metadata.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
        (),
    )
    PKG_BOM_001 = (
        "com.nvidia.simready.PKG.BOM.001",
        None,
        "bom-structure",
        "The BOM is a metadata file identified by the name `com.nvidia.simready.packaging.bom.json`. It MUST list all content files in the package with per-item fields, using forward-slash relative paths with no duplicates.",
        "packaging/packaging_introspection/requirements/bom-structure.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_006 = (
        "com.nvidia.simready.NP.006",
        None,
        "metadata-location",
        "Asset metadata must be stored in the USD file or a sidecar JSON file",
        "core/naming_paths/requirements/metadata-location.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_001 = (
        "com.nvidia.simready.NP.001",
        None,
        "prim-naming-convention",
        "Prims shall follow consistent naming conventions",
        "core/naming_paths/requirements/prim-naming-convention.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_007 = (
        "com.nvidia.simready.NP.007",
        None,
        "relative-paths",
        "All references must use relative paths",
        "core/naming_paths/requirements/relative-paths.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_002 = (
        "com.nvidia.simready.NP.002",
        None,
        "file-naming-convention",
        "USD files shall follow consistent naming conventions",
        "core/naming_paths/requirements/file-naming-convention.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_008 = (
        "com.nvidia.simready.NP.008",
        None,
        "assetpath-validation",
        "All asset, reference, and payload paths must resolve to files that exist",
        "core/naming_paths/requirements/assetpath-validation.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_004 = (
        "com.nvidia.simready.NP.004",
        None,
        "path-length-limits",
        "File and directory paths shall not exceed platform limits",
        "core/naming_paths/requirements/path-length-limits.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_003 = (
        "com.nvidia.simready.NP.003",
        None,
        "directory-structure",
        "Asset directories shall use consistent naming and logical organization",
        "core/naming_paths/requirements/directory-structure.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NP_005 = (
        "com.nvidia.simready.NP.005",
        None,
        "asset-folder-structure",
        "Assets must follow a specific folder structure with the asset name as the root folder",
        "core/naming_paths/requirements/asset-folder-structure.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    UN_003 = (
        "com.nvidia.simready.UN.003",
        None,
        "kilograms-per-unit",
        "Stage must specify kilogramsPerUnit to define the mass unit scale, if physics objects are present in the stage.",
        "core/units/requirements/kilograms-per-unit.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    UN_001 = (
        "com.nvidia.simready.UN.001",
        None,
        "upaxis",
        "Stage must specify upAxis to define the orientation of the stage",
        "core/units/requirements/upaxis.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    UN_004 = (
        "com.nvidia.simready.UN.004",
        None,
        "corrective-transforms",
        "Must apply corrective transforms for different units",
        "core/units/requirements/corrective-transforms.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    UN_002 = (
        "com.nvidia.simready.UN.002",
        None,
        "meters-per-unit",
        "Stage must specify metersPerUnit to define the linear unit scale",
        "core/units/requirements/meters-per-unit.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    UN_006 = (
        "com.nvidia.simready.UN.006",
        None,
        "upaxis-z",
        "Stage must specify upAxis = \"Z\" to define the orientation of the stage",
        "core/units/requirements/upaxis-z.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    UN_007 = (
        "com.nvidia.simready.UN.007",
        None,
        "meters-per-unit-1",
        "Stage must specify metersPerUnit = 1.0 to define the linear unit scale",
        "core/units/requirements/meters-per-unit-1.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    UN_005 = (
        "com.nvidia.simready.UN.005",
        None,
        "timecodes-per-second",
        "Stage must specify timeCodesPerSecond, if timesamples are present in the stage.",
        "core/units/requirements/timecodes-per-second.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    AA_002 = (
        "com.nvidia.simready.AA.002",
        None,
        "supported-file-types",
        "Asset must use only supported file types",
        "core/atomic_asset/requirements/supported-file-types.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    AA_OV_001 = (
        "com.nvidia.simready.AA.OV.001",
        None,
        "ov-usdz-udim-limitation",
        "Texture UDIMs are not supported in USDZ files in NVIDIA Omniverse",
        "core/atomic_asset/requirements/ov-usdz-udim-limitation.html",
        "kit",
        None,
        (
            "limitation",
        ),
        (),
        (),
    )
    AA_001 = (
        "com.nvidia.simready.AA.001",
        None,
        "anchored-asset-paths",
        "Asset references should use anchored paths",
        "core/atomic_asset/requirements/anchored-asset-paths.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    SR_001 = (
        "com.nvidia.simready.SR.001",
        None,
        "metadata-whitelist",
        "The asset stage must contain all required metadata fields",
        "core/sim_ready/requirements/metadata-whitelist.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    SR_002 = (
        "com.nvidia.simready.SR.002",
        None,
        "thumbnail-exist",
        "The SimReady asset file should contain a thumbnail that is representative of the asset.",
        "core/sim_ready/requirements/thumbnail-exist.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    VG_018 = (
        "com.nvidia.simready.VG.018",
        None,
        "usdgeom-mesh-unused-topology",
        "Mesh topology should be without unused vertices, edges, or faces.",
        "visualization/geometry/requirements/usdgeom-mesh-unused-topology.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_014 = (
        "com.nvidia.simready.VG.014",
        None,
        "usdgeom-mesh-topology",
        "Mesh topology must be valid",
        "visualization/geometry/requirements/usdgeom-mesh-topology.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (
            Examples.DEGENERATE_FACES_AND_INVALID_INDICES_NOK,
            Examples.PROPER_TOPOLOGY_OK,
        ),
    )
    VG_013 = (
        "com.nvidia.simready.VG.013",
        None,
        "usdgeom-mesh-tessellation-density",
        "Use appropriate tessellation density for geometry",
        "visualization/geometry/requirements/usdgeom-mesh-tessellation-density.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_007 = (
        "com.nvidia.simready.VG.007",
        None,
        "usdgeom-mesh-manifold",
        "Mesh geometry must be manifold",
        "visualization/geometry/requirements/usdgeom-mesh-manifold.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VG_012 = (
        "com.nvidia.simready.VG.012",
        None,
        "usdgeom-mesh-small",
        "Combine small meshes into larger ones where appropriate",
        "visualization/geometry/requirements/usdgeom-mesh-small.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_006 = (
        "com.nvidia.simready.VG.006",
        None,
        "usdgeom-mesh-overlap",
        "Meshes should not overlap unnecessarily",
        "visualization/geometry/requirements/usdgeom-mesh-overlap.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_017 = (
        "com.nvidia.simready.VG.017",
        None,
        "usdgeom-mesh-primitive-tessellation",
        "Avoid tessellating primitive shapes",
        "visualization/geometry/requirements/usdgeom-mesh-primitive-tessellation.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_004 = (
        "com.nvidia.simready.VG.004",
        None,
        "usdgeom-mesh-empty-spaces",
        "Use efficient mesh boundaries for performance",
        "visualization/geometry/requirements/usdgeom-mesh-empty-spaces.html",
        "rtx",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_002 = (
        "com.nvidia.simready.VG.002",
        None,
        "usdgeom-extent",
        "Boundable geometry primitives must have valid extent values.",
        "visualization/geometry/requirements/usdgeom-extent.html",
        "open-usd",
        None,
        (
            "performance",
        ),
        (),
        (
            Examples.INCORRECT_EXTENT_ON_STATIC_GEOMETRY_NOK,
            Examples.MISSING_EXTENT_ON_TIME_VARYING_GEOMETRY_NOK,
            Examples.EXTENT_AUTHORED_ONLY_WHEN_IT_CHANGES_OK,
        ),
    )
    VG_RTX_001 = (
        "com.nvidia.simready.VG.RTX.001",
        None,
        "usdgeom-boundable-size-rtx-limit",
        "World space bounds must not exceed RTX limit.",
        "visualization/geometry/requirements/usdgeom-boundable-size-rtx-limit.html",
        "rtx",
        None,
        (
            "limitation",
        ),
        (),
        (),
    )
    VG_024 = (
        "com.nvidia.simready.VG.024",
        None,
        "identical-mesh-consistency",
        "Repeated occurrences of identically shaped objects should have identical mesh connectivity",
        "visualization/geometry/requirements/identical-mesh-consistency.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VG_015 = (
        "com.nvidia.simready.VG.015",
        None,
        "usdgeom-mesh-identical-timesamples",
        "Use time samples only when attribute values change",
        "visualization/geometry/requirements/usdgeom-mesh-identical-timesamples.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_010 = (
        "com.nvidia.simready.VG.010",
        None,
        "usdgeom-mesh-subdivision",
        "Use subdivision only when needed for smooth surfaces or displacement",
        "visualization/geometry/requirements/usdgeom-mesh-subdivision.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_011 = (
        "com.nvidia.simready.VG.011",
        None,
        "usdgeom-mesh-primvar-usage",
        "Only include primvars that are actively used",
        "visualization/geometry/requirements/usdgeom-mesh-primvar-usage.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_023 = (
        "com.nvidia.simready.VG.023",
        None,
        "mesh-xform-positioning",
        "Meshes should be positioned with xform ops rather than by \"baking\" transformations into point positions.",
        "visualization/geometry/requirements/mesh-xform-positioning.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VG_001 = (
        "com.nvidia.simready.VG.001",
        None,
        "at-least-one-imageable-geometry",
        "Assets must contain at least one Imageable Geometry",
        "visualization/geometry/requirements/at-least-one-imageable-geometry.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    VG_029 = (
        "com.nvidia.simready.VG.029",
        None,
        "usdgeom-mesh-winding-order",
        "The winding order of faces in a mesh must correctly represent the orientation (front/back) of the face.",
        "visualization/geometry/requirements/usdgeom-mesh-winding-order.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (
            Examples.INCONSISTENT_WINDING_ORDER_NOK,
        ),
    )
    VG_020 = (
        "com.nvidia.simready.VG.020",
        None,
        "usdgeom-pointbased-points-precision",
        "The values of `points` must not exceed the limit at which a given precision can be represented using 32-bit floats.",
        "visualization/geometry/requirements/usdgeom-pointbased-points-precision.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_019 = (
        "com.nvidia.simready.VG.019",
        None,
        "usdgeom-mesh-zero-area",
        "Faces should have non-zero area.Faces where all vertices are co-linear or coincident waste memory and can cause rendering artifacts.",
        "visualization/geometry/requirements/usdgeom-mesh-zero-area.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_027 = (
        "com.nvidia.simready.VG.027",
        None,
        "usdgeom-mesh-normals-exist",
        "All non-subdivided meshes must have normals.",
        "visualization/geometry/requirements/usdgeom-mesh-normals-exist.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (
            Examples.SOFT_EDGE_BETWEEN_TWO_FACES_OK,
            Examples.HARD_EDGE_BETWEEN_TWO_FACES_OK,
            Examples.NO_NORMALS_TO_DEFINE_SOFT_OR_HARD_EDGE_NOK,
            Examples.BOTH_NORMALS_AND_PRIMVARS_NORMALS_EXIST_NOK,
            Examples.ONLY_PRIMVARS_NORMALS_EXISTS_OK,
        ),
    )
    VG_008 = (
        "com.nvidia.simready.VG.008",
        None,
        "usdgeom-mesh-coincident",
        "Meshes should not share the exact same space",
        "visualization/geometry/requirements/usdgeom-mesh-coincident.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_003 = (
        "com.nvidia.simready.VG.003",
        None,
        "usdgeom-mesh-internal-geometry",
        "Only include geometry that contributes to visualization or simulation",
        "visualization/geometry/requirements/usdgeom-mesh-internal-geometry.html",
        "open-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_022_V0_1_0 = (
        "com.nvidia.simready.VG.022",
        "0.1.0",
        "usdgeom-mesh-transparent-is-watertight",
        "Transparent physical bodies should be watertight to allow for simulation of light transmission and refraction.",
        "visualization/geometry/requirements/usdgeom-mesh-transparent-is-watertight.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (
            Examples.MATERIAL_TRANSPARENCY_DETECTION_OK,
            Examples.MESH_TOPOLOGY_EXAMPLES_OK,
        ),
    )
    VG_016 = (
        "com.nvidia.simready.VG.016",
        None,
        "usdgeom-mesh-colocated-points",
        "Each vertex position should be unique",
        "visualization/geometry/requirements/usdgeom-mesh-colocated-points.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_025 = (
        "com.nvidia.simready.VG.025",
        None,
        "asset-origin-positioning",
        "Geometry shall be defined as such that the asset is correctly positioned and oriented at the origin (0,0,0).",
        "visualization/geometry/requirements/asset-origin-positioning.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (
            Examples.ASSET_POSITIONED_CORRECTLY_AT_ORIGIN_OK,
            Examples.ASSET_WITH_NON_IDENTITY_DEFAULT_TRANSFORMS_NOK,
        ),
    )
    VG_009 = (
        "com.nvidia.simready.VG.009",
        None,
        "usdgeom-mesh-primvar-indexing",
        "Use indexed primvars when values are repeated",
        "visualization/geometry/requirements/usdgeom-mesh-primvar-indexing.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_005 = (
        "com.nvidia.simready.VG.005",
        None,
        "usdgeom-boundable-size",
        "Meshes should maintain appropriate scale and boundary volumes",
        "visualization/geometry/requirements/usdgeom-boundable-size.html",
        "rtx",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VG_026 = (
        "com.nvidia.simready.VG.026",
        None,
        "asset-pivot-placement",
        "The pivot point of an asset should be positioned logically: at the center of the object\u0027s base for ground plane objects, and at the center of rotation for objects that rotate around specific points.",
        "visualization/geometry/requirements/asset-pivot-placement.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VG_MESH_001 = (
        "com.nvidia.simready.VG.MESH.001",
        None,
        "geom-shall-be-mesh",
        "All geometry shall be represented as non-subdivided mesh primitives using the UsdGeomMesh schema.",
        "visualization/geometry/requirements/geom-shall-be-mesh.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (
            Examples.STANDARD_MESH_GEOMETRY_OK,
            Examples.TRIANGULATED_MESH_OK,
            Examples.POINT_CLOUD_NOT_SUPPORTED__NOK,
            Examples.IMPLICIT_SURFACE_NOT_SUPPORTED__NOK,
        ),
    )
    VG_028 = (
        "com.nvidia.simready.VG.028",
        None,
        "usdgeom-mesh-normals-must-be-valid",
        "Mesh normals values must be valid to produce correct shading.",
        "visualization/geometry/requirements/usdgeom-mesh-normals-must-be-valid.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VG_021 = (
        "com.nvidia.simready.VG.021",
        None,
        "usdgeom-mesh-triangulation",
        "Meshes must be triangulated for optimal rendering performance and compatibility when considering automatic collider creation (convex-hull, convex-decomposition, etc...). Triangulating mesh will provide predictable results versus n-gons.",
        "visualization/geometry/requirements/usdgeom-mesh-triangulation.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VM_PS_001 = (
        "com.nvidia.simready.VM.PS.001",
        None,
        "material-preview-surface",
        "Material attributes must comply with the UsdPreviewSurface specification to ensure consistent rendering and viewer compatibility.",
        "visualization/materials/requirements/material-preview-surface.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VM_BIND_001 = (
        "com.nvidia.simready.VM.BIND.001",
        None,
        "material-bind-scope",
        "Material bindings must use appropriate scope to ensure proper material assignment and inheritance.",
        "visualization/materials/requirements/material-bind-scope.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VM_TEX_002 = (
        "com.nvidia.simready.VM.TEX.002",
        None,
        "material-texture-colorspace",
        "Each PBR texture channel must use the correct color space.",
        "visualization/materials/requirements/material-texture-colorspace.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (
            Examples._VALID_EXAMPLE_CORRECT_COLOR_SPACES_AND_NORMAL_MAP_SETTINGS_OK,
        ),
    )
    VM_BIND_002 = (
        "com.nvidia.simready.VM.BIND.002",
        None,
        "material-shader-inputs",
        "Shader inputs must have correct types matching their shader specification to ensure proper material behavior and prevent runtime errors.",
        "visualization/materials/requirements/material-shader-inputs.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VM_MDL_001 = (
        "com.nvidia.simready.VM.MDL.001",
        None,
        "material-mdl-source-asset",
        "MDL material source assets must be properly referenced and accessible to ensure material loading and rendering.",
        "visualization/materials/requirements/material-mdl-source-asset.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VM_MDL_002 = (
        "com.nvidia.simready.VM.MDL.002",
        None,
        "material-mdl-schema",
        "MDL Shaders must standard OpenUSD shader source attributes to ensure compatibility.",
        "visualization/materials/requirements/material-mdl-schema.html",
        "kit-107+",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    VM_TEX_001 = (
        "com.nvidia.simready.VM.TEX.001",
        None,
        "material-texture-maxsize",
        "Texture dimensions must not exceed 16,384 pixels on either axis to ensure optimal performance and memory usage in simulation environments.",
        "visualization/materials/requirements/material-texture-maxsize.html",
        "open-usd",
        None,
        (
            "performance",
        ),
        (),
        (),
    )
    VM_MAT_001 = (
        "com.nvidia.simready.VM.MAT.001",
        None,
        "material-assignment",
        "Each renderable GPrim must have a computed material bound to it",
        "visualization/materials/requirements/material-assignment.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (
            Examples._VALID_EXAMPLE_OK,
            Examples._INVALID_EXAMPLE_OK,
        ),
    )
    HI_003 = (
        "com.nvidia.simready.HI.003",
        None,
        "root-is-xformable",
        "The root prim of a hierarchy must be transformable, meaning its\u0027 prim type must inherit from UsdGeomXformable and be capable of receiving transform operations.",
        "hierarchy/requirements/root-is-xformable.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    HI_006_V0_1_0 = (
        "com.nvidia.simready.HI.006",
        "0.1.0",
        "placeable-posable-are-xformable",
        "All prims representing distinct objects or groups that require placement, posing or animation shall inherit from UsdGeomXformable.",
        "hierarchy/requirements/placeable-posable-are-xformable.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    HI_001 = (
        "com.nvidia.simready.HI.001",
        None,
        "hierarchy-has-root",
        "All prims in the hierarchy must be direct or indirect descendents of a single root root prim, preventing scattered or disconnected Xform hierarchies.",
        "hierarchy/requirements/hierarchy-has-root.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    HI_005 = (
        "com.nvidia.simready.HI.005",
        None,
        "xform-common-api-usage",
        "Transformations (translate, rotate, scale, pivot) on prims that are intended to be translated, rotated or scaled by users (e.g. the root prim of an asset) should conform to the UsdGeomXformCommonAPI.",
        "hierarchy/requirements/xform-common-api-usage.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    HI_002 = (
        "com.nvidia.simready.HI.002",
        None,
        "exclusive-xform-parent-for-usdgeom",
        "Every UsdGeomGprim must have a parent Xform with specific transform operations and hierarchy constraints.",
        "hierarchy/requirements/exclusive-xform-parent-for-usdgeom.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    HI_008 = (
        "com.nvidia.simready.HI.008",
        None,
        "logical-geometry-grouping",
        "Geometry should be grouped under parent Xforms in a way that is logical for the object\u0027s structure and intended use in layouts or simulations.",
        "hierarchy/requirements/logical-geometry-grouping.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
        (),
    )
    HI_004 = (
        "com.nvidia.simready.HI.004",
        None,
        "stage-has-default-prim",
        "Stage must specify a default prim to define the root entry point.",
        "hierarchy/requirements/stage-has-default-prim.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    HI_010 = (
        "com.nvidia.simready.HI.010",
        None,
        "undefined-prims",
        "Assets must not contain undefined prims (overs)",
        "hierarchy/requirements/undefined-prims.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    HI_007 = (
        "com.nvidia.simready.HI.007",
        None,
        "dummy-requirement",
        "This is a placeholder requirement to maintain sequential numbering in the hierarchy requirements.",
        "hierarchy/requirements/dummy-requirement.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
        (),
    )
    HI_009 = (
        "com.nvidia.simready.HI.009",
        None,
        "kinematic-chain-hierarchy",
        "For assets (e.g., a robot with multiple articulated joints), the hierarchy should reflect the kinematic chain, with appropriate Xforms for each transformable link.",
        "hierarchy/requirements/kinematic-chain-hierarchy.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    SL_NV_002 = (
        "com.nvidia.simready.SL.NV.002",
        None,
        "semantic-label-time",
        "Semantic label attributes must not contain time samples",
        "semantic_labels/requirements/semantic-label-time.html",
        "rtx",
        None,
        (
            "limitation",
        ),
        (),
        (),
    )
    SL_003 = (
        "com.nvidia.simready.SL.003",
        None,
        "semantic-label-schema",
        "Semantic labels must use the SemanticsLabelsAPI schema",
        "semantic_labels/requirements/semantic-label-schema.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    SL_QCODE_001 = (
        "com.nvidia.simready.SL.QCODE.001",
        None,
        "semantic-label-qcode-valid",
        "If the Wikidata ontology is used, Q-Codes must be valid, properly formatted, and retrievable from wikidata.org",
        "semantic_labels/requirements/semantic-label-qcode-valid.html",
        "omniverse",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    SL_001 = (
        "com.nvidia.simready.SL.001",
        None,
        "semantic-label-capability",
        "All geometry prims must be semantically labeled.",
        "semantic_labels/requirements/semantic-label-capability.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    COL_001 = (
        "com.nvidia.simready.COL.001",
        None,
        "collider-approximation-sdf",
        "Every mesh collider (Mesh prim with USDPhysics.CollisionAPI and USDPhysics.MeshCollisionAPI) must have an SDF (Signed Distance Field) approximation for efficient collision detection.",
        "physics_bodies/physics_colliders/requirements/collider-approximation-sdf.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    GSP_001 = (
        "com.nvidia.simready.GSP.001",
        None,
        "graspable-vector-line",
        "In order for an asset to be considered graspable, an asset must have at least 1 line object defined within the asset. A line is at least 2 points in space, and this line must intersect the asset that needs to be grasped by the robotic grippers.",
        "physics_bodies/physics_graspable/requirements/graspable-vector-line.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    PMT_001 = (
        "com.nvidia.simready.PMT.001",
        None,
        "collider-material-binding",
        "Every collider (prim with PhysicsCollisionAPI) must have a material:binding:physics relationship to a physics material.",
        "physics_bodies/physics_materials/requirements/collider-material-binding.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    RB_005 = (
        "com.nvidia.simready.RB.005",
        None,
        "rigid-body-no-instancing",
        "Rigid bodies cannot be part of a scene graph instance.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-no-instancing.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_001 = (
        "com.nvidia.simready.RB.001",
        None,
        "rigid-body-capability",
        "Assets must contain at least one rigid body",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    RB_007 = (
        "com.nvidia.simready.RB.007",
        None,
        "rigid-body-mass",
        "Rigid bodies _or_ their descendant collision shapes must have a mass specification.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-mass.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
        (),
    )
    PHYSX_COL_002 = (
        "com.nvidia.simready.PHYSX.COL.002",
        None,
        "physx-collider-mesh",
        "MeshCollisionAPI may only be applied to a UsdGeom Mesh or to a prim that has PhysxMeshMergeCollisionAPI. CollisionAPI is required whenever MeshCollisionAPI is applied.",
        "physics_bodies/physics_rigid_bodies/requirements/physx-collider-mesh.html",
        "physx",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_011 = (
        "com.nvidia.simready.RB.011",
        None,
        "nested-rigid-body-mass",
        "Every rigid body must have a valid (positive) `physics:mass` on itself or on at least one of its child colliders. Nested rigid body subtrees are excluded from the traversal. Negative mass is always a failure.",
        "physics_bodies/physics_rigid_bodies/requirements/nested-rigid-body-mass.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
        (),
    )
    PHYSX_COL_001 = (
        "com.nvidia.simready.PHYSX.COL.001",
        None,
        "physx-collider-capability",
        "CollisionAPI may only be applied to a UsdGeom Gprim or to an Xform that has PhysxMeshMergeCollisionAPI and whose collisionmeshes collection includes at least one Gprim.",
        "physics_bodies/physics_rigid_bodies/requirements/physx-collider-capability.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    RB_COL_002 = (
        "com.nvidia.simready.RB.COL.002",
        None,
        "mesh-collision-api",
        "**UsdPhysicsMeshCollisionAPI** may only be applied to **UsdGeom.Mesh** prims, and any prim with MeshCollisionAPI must also have **UsdPhysicsCollisionAPI** applied.",
        "physics_bodies/physics_rigid_bodies/requirements/mesh-collision-api.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_008 = (
        "com.nvidia.simready.RB.008",
        None,
        "rigid-body-detailed-mass",
        "Rigid bodies _or_ their descendent collision shapes may have detailed mass properties including density, center of mass, and inertia tensor. When authored, these detailed mass properties must be internally consistent (see [Validation](#validation)).",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-detailed-mass.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
        (),
    )
    RB_006 = (
        "com.nvidia.simready.RB.006",
        None,
        "rigid-body-no-nesting",
        "Rigid bodies can not be nested unless xformOp reset xform stack is used.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-no-nesting.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_009 = (
        "com.nvidia.simready.RB.009",
        None,
        "rigid-body-schema-no-skew-matrix",
        "Rigid bodies have to be UsdGeomXformable prims without skew matrix.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-schema-no-skew-matrix.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_010 = (
        "com.nvidia.simready.RB.010",
        None,
        "invisible-collision-mesh-has-purpose-guide",
        "Invisible collision meshes must have their purpose attribute set to \u0027guide\u0027 to be properly excluded from rendering.",
        "physics_bodies/physics_rigid_bodies/requirements/invisible-collision-mesh-has-purpose-guide.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    RB_COL_003 = (
        "com.nvidia.simready.RB.COL.003",
        None,
        "collider-mesh",
        "The Mesh Collision API can only be assigned to Mesh Prims.",
        "physics_bodies/physics_rigid_bodies/requirements/collider-mesh.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_012 = (
        "com.nvidia.simready.RB.012",
        None,
        "rigid-body-no-nesting-without-joint",
        "Rigid bodies should not be nested unless they are connected by a joint.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-no-nesting-without-joint.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_MB_001 = (
        "com.nvidia.simready.RB.MB.001",
        None,
        "rigid-body-multibody-capability",
        "Assets must contain at least two rigid bodies",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-multibody-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    RB_COL_001 = (
        "com.nvidia.simready.RB.COL.001",
        None,
        "collider-capability",
        "Colliding Gprims must apply the Collision API.",
        "physics_bodies/physics_rigid_bodies/requirements/collider-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    RB_COL_004 = (
        "com.nvidia.simready.RB.COL.004",
        None,
        "collider-non-uniform-scale",
        "The collision shape scale must be uniform for the following geometries: Sphere, Capsule, Cylinder, Cone \u0026 Points.",
        "physics_bodies/physics_rigid_bodies/requirements/collider-non-uniform-scale.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    RB_013 = (
        "com.nvidia.simready.RB.013",
        None,
        "rigid-body-collider",
        "Enabled rigid bodies must have collision geometry.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-collider.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
        (),
    )
    RB_003 = (
        "com.nvidia.simready.RB.003",
        None,
        "rigid-body-schema-application",
        "Rigid bodies have to be UsdGeomXformable prims.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-schema-application.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    JT_ART_002 = (
        "com.nvidia.simready.JT.ART.002",
        None,
        "articulation-no-nesting",
        "Articulation roots cannot be nested.",
        "physics_bodies/physics_joints/requirements/articulation-no-nesting.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    JT_ART_004 = (
        "com.nvidia.simready.JT.ART.004",
        None,
        "articulation-not-on-static-body",
        "Articulations are not allowed on static bodies.",
        "physics_bodies/physics_joints/requirements/articulation-not-on-static-body.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    JT_001 = (
        "com.nvidia.simready.JT.001",
        None,
        "joint-capability",
        "Rigid bodies which are not free floating should be connected using joints.",
        "physics_bodies/physics_joints/requirements/joint-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    JT_ART_001 = (
        "com.nvidia.simready.JT.ART.001",
        None,
        "articulation",
        "For stable and fast simulations of kinematic chains, an asset should define an articulation.",
        "physics_bodies/physics_joints/requirements/articulation.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
        (),
    )
    JT_ART_003 = (
        "com.nvidia.simready.JT.ART.003",
        None,
        "articulation-not-on-kinematic-body",
        "Articulations are not allowed on kinematic bodies.",
        "physics_bodies/physics_joints/requirements/articulation-not-on-kinematic-body.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    JT_003 = (
        "com.nvidia.simready.JT.003",
        None,
        "joint-no-multiple-body-targets",
        "Body0 and Body1 relationships must not have more than one target.",
        "physics_bodies/physics_joints/requirements/joint-no-multiple-body-targets.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    JT_002 = (
        "com.nvidia.simready.JT.002",
        None,
        "joint-body-target-exists",
        "Targets set to Body0 and Body1 relationships must exist.",
        "physics_bodies/physics_joints/requirements/joint-body-target-exists.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    DJ_009 = (
        "com.nvidia.simready.DJ.009",
        None,
        "robot-schema-links-exist",
        "Robot schema links must exist and be properly connected to joints for kinematic chain definition.",
        "physics_bodies/physics_driven_joints/requirements/robot-schema-links-exist.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_006 = (
        "com.nvidia.simready.DJ.006",
        None,
        "drive-joint-value-reasonable",
        "Drive joint parameters must be within reasonable ranges for stable simulation. The joint parameters should not be excessively big and should be natural numbers.",
        "physics_bodies/physics_driven_joints/requirements/drive-joint-value-reasonable.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_008 = (
        "com.nvidia.simready.DJ.008",
        None,
        "robot-schema-joint-exist",
        "Robot schema joints must exist and be properly defined for Isaac Sim integration.",
        "physics_bodies/physics_driven_joints/requirements/robot-schema-joint-exist.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_001 = (
        "com.nvidia.simready.DJ.001",
        None,
        "physics-drive-and-joint-state",
        "Validate that each driven joint has correct drive configuration and joint state, including required limits and consistency checks against the current joint state values.",
        "physics_bodies/physics_driven_joints/requirements/physics-drive-and-joint-state.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_007 = (
        "com.nvidia.simready.DJ.007",
        None,
        "mimic-api-check",
        "Mimic API configuration must be properly validated for coordinated joint motion.",
        "physics_bodies/physics_driven_joints/requirements/mimic-api-check.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_011 = (
        "com.nvidia.simready.DJ.011",
        None,
        "no-articulation-loops",
        "The articulation must have no loops and at most one joint between any two bodies. Only joints that participate in the articulation are checked; joints with `physics:excludeFromArticulation = true` are ignored.",
        "physics_bodies/physics_driven_joints/requirements/no-articulation-loops.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (
            Examples.SIMPLE_LOOP_CYCLE__NOK,
            Examples.SIMPLE_CHAIN_TREE__OK,
            Examples.ALSO_VALID_SIMPLE_CHAIN_TREE__OK,
        ),
    )
    DJ_002 = (
        "com.nvidia.simready.DJ.002",
        None,
        "joint-has-joint-state-api",
        "Driven joints must implement proper joint state API for simulation state management.",
        "physics_bodies/physics_driven_joints/requirements/joint-has-joint-state-api.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_010 = (
        "com.nvidia.simready.DJ.010",
        None,
        "check-robot-relationships",
        "Robot joint and link relationships must be validated for proper kinematic tree structure.",
        "physics_bodies/physics_driven_joints/requirements/check-robot-relationships.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_004 = (
        "com.nvidia.simready.DJ.004",
        None,
        "physics-joint-has-drive-or-mimic-api",
        "PhysX driven joints must implement drive API or mimic functionality for controlled motion.",
        "physics_bodies/physics_driven_joints/requirements/physics-joint-has-drive-or-mimic-api.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_005 = (
        "com.nvidia.simready.DJ.005",
        None,
        "physics-joint-max-velocity",
        "PhysX driven joints must have appropriate maximum velocity limits configured.",
        "physics_bodies/physics_driven_joints/requirements/physics-joint-max-velocity.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    DJ_003 = (
        "com.nvidia.simready.DJ.003",
        None,
        "joint-has-correct-transform-and-state",
        "Driven joints must maintain correct transform relationships and state consistency.",
        "physics_bodies/physics_driven_joints/requirements/joint-has-correct-transform-and-state.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    BA_002 = (
        "com.nvidia.simready.BA.002",
        None,
        "non-adjacent-collision-meshes-do-not-clash",
        "Collision meshes on non-adjacent links in the articulation hierarchy must not overlap or intersect.",
        "physics_bodies/base_articulation/requirements/non-adjacent-collision-meshes-do-not-clash.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    BA_001 = (
        "com.nvidia.simready.BA.001",
        None,
        "has-articulation-root",
        "An articulated USD stage must contain exactly one prim with the\nUsdPhysicsArticulationRootAPI applied.",
        "physics_bodies/base_articulation/requirements/has-articulation-root.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NVM_004 = (
        "com.nvidia.simready.NVM.004",
        None,
        "material-binding",
        "Attributes must be on bound materials",
        "nonvisual_sensors/nonvisual_materials/requirements/material-binding.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    NVM_002 = (
        "com.nvidia.simready.NVM.002",
        None,
        "material-base",
        "Materials must specify a base material type",
        "nonvisual_sensors/nonvisual_materials/requirements/material-base.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    NVM_003 = (
        "com.nvidia.simready.NVM.003",
        None,
        "material-coating",
        "Materials must specify surface coating",
        "nonvisual_sensors/nonvisual_materials/requirements/material-coating.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    NVM_001 = (
        "com.nvidia.simready.NVM.001",
        None,
        "material-attributes",
        "Materials must specify additional \"non-visual\" material attributes",
        "nonvisual_sensors/nonvisual_materials/requirements/material-attributes.html",
        "rtx",
        None,
        (
            "essential",
        ),
        (),
        (),
    )
    NVM_006 = (
        "com.nvidia.simready.NVM.006",
        None,
        "material-time",
        "Properties must not be time-varying",
        "nonvisual_sensors/nonvisual_materials/requirements/material-time.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    NVM_005 = (
        "com.nvidia.simready.NVM.005",
        None,
        "material-consistency",
        "Properties must be consistent with visual materials",
        "nonvisual_sensors/nonvisual_materials/requirements/material-consistency.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
        (),
    )
    # Aliases for latest values
    VG_022 = VG_022_V0_1_0
    HI_006 = HI_006_V0_1_0