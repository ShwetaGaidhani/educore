"""Common pagination, sorting, and response envelope schemas."""

from enum import Enum
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class SortOrder(str, Enum):
    """Supported sort directions."""

    ASC = "asc"
    DESC = "desc"


class PaginationMeta(BaseModel):
    """Pagination metadata returned with list endpoints."""

    page: int = Field(..., ge=1, examples=[1])
    size: int = Field(..., ge=1, le=100, examples=[10])
    total_items: int = Field(..., ge=0, examples=[25])
    total_pages: int = Field(..., ge=0, examples=[3])
    has_next: bool = Field(..., examples=[True])
    has_prev: bool = Field(..., examples=[False])


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response."""

    items: List[T]
    pagination: PaginationMeta


class MessageResponse(BaseModel):
    """Generic informational response."""

    model_config = ConfigDict(from_attributes=True)

    message: str
    detail: Optional[str] = None
