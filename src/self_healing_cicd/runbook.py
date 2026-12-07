from __future__ import annotations

import re
from collections.abc import Hashable
from enum import StrEnum
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ApprovalMode(StrEnum):
    NONE = "none"
    REQUIRED = "required"


class ActionRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system: str
    risk: RiskLevel
    approval: ApprovalMode
    max_attempts: int = Field(ge=1)
    preconditions: list[str] = Field(min_length=1)

    @field_validator("system")
    @classmethod
    def validate_system_name(cls, value: str) -> str:
        if not _IDENTIFIER.fullmatch(value):
            raise ValueError("system must be a lowercase identifier")
        return value

    @field_validator("preconditions")
    @classmethod
    def validate_precondition_names(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("preconditions must not contain duplicates")
        if any(not _IDENTIFIER.fullmatch(name) for name in value):
            raise ValueError("preconditions must be lowercase identifiers")
        return value

    @model_validator(mode="after")
    def require_approval_for_elevated_risk(self) -> Self:
        if self.risk is not RiskLevel.LOW and self.approval is not ApprovalMode.REQUIRED:
            raise ValueError("medium- and high-risk actions must require approval")
        return self


class Runbook(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    actions: dict[str, ActionRule] = Field(min_length=1)

    @field_validator("actions")
    @classmethod
    def validate_action_names(cls, value: dict[str, ActionRule]) -> dict[str, ActionRule]:
        if any(not _IDENTIFIER.fullmatch(action_id) for action_id in value):
            raise ValueError("action names must be lowercase identifiers")
        return value

    @model_validator(mode="after")
    def protect_argo_rollback(self) -> Self:
        rollback = self.actions.get("rollback_argo_deployment")
        if rollback is not None and (
            rollback.system != "argo_cd"
            or rollback.risk not in {RiskLevel.MEDIUM, RiskLevel.HIGH}
            or rollback.approval is not ApprovalMode.REQUIRED
        ):
            raise ValueError("Argo CD rollback must require approval and be at least medium risk")
        return self
class RunbookLoadError(ValueError):
    pass
class UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        self.flatten_mapping(node)
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, Hashable):
                raise yaml.constructor.ConstructorError(
                    "while reading a mapping", node.start_mark,
                    "unhashable mapping key", key_node.start_mark,
                )
            if key in mapping:
                raise yaml.constructor.ConstructorError(
                    "while reading a mapping", node.start_mark,
                    "duplicate mapping key", key_node.start_mark,
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping

def load_runbook(path: Path) -> Runbook:
    try:
        document = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeySafeLoader)
    except (OSError, yaml.YAMLError) as exc:
        raise RunbookLoadError(f"Cannot read runbook at {path}: {exc}") from exc

    try:
        return Runbook.model_validate(document)
    except ValidationError as exc:
        raise RunbookLoadError(f"Invalid runbook at {path}: {exc}") from exc