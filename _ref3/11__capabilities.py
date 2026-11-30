# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#

from enum import Enum

from ._api import Capability
from ._requirements import Requirement, Requirements
from ._parameters import Parameters



class PackagingCoreRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PackagingCore capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    PKG_HASH_001 = (
        "com.nvidia.simready.PKG.HASH.001",
        "0.1.0",
        "hash-object-format",
        "Hash fields MUST be objects containing at least a `sha256` key with lowercase hexadecimal value. Implementations SHOULD also include `blake3` and/or `blake2b` when available, for performance. When `content_hash` or `package_hash` are present, their `sha256` values MUST be computed using the deterministic algorithms defined in this requirement.",
        "packaging/packaging_core/requirements/hash-object-format.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    PKG_META_001 = (
        "com.nvidia.simready.PKG.META.001",
        "0.1.0",
        "metadata-files",
        "Metadata files MUST be JSON with UTF-8 encoding, use reverse domain naming, and follow write-once semantics",
        "packaging/packaging_core/requirements/metadata-files.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    PKG_DEF_001 = (
        "com.nvidia.simready.PKG.DEF.001",
        "0.1.0",
        "package-definition",
        "Each package MUST have exactly one valid package definition with a globally unique, case-insensitive, immutable identity, placed at the package root alongside a `.metadata/` folder",
        "packaging/packaging_core/requirements/package-definition.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    

class ConformanceMetadataRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the ConformanceMetadata capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    PKG_CONF_002 = (
        "com.nvidia.simready.PKG.CONF.002",
        "0.1.0",
        "root-usds",
        "Packages MAY include an OpenUSD root layers metadata file declaring the top-level USD entry points that should be validated as self-contained assets",
        "packaging/conformance_metadata/requirements/root-usds.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
    )
    
    PKG_CONF_001 = (
        "com.nvidia.simready.PKG.CONF.001",
        "0.1.0",
        "conformance-metadata",
        "Packages MAY include conformance metadata files recording SimReady Foundations validation results, following defined naming and JSON schema conventions",
        "packaging/conformance_metadata/requirements/conformance-metadata.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
    )
    

class PackagingIntrospectionRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PackagingIntrospection capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    PKG_BOM_001 = (
        "com.nvidia.simready.PKG.BOM.001",
        "0.1.0",
        "bom-structure",
        "The BOM is a metadata file identified by the name `com.nvidia.simready.packaging.bom.json`. It MUST list all content files in the package with per-item fields, using forward-slash relative paths with no duplicates.",
        "packaging/packaging_introspection/requirements/bom-structure.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    

class NamingPathsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the NamingPaths capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    NP_006 = (
        "com.nvidia.simready.NP.006",
        "0.1.0",
        "metadata-location",
        "Asset metadata must be stored in the USD file or a sidecar JSON file",
        "core/naming_paths/requirements/metadata-location.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_001 = (
        "com.nvidia.simready.NP.001",
        "0.1.0",
        "prim-naming-convention",
        "Prims shall follow consistent naming conventions",
        "core/naming_paths/requirements/prim-naming-convention.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_007 = (
        "com.nvidia.simready.NP.007",
        "0.1.0",
        "relative-paths",
        "All references must use relative paths",
        "core/naming_paths/requirements/relative-paths.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_002 = (
        "com.nvidia.simready.NP.002",
        "0.1.0",
        "file-naming-convention",
        "USD files shall follow consistent naming conventions",
        "core/naming_paths/requirements/file-naming-convention.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_008 = (
        "com.nvidia.simready.NP.008",
        "0.1.0",
        "assetpath-validation",
        "All asset, reference, and payload paths must resolve to files that exist",
        "core/naming_paths/requirements/assetpath-validation.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_004 = (
        "com.nvidia.simready.NP.004",
        "0.1.0",
        "path-length-limits",
        "File and directory paths shall not exceed platform limits",
        "core/naming_paths/requirements/path-length-limits.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_003 = (
        "com.nvidia.simready.NP.003",
        "0.1.0",
        "directory-structure",
        "Asset directories shall use consistent naming and logical organization",
        "core/naming_paths/requirements/directory-structure.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NP_005 = (
        "com.nvidia.simready.NP.005",
        "0.1.0",
        "asset-folder-structure",
        "Assets must follow a specific folder structure with the asset name as the root folder",
        "core/naming_paths/requirements/asset-folder-structure.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class UnitsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the Units capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    UN_003 = (
        "com.nvidia.simready.UN.003",
        "0.1.0",
        "kilograms-per-unit",
        "Stage must specify kilogramsPerUnit to define the mass unit scale, if physics objects are present in the stage.",
        "core/units/requirements/kilograms-per-unit.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    UN_001 = (
        "com.nvidia.simready.UN.001",
        "0.1.0",
        "upaxis",
        "Stage must specify upAxis to define the orientation of the stage",
        "core/units/requirements/upaxis.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    UN_004 = (
        "com.nvidia.simready.UN.004",
        "0.1.0",
        "corrective-transforms",
        "Must apply corrective transforms for different units",
        "core/units/requirements/corrective-transforms.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    UN_002 = (
        "com.nvidia.simready.UN.002",
        "0.1.0",
        "meters-per-unit",
        "Stage must specify metersPerUnit to define the linear unit scale",
        "core/units/requirements/meters-per-unit.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    UN_006 = (
        "com.nvidia.simready.UN.006",
        "0.1.0",
        "upaxis-z",
        "Stage must specify upAxis = \"Z\" to define the orientation of the stage",
        "core/units/requirements/upaxis-z.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    UN_007 = (
        "com.nvidia.simready.UN.007",
        "0.1.0",
        "meters-per-unit-1",
        "Stage must specify metersPerUnit = 1.0 to define the linear unit scale",
        "core/units/requirements/meters-per-unit-1.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    UN_005 = (
        "com.nvidia.simready.UN.005",
        "0.1.0",
        "timecodes-per-second",
        "Stage must specify timeCodesPerSecond, if timesamples are present in the stage.",
        "core/units/requirements/timecodes-per-second.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    

class AtomicAssetRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the AtomicAsset capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    AA_002 = (
        "com.nvidia.simready.AA.002",
        "0.1.0",
        "supported-file-types",
        "Asset must use only supported file types",
        "core/atomic_asset/requirements/supported-file-types.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    AA_OV_001 = (
        "com.nvidia.simready.AA.OV.001",
        "0.1.0",
        "ov-usdz-udim-limitation",
        "Texture UDIMs are not supported in USDZ files in NVIDIA Omniverse",
        "core/atomic_asset/requirements/ov-usdz-udim-limitation.html",
        "kit",
        None,
        (
            "limitation",
        ),
        (),
    )
    
    AA_001 = (
        "com.nvidia.simready.AA.001",
        "0.1.0",
        "anchored-asset-paths",
        "Asset references should use anchored paths",
        "core/atomic_asset/requirements/anchored-asset-paths.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class SimReadyRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the SimReady capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    SR_001 = (
        "com.nvidia.simready.SR.001",
        "0.1.0",
        "metadata-whitelist",
        "The asset stage must contain all required metadata fields",
        "core/sim_ready/requirements/metadata-whitelist.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    SR_002 = (
        "com.nvidia.simready.SR.002",
        "0.1.0",
        "thumbnail-exist",
        "The SimReady asset file should contain a thumbnail that is representative of the asset.",
        "core/sim_ready/requirements/thumbnail-exist.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    

class GeometryRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the Geometry capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    VG_018 = (
        "com.nvidia.simready.VG.018",
        "0.1.0",
        "usdgeom-mesh-unused-topology",
        "Mesh topology should be without unused vertices, edges, or faces.",
        "visualization/geometry/requirements/usdgeom-mesh-unused-topology.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_014 = (
        "com.nvidia.simready.VG.014",
        "0.1.0",
        "usdgeom-mesh-topology",
        "Mesh topology must be valid",
        "visualization/geometry/requirements/usdgeom-mesh-topology.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_013 = (
        "com.nvidia.simready.VG.013",
        "0.1.0",
        "usdgeom-mesh-tessellation-density",
        "Use appropriate tessellation density for geometry",
        "visualization/geometry/requirements/usdgeom-mesh-tessellation-density.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_007 = (
        "com.nvidia.simready.VG.007",
        "0.1.0",
        "usdgeom-mesh-manifold",
        "Mesh geometry must be manifold",
        "visualization/geometry/requirements/usdgeom-mesh-manifold.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_012 = (
        "com.nvidia.simready.VG.012",
        "0.1.0",
        "usdgeom-mesh-small",
        "Combine small meshes into larger ones where appropriate",
        "visualization/geometry/requirements/usdgeom-mesh-small.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_006 = (
        "com.nvidia.simready.VG.006",
        "0.1.0",
        "usdgeom-mesh-overlap",
        "Meshes should not overlap unnecessarily",
        "visualization/geometry/requirements/usdgeom-mesh-overlap.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_017 = (
        "com.nvidia.simready.VG.017",
        "0.1.0",
        "usdgeom-mesh-primitive-tessellation",
        "Avoid tessellating primitive shapes",
        "visualization/geometry/requirements/usdgeom-mesh-primitive-tessellation.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_004 = (
        "com.nvidia.simready.VG.004",
        "0.1.0",
        "usdgeom-mesh-empty-spaces",
        "Use efficient mesh boundaries for performance",
        "visualization/geometry/requirements/usdgeom-mesh-empty-spaces.html",
        "rtx",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_002 = (
        "com.nvidia.simready.VG.002",
        "0.1.0",
        "usdgeom-extent",
        "Boundable geometry primitives must have valid extent values.",
        "visualization/geometry/requirements/usdgeom-extent.html",
        "open-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_RTX_001 = (
        "com.nvidia.simready.VG.RTX.001",
        "0.1.0",
        "usdgeom-boundable-size-rtx-limit",
        "World space bounds must not exceed RTX limit.",
        "visualization/geometry/requirements/usdgeom-boundable-size-rtx-limit.html",
        "rtx",
        None,
        (
            "limitation",
        ),
        (),
    )
    
    VG_024 = (
        "com.nvidia.simready.VG.024",
        "0.1.0",
        "identical-mesh-consistency",
        "Repeated occurrences of identically shaped objects should have identical mesh connectivity",
        "visualization/geometry/requirements/identical-mesh-consistency.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_015 = (
        "com.nvidia.simready.VG.015",
        "0.1.0",
        "usdgeom-mesh-identical-timesamples",
        "Use time samples only when attribute values change",
        "visualization/geometry/requirements/usdgeom-mesh-identical-timesamples.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_010 = (
        "com.nvidia.simready.VG.010",
        "0.1.0",
        "usdgeom-mesh-subdivision",
        "Use subdivision only when needed for smooth surfaces or displacement",
        "visualization/geometry/requirements/usdgeom-mesh-subdivision.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_011 = (
        "com.nvidia.simready.VG.011",
        "0.1.0",
        "usdgeom-mesh-primvar-usage",
        "Only include primvars that are actively used",
        "visualization/geometry/requirements/usdgeom-mesh-primvar-usage.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_023 = (
        "com.nvidia.simready.VG.023",
        "0.1.0",
        "mesh-xform-positioning",
        "Meshes should be positioned with xform ops rather than by \"baking\" transformations into point positions.",
        "visualization/geometry/requirements/mesh-xform-positioning.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_001 = (
        "com.nvidia.simready.VG.001",
        "0.1.0",
        "at-least-one-imageable-geometry",
        "Assets must contain at least one Imageable Geometry",
        "visualization/geometry/requirements/at-least-one-imageable-geometry.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    VG_029 = (
        "com.nvidia.simready.VG.029",
        "0.1.0",
        "usdgeom-mesh-winding-order",
        "The winding order of faces in a mesh must correctly represent the orientation (front/back) of the face.",
        "visualization/geometry/requirements/usdgeom-mesh-winding-order.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_020 = (
        "com.nvidia.simready.VG.020",
        "0.1.0",
        "usdgeom-pointbased-points-precision",
        "The values of `points` must not exceed the limit at which a given precision can be represented using 32-bit floats.",
        "visualization/geometry/requirements/usdgeom-pointbased-points-precision.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_019 = (
        "com.nvidia.simready.VG.019",
        "0.1.0",
        "usdgeom-mesh-zero-area",
        "Faces should have non-zero area.Faces where all vertices are co-linear or coincident waste memory and can cause rendering artifacts.",
        "visualization/geometry/requirements/usdgeom-mesh-zero-area.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_027 = (
        "com.nvidia.simready.VG.027",
        "0.1.0",
        "usdgeom-mesh-normals-exist",
        "All non-subdivided meshes must have normals.",
        "visualization/geometry/requirements/usdgeom-mesh-normals-exist.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_008 = (
        "com.nvidia.simready.VG.008",
        "0.1.0",
        "usdgeom-mesh-coincident",
        "Meshes should not share the exact same space",
        "visualization/geometry/requirements/usdgeom-mesh-coincident.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_003 = (
        "com.nvidia.simready.VG.003",
        "0.1.0",
        "usdgeom-mesh-internal-geometry",
        "Only include geometry that contributes to visualization or simulation",
        "visualization/geometry/requirements/usdgeom-mesh-internal-geometry.html",
        "open-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_022 = (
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
    )
    
    VG_016 = (
        "com.nvidia.simready.VG.016",
        "0.1.0",
        "usdgeom-mesh-colocated-points",
        "Each vertex position should be unique",
        "visualization/geometry/requirements/usdgeom-mesh-colocated-points.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_025 = (
        "com.nvidia.simready.VG.025",
        "0.1.0",
        "asset-origin-positioning",
        "Geometry shall be defined as such that the asset is correctly positioned and oriented at the origin (0,0,0).",
        "visualization/geometry/requirements/asset-origin-positioning.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    VG_009 = (
        "com.nvidia.simready.VG.009",
        "0.1.0",
        "usdgeom-mesh-primvar-indexing",
        "Use indexed primvars when values are repeated",
        "visualization/geometry/requirements/usdgeom-mesh-primvar-indexing.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_005 = (
        "com.nvidia.simready.VG.005",
        "0.1.0",
        "usdgeom-boundable-size",
        "Meshes should maintain appropriate scale and boundary volumes",
        "visualization/geometry/requirements/usdgeom-boundable-size.html",
        "rtx",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VG_026 = (
        "com.nvidia.simready.VG.026",
        "0.1.0",
        "asset-pivot-placement",
        "The pivot point of an asset should be positioned logically: at the center of the object\u0027s base for ground plane objects, and at the center of rotation for objects that rotate around specific points.",
        "visualization/geometry/requirements/asset-pivot-placement.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_MESH_001 = (
        "com.nvidia.simready.VG.MESH.001",
        "0.1.0",
        "geom-shall-be-mesh",
        "All geometry shall be represented as non-subdivided mesh primitives using the UsdGeomMesh schema.",
        "visualization/geometry/requirements/geom-shall-be-mesh.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    VG_028 = (
        "com.nvidia.simready.VG.028",
        "0.1.0",
        "usdgeom-mesh-normals-must-be-valid",
        "Mesh normals values must be valid to produce correct shading.",
        "visualization/geometry/requirements/usdgeom-mesh-normals-must-be-valid.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VG_021 = (
        "com.nvidia.simready.VG.021",
        "0.1.0",
        "usdgeom-mesh-triangulation",
        "Meshes must be triangulated for optimal rendering performance and compatibility when considering automatic collider creation (convex-hull, convex-decomposition, etc...). Triangulating mesh will provide predictable results versus n-gons.",
        "visualization/geometry/requirements/usdgeom-mesh-triangulation.html",
        "core-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    

class MaterialsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the Materials capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    VM_PS_001 = (
        "com.nvidia.simready.VM.PS.001",
        "0.1.0",
        "material-preview-surface",
        "Material attributes must comply with the UsdPreviewSurface specification to ensure consistent rendering and viewer compatibility.",
        "visualization/materials/requirements/material-preview-surface.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VM_BIND_001 = (
        "com.nvidia.simready.VM.BIND.001",
        "0.1.0",
        "material-bind-scope",
        "Material bindings must use appropriate scope to ensure proper material assignment and inheritance.",
        "visualization/materials/requirements/material-bind-scope.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VM_TEX_002 = (
        "com.nvidia.simready.VM.TEX.002",
        "0.1.0",
        "material-texture-colorspace",
        "Each PBR texture channel must use the correct color space.",
        "visualization/materials/requirements/material-texture-colorspace.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VM_BIND_002 = (
        "com.nvidia.simready.VM.BIND.002",
        "0.1.0",
        "material-shader-inputs",
        "Shader inputs must have correct types matching their shader specification to ensure proper material behavior and prevent runtime errors.",
        "visualization/materials/requirements/material-shader-inputs.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VM_MDL_001 = (
        "com.nvidia.simready.VM.MDL.001",
        "0.1.0",
        "material-mdl-source-asset",
        "MDL material source assets must be properly referenced and accessible to ensure material loading and rendering.",
        "visualization/materials/requirements/material-mdl-source-asset.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VM_MDL_002 = (
        "com.nvidia.simready.VM.MDL.002",
        "0.1.0",
        "material-mdl-schema",
        "MDL Shaders must standard OpenUSD shader source attributes to ensure compatibility.",
        "visualization/materials/requirements/material-mdl-schema.html",
        "kit-107+",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    VM_TEX_001 = (
        "com.nvidia.simready.VM.TEX.001",
        "0.1.0",
        "material-texture-maxsize",
        "Texture dimensions must not exceed 16,384 pixels on either axis to ensure optimal performance and memory usage in simulation environments.",
        "visualization/materials/requirements/material-texture-maxsize.html",
        "open-usd",
        None,
        (
            "performance",
        ),
        (),
    )
    
    VM_MAT_001 = (
        "com.nvidia.simready.VM.MAT.001",
        "0.1.0",
        "material-assignment",
        "Each renderable GPrim must have a computed material bound to it",
        "visualization/materials/requirements/material-assignment.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class HierarchyRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the Hierarchy capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    HI_003 = (
        "com.nvidia.simready.HI.003",
        "0.1.0",
        "root-is-xformable",
        "The root prim of a hierarchy must be transformable, meaning its\u0027 prim type must inherit from UsdGeomXformable and be capable of receiving transform operations.",
        "hierarchy/requirements/root-is-xformable.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    HI_006 = (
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
    )
    
    HI_001 = (
        "com.nvidia.simready.HI.001",
        "0.1.0",
        "hierarchy-has-root",
        "All prims in the hierarchy must be direct or indirect descendents of a single root root prim, preventing scattered or disconnected Xform hierarchies.",
        "hierarchy/requirements/hierarchy-has-root.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    HI_005 = (
        "com.nvidia.simready.HI.005",
        "0.1.0",
        "xform-common-api-usage",
        "Transformations (translate, rotate, scale, pivot) on prims that are intended to be translated, rotated or scaled by users (e.g. the root prim of an asset) should conform to the UsdGeomXformCommonAPI.",
        "hierarchy/requirements/xform-common-api-usage.html",
        "core-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    HI_002 = (
        "com.nvidia.simready.HI.002",
        "0.1.0",
        "exclusive-xform-parent-for-usdgeom",
        "Every UsdGeomGprim must have a parent Xform with specific transform operations and hierarchy constraints.",
        "hierarchy/requirements/exclusive-xform-parent-for-usdgeom.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    HI_008 = (
        "com.nvidia.simready.HI.008",
        "0.1.0",
        "logical-geometry-grouping",
        "Geometry should be grouped under parent Xforms in a way that is logical for the object\u0027s structure and intended use in layouts or simulations.",
        "hierarchy/requirements/logical-geometry-grouping.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
    )
    
    HI_004 = (
        "com.nvidia.simready.HI.004",
        "0.1.0",
        "stage-has-default-prim",
        "Stage must specify a default prim to define the root entry point.",
        "hierarchy/requirements/stage-has-default-prim.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    HI_010 = (
        "com.nvidia.simready.HI.010",
        "0.1.0",
        "undefined-prims",
        "Assets must not contain undefined prims (overs)",
        "hierarchy/requirements/undefined-prims.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    HI_007 = (
        "com.nvidia.simready.HI.007",
        "0.1.0",
        "dummy-requirement",
        "This is a placeholder requirement to maintain sequential numbering in the hierarchy requirements.",
        "hierarchy/requirements/dummy-requirement.html",
        "other",
        None,
        (
            "unknown",
        ),
        (),
    )
    
    HI_009 = (
        "com.nvidia.simready.HI.009",
        "0.1.0",
        "kinematic-chain-hierarchy",
        "For assets (e.g., a robot with multiple articulated joints), the hierarchy should reflect the kinematic chain, with appropriate Xforms for each transformable link.",
        "hierarchy/requirements/kinematic-chain-hierarchy.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    

class SemanticLabelsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the SemanticLabels capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    SL_NV_002 = (
        "com.nvidia.simready.SL.NV.002",
        "0.1.0",
        "semantic-label-time",
        "Semantic label attributes must not contain time samples",
        "semantic_labels/requirements/semantic-label-time.html",
        "rtx",
        None,
        (
            "limitation",
        ),
        (),
    )
    
    SL_003 = (
        "com.nvidia.simready.SL.003",
        "0.1.0",
        "semantic-label-schema",
        "Semantic labels must use the SemanticsLabelsAPI schema",
        "semantic_labels/requirements/semantic-label-schema.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    SL_QCODE_001 = (
        "com.nvidia.simready.SL.QCODE.001",
        "0.1.0",
        "semantic-label-qcode-valid",
        "If the Wikidata ontology is used, Q-Codes must be valid, properly formatted, and retrievable from wikidata.org",
        "semantic_labels/requirements/semantic-label-qcode-valid.html",
        "omniverse",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    SL_001 = (
        "com.nvidia.simready.SL.001",
        "0.1.0",
        "semantic-label-capability",
        "All geometry prims must be semantically labeled.",
        "semantic_labels/requirements/semantic-label-capability.html",
        "core-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class ColliderApproximationsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the ColliderApproximations capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    COL_001 = (
        "com.nvidia.simready.COL.001",
        "0.1.0",
        "collider-approximation-sdf",
        "Every mesh collider (Mesh prim with USDPhysics.CollisionAPI and USDPhysics.MeshCollisionAPI) must have an SDF (Signed Distance Field) approximation for efficient collision detection.",
        "physics_bodies/physics_colliders/requirements/collider-approximation-sdf.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class PhysicsGraspableRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PhysicsGraspable capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    GSP_001 = (
        "com.nvidia.simready.GSP.001",
        "0.1.0",
        "graspable-vector-line",
        "In order for an asset to be considered graspable, an asset must have at least 1 line object defined within the asset. A line is at least 2 points in space, and this line must intersect the asset that needs to be grasped by the robotic grippers.",
        "physics_bodies/physics_graspable/requirements/graspable-vector-line.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class PhysicsMaterialsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PhysicsMaterials capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    PMT_001 = (
        "com.nvidia.simready.PMT.001",
        "0.1.0",
        "collider-material-binding",
        "Every collider (prim with PhysicsCollisionAPI) must have a material:binding:physics relationship to a physics material.",
        "physics_bodies/physics_materials/requirements/collider-material-binding.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class PhysicsRigidBodiesRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PhysicsRigidBodies capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    RB_005 = (
        "com.nvidia.simready.RB.005",
        "0.1.0",
        "rigid-body-no-instancing",
        "Rigid bodies cannot be part of a scene graph instance.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-no-instancing.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_001 = (
        "com.nvidia.simready.RB.001",
        "0.1.0",
        "rigid-body-capability",
        "Assets must contain at least one rigid body",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    RB_007 = (
        "com.nvidia.simready.RB.007",
        "0.1.0",
        "rigid-body-mass",
        "Rigid bodies _or_ their descendant collision shapes must have a mass specification.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-mass.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
    )
    
    PHYSX_COL_002 = (
        "com.nvidia.simready.PHYSX.COL.002",
        "0.1.0",
        "physx-collider-mesh",
        "MeshCollisionAPI may only be applied to a UsdGeom Mesh or to a prim that has PhysxMeshMergeCollisionAPI. CollisionAPI is required whenever MeshCollisionAPI is applied.",
        "physics_bodies/physics_rigid_bodies/requirements/physx-collider-mesh.html",
        "physx",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_011 = (
        "com.nvidia.simready.RB.011",
        "0.1.0",
        "nested-rigid-body-mass",
        "Every rigid body must have a valid (positive) `physics:mass` on itself or on at least one of its child colliders. Nested rigid body subtrees are excluded from the traversal. Negative mass is always a failure.",
        "physics_bodies/physics_rigid_bodies/requirements/nested-rigid-body-mass.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
    )
    
    PHYSX_COL_001 = (
        "com.nvidia.simready.PHYSX.COL.001",
        "0.1.0",
        "physx-collider-capability",
        "CollisionAPI may only be applied to a UsdGeom Gprim or to an Xform that has PhysxMeshMergeCollisionAPI and whose collisionmeshes collection includes at least one Gprim.",
        "physics_bodies/physics_rigid_bodies/requirements/physx-collider-capability.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    RB_COL_002 = (
        "com.nvidia.simready.RB.COL.002",
        "0.1.0",
        "mesh-collision-api",
        "**UsdPhysicsMeshCollisionAPI** may only be applied to **UsdGeom.Mesh** prims, and any prim with MeshCollisionAPI must also have **UsdPhysicsCollisionAPI** applied.",
        "physics_bodies/physics_rigid_bodies/requirements/mesh-collision-api.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_008 = (
        "com.nvidia.simready.RB.008",
        "0.1.0",
        "rigid-body-detailed-mass",
        "Rigid bodies _or_ their descendent collision shapes may have detailed mass properties including density, center of mass, and inertia tensor. When authored, these detailed mass properties must be internally consistent (see [Validation](#validation)).",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-detailed-mass.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
    )
    
    RB_006 = (
        "com.nvidia.simready.RB.006",
        "0.1.0",
        "rigid-body-no-nesting",
        "Rigid bodies can not be nested unless xformOp reset xform stack is used.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-no-nesting.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_009 = (
        "com.nvidia.simready.RB.009",
        "0.1.0",
        "rigid-body-schema-no-skew-matrix",
        "Rigid bodies have to be UsdGeomXformable prims without skew matrix.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-schema-no-skew-matrix.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_010 = (
        "com.nvidia.simready.RB.010",
        "0.1.0",
        "invisible-collision-mesh-has-purpose-guide",
        "Invisible collision meshes must have their purpose attribute set to \u0027guide\u0027 to be properly excluded from rendering.",
        "physics_bodies/physics_rigid_bodies/requirements/invisible-collision-mesh-has-purpose-guide.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    RB_COL_003 = (
        "com.nvidia.simready.RB.COL.003",
        "0.1.0",
        "collider-mesh",
        "The Mesh Collision API can only be assigned to Mesh Prims.",
        "physics_bodies/physics_rigid_bodies/requirements/collider-mesh.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_012 = (
        "com.nvidia.simready.RB.012",
        "0.1.0",
        "rigid-body-no-nesting-without-joint",
        "Rigid bodies should not be nested unless they are connected by a joint.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-no-nesting-without-joint.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_MB_001 = (
        "com.nvidia.simready.RB.MB.001",
        "0.1.0",
        "rigid-body-multibody-capability",
        "Assets must contain at least two rigid bodies",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-multibody-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    RB_COL_001 = (
        "com.nvidia.simready.RB.COL.001",
        "0.1.0",
        "collider-capability",
        "Colliding Gprims must apply the Collision API.",
        "physics_bodies/physics_rigid_bodies/requirements/collider-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    RB_COL_004 = (
        "com.nvidia.simready.RB.COL.004",
        "0.1.0",
        "collider-non-uniform-scale",
        "The collision shape scale must be uniform for the following geometries: Sphere, Capsule, Cylinder, Cone \u0026 Points.",
        "physics_bodies/physics_rigid_bodies/requirements/collider-non-uniform-scale.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    RB_013 = (
        "com.nvidia.simready.RB.013",
        "0.1.0",
        "rigid-body-collider",
        "Enabled rigid bodies must have collision geometry.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-collider.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
    )
    
    RB_003 = (
        "com.nvidia.simready.RB.003",
        "0.1.0",
        "rigid-body-schema-application",
        "Rigid bodies have to be UsdGeomXformable prims.",
        "physics_bodies/physics_rigid_bodies/requirements/rigid-body-schema-application.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    

class PhysicsJointsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PhysicsJoints capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    JT_ART_002 = (
        "com.nvidia.simready.JT.ART.002",
        "0.1.0",
        "articulation-no-nesting",
        "Articulation roots cannot be nested.",
        "physics_bodies/physics_joints/requirements/articulation-no-nesting.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    JT_ART_004 = (
        "com.nvidia.simready.JT.ART.004",
        "0.1.0",
        "articulation-not-on-static-body",
        "Articulations are not allowed on static bodies.",
        "physics_bodies/physics_joints/requirements/articulation-not-on-static-body.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    JT_001 = (
        "com.nvidia.simready.JT.001",
        "0.1.0",
        "joint-capability",
        "Rigid bodies which are not free floating should be connected using joints.",
        "physics_bodies/physics_joints/requirements/joint-capability.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    JT_ART_001 = (
        "com.nvidia.simready.JT.ART.001",
        "0.1.0",
        "articulation",
        "For stable and fast simulations of kinematic chains, an asset should define an articulation.",
        "physics_bodies/physics_joints/requirements/articulation.html",
        "open-usd",
        None,
        (
            "high-quality",
        ),
        (),
    )
    
    JT_ART_003 = (
        "com.nvidia.simready.JT.ART.003",
        "0.1.0",
        "articulation-not-on-kinematic-body",
        "Articulations are not allowed on kinematic bodies.",
        "physics_bodies/physics_joints/requirements/articulation-not-on-kinematic-body.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    JT_003 = (
        "com.nvidia.simready.JT.003",
        "0.1.0",
        "joint-no-multiple-body-targets",
        "Body0 and Body1 relationships must not have more than one target.",
        "physics_bodies/physics_joints/requirements/joint-no-multiple-body-targets.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    JT_002 = (
        "com.nvidia.simready.JT.002",
        "0.1.0",
        "joint-body-target-exists",
        "Targets set to Body0 and Body1 relationships must exist.",
        "physics_bodies/physics_joints/requirements/joint-body-target-exists.html",
        "open-usd",
        None,
        (
            "correctness",
        ),
        (),
    )
    

class PhysicsDrivenJointsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the PhysicsDrivenJoints capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    DJ_009 = (
        "com.nvidia.simready.DJ.009",
        "0.1.0",
        "robot-schema-links-exist",
        "Robot schema links must exist and be properly connected to joints for kinematic chain definition.",
        "physics_bodies/physics_driven_joints/requirements/robot-schema-links-exist.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_006 = (
        "com.nvidia.simready.DJ.006",
        "0.1.0",
        "drive-joint-value-reasonable",
        "Drive joint parameters must be within reasonable ranges for stable simulation. The joint parameters should not be excessively big and should be natural numbers.",
        "physics_bodies/physics_driven_joints/requirements/drive-joint-value-reasonable.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_008 = (
        "com.nvidia.simready.DJ.008",
        "0.1.0",
        "robot-schema-joint-exist",
        "Robot schema joints must exist and be properly defined for Isaac Sim integration.",
        "physics_bodies/physics_driven_joints/requirements/robot-schema-joint-exist.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_001 = (
        "com.nvidia.simready.DJ.001",
        "0.1.0",
        "physics-drive-and-joint-state",
        "Validate that each driven joint has correct drive configuration and joint state, including required limits and consistency checks against the current joint state values.",
        "physics_bodies/physics_driven_joints/requirements/physics-drive-and-joint-state.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_007 = (
        "com.nvidia.simready.DJ.007",
        "0.1.0",
        "mimic-api-check",
        "Mimic API configuration must be properly validated for coordinated joint motion.",
        "physics_bodies/physics_driven_joints/requirements/mimic-api-check.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_011 = (
        "com.nvidia.simready.DJ.011",
        "0.1.0",
        "no-articulation-loops",
        "The articulation must have no loops and at most one joint between any two bodies. Only joints that participate in the articulation are checked; joints with `physics:excludeFromArticulation = true` are ignored.",
        "physics_bodies/physics_driven_joints/requirements/no-articulation-loops.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_002 = (
        "com.nvidia.simready.DJ.002",
        "0.1.0",
        "joint-has-joint-state-api",
        "Driven joints must implement proper joint state API for simulation state management.",
        "physics_bodies/physics_driven_joints/requirements/joint-has-joint-state-api.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_010 = (
        "com.nvidia.simready.DJ.010",
        "0.1.0",
        "check-robot-relationships",
        "Robot joint and link relationships must be validated for proper kinematic tree structure.",
        "physics_bodies/physics_driven_joints/requirements/check-robot-relationships.html",
        "other",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_004 = (
        "com.nvidia.simready.DJ.004",
        "0.1.0",
        "physics-joint-has-drive-or-mimic-api",
        "PhysX driven joints must implement drive API or mimic functionality for controlled motion.",
        "physics_bodies/physics_driven_joints/requirements/physics-joint-has-drive-or-mimic-api.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_005 = (
        "com.nvidia.simready.DJ.005",
        "0.1.0",
        "physics-joint-max-velocity",
        "PhysX driven joints must have appropriate maximum velocity limits configured.",
        "physics_bodies/physics_driven_joints/requirements/physics-joint-max-velocity.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    DJ_003 = (
        "com.nvidia.simready.DJ.003",
        "0.1.0",
        "joint-has-correct-transform-and-state",
        "Driven joints must maintain correct transform relationships and state consistency.",
        "physics_bodies/physics_driven_joints/requirements/joint-has-correct-transform-and-state.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    

class BaseArticulationRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the BaseArticulation capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    BA_002 = (
        "com.nvidia.simready.BA.002",
        "0.1.0",
        "non-adjacent-collision-meshes-do-not-clash",
        "Collision meshes on non-adjacent links in the articulation hierarchy must not overlap or intersect.",
        "physics_bodies/base_articulation/requirements/non-adjacent-collision-meshes-do-not-clash.html",
        "physx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    BA_001 = (
        "com.nvidia.simready.BA.001",
        "0.1.0",
        "has-articulation-root",
        "An articulated USD stage must contain exactly one prim with the\nUsdPhysicsArticulationRootAPI applied.",
        "physics_bodies/base_articulation/requirements/has-articulation-root.html",
        "open-usd",
        None,
        (
            "essential",
        ),
        (),
    )
    

class NonvisualMaterialsRequirements(Requirement, Enum):
    """
    An enumeration of all requirements for the NonvisualMaterials capability.

    .. deprecated:: 0.2.0
        Use :class:`Requirements` instead.
    """
    # Validators are Sphinx-only metadata today; generated enums intentionally keep validator as None.
    NVM_004 = (
        "com.nvidia.simready.NVM.004",
        "0.1.0",
        "material-binding",
        "Attributes must be on bound materials",
        "nonvisual_sensors/nonvisual_materials/requirements/material-binding.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    NVM_002 = (
        "com.nvidia.simready.NVM.002",
        "0.1.0",
        "material-base",
        "Materials must specify a base material type",
        "nonvisual_sensors/nonvisual_materials/requirements/material-base.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    NVM_003 = (
        "com.nvidia.simready.NVM.003",
        "0.1.0",
        "material-coating",
        "Materials must specify surface coating",
        "nonvisual_sensors/nonvisual_materials/requirements/material-coating.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    NVM_001 = (
        "com.nvidia.simready.NVM.001",
        "0.1.0",
        "material-attributes",
        "Materials must specify additional \"non-visual\" material attributes",
        "nonvisual_sensors/nonvisual_materials/requirements/material-attributes.html",
        "rtx",
        None,
        (
            "essential",
        ),
        (),
    )
    
    NVM_006 = (
        "com.nvidia.simready.NVM.006",
        "0.1.0",
        "material-time",
        "Properties must not be time-varying",
        "nonvisual_sensors/nonvisual_materials/requirements/material-time.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
    )
    
    NVM_005 = (
        "com.nvidia.simready.NVM.005",
        "0.1.0",
        "material-consistency",
        "Properties must be consistent with visual materials",
        "nonvisual_sensors/nonvisual_materials/requirements/material-consistency.html",
        "rtx",
        None,
        (
            "correctness",
        ),
        (),
    )
    


class Capabilities(Capability, Enum):
    """
    An enumeration of all capabilities.
    """
    PACKAGING_CORE_V1_0_0 = (
        "com.nvidia.simready.packaging_core",
        "1.0.0",
        "packaging/packaging_core/capability-packaging_core.html",
        [
            Requirements.PKG_HASH_001,
            Requirements.PKG_META_001,
            Requirements.PKG_DEF_001,
        ],
    )
    CONFORMANCE_METADATA_V1_0_0 = (
        "com.nvidia.simready.conformance_metadata",
        "1.0.0",
        "packaging/conformance_metadata/capability-conformance_metadata.html",
        [
            Requirements.PKG_CONF_002,
            Requirements.PKG_CONF_001,
        ],
    )
    PACKAGING_INTROSPECTION_V1_0_0 = (
        "com.nvidia.simready.packaging_introspection",
        "1.0.0",
        "packaging/packaging_introspection/capability-packaging_introspection.html",
        [
            Requirements.PKG_BOM_001,
        ],
    )
    NAMING_PATHS_V1_0_0 = (
        "com.nvidia.simready.naming_paths",
        "1.0.0",
        "core/naming_paths/capability-naming_paths.html",
        [
            Requirements.NP_006,
            Requirements.NP_001,
            Requirements.NP_007,
            Requirements.NP_002,
            Requirements.NP_008,
            Requirements.NP_004,
            Requirements.NP_003,
            Requirements.NP_005,
        ],
    )
    UNITS_V1_0_0 = (
        "com.nvidia.simready.units",
        "1.0.0",
        "core/units/capability-units.html",
        [
            Requirements.UN_003,
            Requirements.UN_001,
            Requirements.UN_004,
            Requirements.UN_002,
            Requirements.UN_006,
            Requirements.UN_007,
            Requirements.UN_005,
        ],
    )
    ATOMIC_ASSET_V1_0_0 = (
        "com.nvidia.simready.atomic_asset",
        "1.0.0",
        "core/atomic_asset/capability-atomic_asset.html",
        [
            Requirements.AA_002,
            Requirements.AA_OV_001,
            Requirements.AA_001,
        ],
    )
    SIM_READY_V1_0_0 = (
        "com.nvidia.simready.sim_ready",
        "1.0.0",
        "core/sim_ready/capability-sim_ready.html",
        [
            Requirements.SR_001,
            Requirements.SR_002,
        ],
    )
    GEOMETRY_V1_0_0 = (
        "com.nvidia.simready.geometry",
        "1.0.0",
        "visualization/geometry/capability-geometry.html",
        [
            Requirements.VG_018,
            Requirements.VG_014,
            Requirements.VG_013,
            Requirements.VG_007,
            Requirements.VG_012,
            Requirements.VG_006,
            Requirements.VG_017,
            Requirements.VG_004,
            Requirements.VG_002,
            Requirements.VG_RTX_001,
            Requirements.VG_024,
            Requirements.VG_015,
            Requirements.VG_010,
            Requirements.VG_011,
            Requirements.VG_023,
            Requirements.VG_001,
            Requirements.VG_029,
            Requirements.VG_020,
            Requirements.VG_019,
            Requirements.VG_027,
            Requirements.VG_008,
            Requirements.VG_003,
            Requirements.VG_022_V0_1_0,
            Requirements.VG_016,
            Requirements.VG_025,
            Requirements.VG_009,
            Requirements.VG_005,
            Requirements.VG_026,
            Requirements.VG_MESH_001,
            Requirements.VG_028,
            Requirements.VG_021,
        ],
    )
    MATERIALS_V1_0_0 = (
        "com.nvidia.simready.materials",
        "1.0.0",
        "visualization/materials/capability-materials.html",
        [
            Requirements.VM_PS_001,
            Requirements.VM_BIND_001,
            Requirements.VM_TEX_002,
            Requirements.VM_BIND_002,
            Requirements.VM_MDL_001,
            Requirements.VM_MDL_002,
            Requirements.VM_TEX_001,
            Requirements.VM_MAT_001,
        ],
    )
    HIERARCHY_V1_0_0 = (
        "com.nvidia.simready.hierarchy",
        "1.0.0",
        "hierarchy/capability-hierarchy.html",
        [
            Requirements.HI_003,
            Requirements.HI_006_V0_1_0,
            Requirements.HI_001,
            Requirements.HI_005,
            Requirements.HI_002,
            Requirements.HI_008,
            Requirements.HI_004,
            Requirements.HI_010,
            Requirements.HI_007,
            Requirements.HI_009,
        ],
    )
    SEMANTIC_LABELS_V1_0_0 = (
        "com.nvidia.simready.semantic_labels",
        "1.0.0",
        "semantic_labels/capability-semantic_labels.html",
        [
            Requirements.SL_NV_002,
            Requirements.SL_003,
            Requirements.SL_QCODE_001,
            Requirements.SL_001,
        ],
    )
    COLLIDER_APPROXIMATIONS_V1_0_0 = (
        "com.nvidia.simready.collider_approximations",
        "1.0.0",
        "physics_bodies/physics_colliders/capability-collider_approximations.html",
        [
            Requirements.COL_001,
        ],
    )
    PHYSICS_GRASPABLE_V1_0_0 = (
        "com.nvidia.simready.physics_graspable",
        "1.0.0",
        "physics_bodies/physics_graspable/capability-physics_graspable.html",
        [
            Requirements.GSP_001,
        ],
    )
    PHYSICS_MATERIALS_V1_0_0 = (
        "com.nvidia.simready.physics_materials",
        "1.0.0",
        "physics_bodies/physics_materials/capability-physics_materials.html",
        [
            Requirements.PMT_001,
        ],
    )
    PHYSICS_RIGID_BODIES_V1_0_0 = (
        "com.nvidia.simready.physics_rigid_bodies",
        "1.0.0",
        "physics_bodies/physics_rigid_bodies/capability-physics_rigid_bodies.html",
        [
            Requirements.RB_005,
            Requirements.RB_001,
            Requirements.RB_007,
            Requirements.PHYSX_COL_002,
            Requirements.RB_011,
            Requirements.PHYSX_COL_001,
            Requirements.RB_COL_002,
            Requirements.RB_008,
            Requirements.RB_006,
            Requirements.RB_009,
            Requirements.RB_010,
            Requirements.RB_COL_003,
            Requirements.RB_012,
            Requirements.RB_MB_001,
            Requirements.RB_COL_001,
            Requirements.RB_COL_004,
            Requirements.RB_013,
            Requirements.RB_003,
        ],
    )
    PHYSICS_JOINTS_V1_0_0 = (
        "com.nvidia.simready.physics_joints",
        "1.0.0",
        "physics_bodies/physics_joints/capability-physics_joints.html",
        [
            Requirements.JT_ART_002,
            Requirements.JT_ART_004,
            Requirements.JT_001,
            Requirements.JT_ART_001,
            Requirements.JT_ART_003,
            Requirements.JT_003,
            Requirements.JT_002,
        ],
    )
    PHYSICS_DRIVEN_JOINTS_V1_0_0 = (
        "com.nvidia.simready.physics_driven_joints",
        "1.0.0",
        "physics_bodies/physics_driven_joints/capability-physics_driven_joints.html",
        [
            Requirements.DJ_009,
            Requirements.DJ_006,
            Requirements.DJ_008,
            Requirements.DJ_001,
            Requirements.DJ_007,
            Requirements.DJ_011,
            Requirements.DJ_002,
            Requirements.DJ_010,
            Requirements.DJ_004,
            Requirements.DJ_005,
            Requirements.DJ_003,
        ],
    )
    BASE_ARTICULATION_V1_0_0 = (
        "com.nvidia.simready.base_articulation",
        "1.0.0",
        "physics_bodies/base_articulation/capability-base-articulation.html",
        [
            Requirements.BA_002,
            Requirements.BA_001,
        ],
    )
    NONVISUAL_MATERIALS_V1_0_0 = (
        "com.nvidia.simready.nonvisual_materials",
        "1.0.0",
        "nonvisual_sensors/nonvisual_materials/capability-nonvisual_materials.html",
        [
            Requirements.NVM_004,
            Requirements.NVM_002,
            Requirements.NVM_003,
            Requirements.NVM_001,
            Requirements.NVM_006,
            Requirements.NVM_005,
        ],
    )
    # Aliases for latest values
    PACKAGING_CORE = PACKAGING_CORE_V1_0_0
    CONFORMANCE_METADATA = CONFORMANCE_METADATA_V1_0_0
    PACKAGING_INTROSPECTION = PACKAGING_INTROSPECTION_V1_0_0
    NAMING_PATHS = NAMING_PATHS_V1_0_0
    UNITS = UNITS_V1_0_0
    ATOMIC_ASSET = ATOMIC_ASSET_V1_0_0
    SIM_READY = SIM_READY_V1_0_0
    GEOMETRY = GEOMETRY_V1_0_0
    MATERIALS = MATERIALS_V1_0_0
    HIERARCHY = HIERARCHY_V1_0_0
    SEMANTIC_LABELS = SEMANTIC_LABELS_V1_0_0
    COLLIDER_APPROXIMATIONS = COLLIDER_APPROXIMATIONS_V1_0_0
    PHYSICS_GRASPABLE = PHYSICS_GRASPABLE_V1_0_0
    PHYSICS_MATERIALS = PHYSICS_MATERIALS_V1_0_0
    PHYSICS_RIGID_BODIES = PHYSICS_RIGID_BODIES_V1_0_0
    PHYSICS_JOINTS = PHYSICS_JOINTS_V1_0_0
    PHYSICS_DRIVEN_JOINTS = PHYSICS_DRIVEN_JOINTS_V1_0_0
    BASE_ARTICULATION = BASE_ARTICULATION_V1_0_0
    NONVISUAL_MATERIALS = NONVISUAL_MATERIALS_V1_0_0