"""Pydantic models: the shape every record must have."""

import hashlib
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, computed_field, field_validator

Tag = Literal["buff", "nerf", "bug fix", "other"]


class PatchChange(BaseModel):
    """One single change from one patch."""

    patch: str
    released: date
    section: str = ""
    subject: str = ""
    text: str = Field(min_length=5, max_length=2000)
    url: str
    tag: Tag | None = None

    @field_validator("patch")
    @classmethod
    def patch_looks_like_a_version(cls, value):
        if not re.fullmatch(r"\d{1,2}\.\d{2}[a-z]?", value):
            raise ValueError(f"not a patch version: {value!r}")
        return value

    @computed_field
    @property
    def id(self) -> str:
        """Same content gives the same ID, so re-running never duplicates."""
        content = f"{self.subject}|{self.text}".lower()
        return f"{self.patch}-{hashlib.sha256(content.encode()).hexdigest()[:12]}"

    @property
    def document(self) -> str:
        """The text that gets embedded and shown to Claude."""
        return f"{self.subject}: {self.text}" if self.subject else self.text


class Source(BaseModel):
    id: str
    patch: str
    released: str
    text: str
    url: str
    distance: float
    tag: str | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: list[Source]
    cached: bool = False
