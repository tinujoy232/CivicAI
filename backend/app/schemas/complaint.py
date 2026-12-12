
from pydantic import BaseModel, Field
from typing import Literal
from uuid import UUID


ComplaintCategory = Literal[
    "road_damage",
    "garbage",
    "water_supply",
    "drainage",
    "streetlight",
    "public_infrastructure",
    "other"
]


class ComplaintCreate(BaseModel):
    description: str = Field(
        min_length=10,
        max_length=1000
    )

    category: ComplaintCategory | None = None

    location: str = Field(
        min_length=2,
        max_length=1000
    )


class ComplaintResponse(BaseModel):
    id: UUID
    description: str
    category: str
    location: str
    status: str
    priority: str
