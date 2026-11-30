# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: LicenseRef-NvidiaProprietary
#
# NVIDIA CORPORATION, its affiliates and licensors retain all intellectual
# property and proprietary rights in and to this material, related
# documentation and any modifications thereto. Any use, reproduction,
# disclosure or distribution of this material and related documentation
# without an express license agreement from NVIDIA CORPORATION or
# its affiliates is strictly prohibited.

__all__ = [
    "AddAnimationPosePrimHandler",
    "AddWaypointsRelPrimHandler",
    "ApplyDigitalHumanAPIPrimHandler",
    "DeleteBlendShapesPrimHandler",
    "HumanConfig",
    "HumanAssetHandler",
]

import logging

logger = logging.getLogger(__name__)

import MegaSchema
from omni.cip.core.base import BasePrimHandler, CollectionType, resolved_prim
from omni.cip.core.common import Utils
from omni.cip.core.common.constants import SIMREADY, VALIDATOR
from omni.cip.core.common.prim_handlers import (
    BehaviorAPIPrimHandler,
    ExtentPrimHandler,
    FallbackMaterialPrimHandler,
    GeomSubsetFamilyNamePrimHandler,
    GroundTruthPrimHandler,
    KindPrimHandler,
    MaterialBindingAPIPrimHandler,
    NonVisualSensorPrimHandler,
    ReferenceNonvisualMatPrimHandler,
    RemovePhysicsScenePrimHandler,
    ResetTransformPrimHandler,
    RetargetSkelPrimHandler,
    SemanticsAPIPrimHandler,
    SkelBindingAPIPrimHandler,
    UsdLuxSchemaPrimHandler,
)
from omni.cip.core.reference.asset_handlers import PassThruRuntimeAsset, ReferencePassThruAssetHandler
from pxr import Kind, Sdf, Usd, UsdSkel

from ..config import MegaConfig
from ..prim_handlers import AddBehaviorCollisionPrimHandler


class ApplyDigitalHumanAPIPrimHandler(BasePrimHandler):
    """Apply MegaDHAPI schema and initial attributes to the default prim."""

    def can_handle(self, prim: Usd.Prim) -> bool:
        return prim == self.default_prim

    async def process(self, prim: Usd.Prim) -> None:
        logger.info(f"Applying MegaDHAPI on default prim: {prim}")
        dh_api = MegaSchema.MegaDHAPI.Apply(prim)  # type: ignore
        dh_api.CreateCommandAttr().Set("")
        dh_api.CreateMovementSpeedAttr().Set(-1)


class DeleteBlendShapesPrimHandler(BasePrimHandler):
    """Remove all BlendShape prims and rewrite any relationships that targeted them."""

    def __init__(self, asset_handler) -> None:
        super().__init__(asset_handler)
        self._relationship_index: dict[Usd.Object, list[Usd.Relationship]] = {}

    @resolved_prim
    def can_handle(self, prim: Usd.Prim) -> bool:
        Utils.index_relationships(prim, lambda p: isinstance(p, Usd.Prim) and p.IsA(UsdSkel.BlendShape), self._relationship_index)
        return prim.IsA(UsdSkel.BlendShape)

    @resolved_prim
    async def process(self, prim: Usd.Prim) -> None:
        prim_path = prim.GetPath()
        for rel in self._relationship_index.get(prim, []):
            rel.SetTargets([t for t in rel.GetTargets() if t != prim_path])
        if not Utils.delete_or_deactivate_prim(prim):
            logger.warning(f"Could not remove prim {prim_path}")

    def reset(self) -> None:
        super().reset()
        self._relationship_index.clear()


class AddWaypointsRelPrimHandler(BasePrimHandler):
    """Create the waypoints relationship on the default prim."""

    def can_handle(self, prim: Usd.Prim) -> bool:
        return prim == self.default_prim

    async def process(self, prim: Usd.Prim) -> None:
        logger.info("Adding waypoints relationship")
        prim.CreateRelationship(SIMREADY.WAYPOINTS_NAME)


class AddAnimationPosePrimHandler(BasePrimHandler):
    """Create a BehaviorAgentOutputPose animation under each skeleton if absent."""

    @resolved_prim
    def can_handle(self, prim: Usd.Prim) -> bool:
        return prim.IsA(UsdSkel.Skeleton)

    @resolved_prim
    async def process(self, prim: Usd.Prim) -> None:
        stage: Usd.Stage = prim.GetStage()
        skel = UsdSkel.Skeleton(prim)
        skel_path: Sdf.Path = skel.GetPath()

        anim_prim_path = skel_path.AppendChild("BehaviorAgentOutputPose")
        if stage.GetPrimAtPath(anim_prim_path):
            logger.info(f"Anim already exists at {anim_prim_path}")
            return

        logger.info(f"Creating prim at {anim_prim_path}")
        anim = UsdSkel.Animation(UsdSkel.Animation.Define(stage, anim_prim_path))
        joints = skel.GetJointsAttr().Get()
        anim.CreateJointsAttr().Set(joints)

        translates, rotations, scales = UsdSkel.DecomposeTransforms(skel.GetRestTransformsAttr().Get())
        anim.CreateTranslationsAttr().Set(translates, Usd.TimeCode(0))
        anim.CreateRotationsAttr().Set(rotations, Usd.TimeCode(0))
        anim.CreateScalesAttr().Set(scales, Usd.TimeCode(0))

        binding: UsdSkel.BindingAPI = UsdSkel.BindingAPI.Apply(prim)
        binding.CreateAnimationSourceRel().SetTargets([anim_prim_path])


