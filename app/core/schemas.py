"""
app/core/schemas.py
───────────────────
Standardized request and response schemas used by the API Gateway.
Ensures that all features return consistent success and failure responses.
"""

from typing import Generic, TypeVar, Optional, Any
from pydantic import BaseModel, Field

T = TypeVar("T")


class StandardResponse(BaseModel, Generic[T]):
    """
    Standard envelope for all API responses.
    
    Success:
        {
          "success": true,
          "message": "...",
          "data": {...}
        }
        
    Failure:
        {
          "success": false,
          "message": "...",
          "errors": {...}
        }
    """
    success: bool = Field(..., description="Indicates if the operation was successful")
    message: str = Field(..., description="Description or message explaining the result")
    data: Optional[T] = Field(default=None, description="Success payload")
    errors: Optional[Any] = Field(default=None, description="Error detail list or object")
