"""
app/schemas/common.py
──────────────────────
Shared global Pydantic models for request and response envelopes.
"""

from typing import Generic, TypeVar, Optional, Any
from pydantic import BaseModel, Field

T = TypeVar("T")


class StandardResponse(BaseModel, Generic[T]):
    """
    Unified template wrapped around all endpoint return models.
    """
    success: bool = Field(..., description="Flag marking operation status")
    message: str = Field(..., description="Context explanation summary")
    data: Optional[T] = Field(default=None, description="Returned query dataset model")
    errors: Optional[Any] = Field(default=None, description="Diagnostic validation reports")