class HumanConfig(MegaConfig):
    """Mega Human Configuration"""

    collection_type: CollectionType = CollectionType.COLLECT
    flatten_input_stage: bool = True
    edit_stage_metrics: bool = True


class HumanAssetHandler(ReferencePassThruAssetHandler):

    def create_config(self, **kwargs) -> HumanConfig:
        """Return the Mega Human config initialized with kwargs

        :returns: `HumanConfig`
        """
        return HumanConfig(**kwargs)

    def initialize_validation_categories(self) -> None:
        """Initialize named categories like: omni:cip:enable, omni:cip:disable, omni:cip:warn with list of rules

        These named categories can be used like Asset Validator categories when specifying the list of rules to enable,
        disable, or warn in the config.toml

        RuntimeAssets will, by default, be validated using omni:cip:default
        To customize, rules can be registered against the namespace omni:cip:{name}, where {name} is the name of the Runtime Asset
        like: omni:cip:render:enable or omni:cip:sim:warn
        """
        # Enabled
        self.add_rule_to_category(VALIDATOR.ENABLE_CATEGORY, "MissingReferenceChecker")
        self.add_rule_to_category(VALIDATOR.ENABLE_CATEGORY, "OmniDefaultPrimChecker")
        self.add_rule_to_category(VALIDATOR.ENABLE_CATEGORY, "PedestrianCapabilityChecker")
        self.add_rule_to_category(VALIDATOR.ENABLE_CATEGORY, "PortableAssetPathChecker")
        self.add_rule_to_category(VALIDATOR.ENABLE_CATEGORY, "PrimEncapsulationChecker")
        self.add_rule_to_category(VALIDATOR.ENABLE_CATEGORY, "Mega:Material")

        # Warn
        # NOTE: dhGen generated assets may contain geomSubsets with materials with 0 opacity, to allow
        # "hiding" occluded faces in the render instead of deleting them.  This causes the
        # VisualSensorCapabilityChecker to fail because AVSimAssets require that geomSubsets that have
        # materials with opacity enabled be separate gPrims.  Per discussion with the dhGen team, the dhGen
        # preferences will in the near future provide an option to delete occluded faces, which will allow
        # this test to pass.  For now, we'll handle this as a warning.
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "GroundTruthCapabilityChecker")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "NonVisualSensorCapabilityChecker")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "VisualSensorCapabilityChecker")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Basic")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Omni:Geometry")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Omni:Material")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Omni:Physx")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Usd:Performance")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Usd:Physics")
        self.add_rule_to_category(VALIDATOR.WARN_CATEGORY, "Usd:Schema")

        # Disabled
        self.add_rule_to_category(VALIDATOR.DISABLE_CATEGORY, "OmniMaterialUsdPreviewSurfaceChecker")  # Coding Error
        self.add_rule_to_category(VALIDATOR.DISABLE_CATEGORY, "BackwardCompatibilityChecker")  # Crash
        self.add_rule_to_category(VALIDATOR.DISABLE_CATEGORY, "UsdAsciiPerformanceChecker")  # Unnecessary

    def register_prim_handlers(self) -> None:
        """Register prim handlers for Runtime Assets"""
        super().register_prim_handlers()

        # Root handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, ResetTransformPrimHandler(self))

        # UsdSchema handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, SkelBindingAPIPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, UsdLuxSchemaPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, GeomSubsetFamilyNamePrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, MaterialBindingAPIPrimHandler(self))

        # Kind/Extent handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, KindPrimHandler(self, asset_kind=Kind.Tokens.component))
        self.register_prim_handler(PassThruRuntimeAsset.name, ExtentPrimHandler(self))

        # Human handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, DeleteBlendShapesPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, ApplyDigitalHumanAPIPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, AddWaypointsRelPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, AddAnimationPosePrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, BehaviorAPIPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, RetargetSkelPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, AddBehaviorCollisionPrimHandler(self))

        # SimReady handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, GroundTruthPrimHandler(self, "Q5", "Human"))
        self.register_prim_handler(PassThruRuntimeAsset.name, FallbackMaterialPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, NonVisualSensorPrimHandler(self))
        # XXX GlassSplitPrimHandler is skipped for the above validator reason
        # self.register_prim_handler(PassThruRuntimeAsset.name, GlassSplitPrimHandler(self))

        # Legacy SimReady handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, ReferenceNonvisualMatPrimHandler(self))
        self.register_prim_handler(PassThruRuntimeAsset.name, SemanticsAPIPrimHandler(self))

        # Cleanup handlers
        self.register_prim_handler(PassThruRuntimeAsset.name, RemovePhysicsScenePrimHandler(self))
