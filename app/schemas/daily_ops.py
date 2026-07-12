"""
app/schemas/daily_ops.py
─────────────────────────
Pydantic schemas for the Daily Ops Engine.
"""

from typing import List
from pydantic import BaseModel, Field


class TaskLog(BaseModel):
    task_type: str = Field(
        ...,
        description="Type of task performed (e.g., 'Irrigation')",
        examples=["Irrigation"],
    )
    date: str = Field(
        ...,
        description="Date the task was completed (YYYY-MM-DD)",
        examples=["2026-04-10"],
    )


class CropState(BaseModel):
    name: str = Field(..., description="Name of the crop", examples=["Tomato"])
    stage: str = Field(
        ...,
        description="Current physiological stage",
        examples=["Vegetative Growth"],
    )


class DailyPlanRequest(BaseModel):
    lat: float = Field(..., description="Latitude of the farm", examples=[36.62])
    lon: float = Field(..., description="Longitude of the farm", examples=[-121.55])
    crop_state: CropState
    raw_db_logs: List[TaskLog] = Field(
        default=[],
        description="List of previously completed tasks",
    )


class DailyTask(BaseModel):
    task_type: str = Field(..., examples=["Spraying"])
    title: str = Field(..., examples=["Apply preventative fungicide"])
    description: str = Field(
        ...,
        examples=["Wind is low (5km/h) and humidity is high, ideal for fungal prevention."],
    )
    suggested_time: str = Field(..., examples=["Morning"])
    priority: str = Field(..., examples=["High"])


class DailyPlanData(BaseModel):
    daily_summary: str = Field(
        ...,
        examples=["Good morning! With low humidity today, it's a great day to handle canopy management."],
    )
    tasks: List[DailyTask]


class DailyPlanResponse(BaseModel):
    status: str = Field(..., examples=["success"])
    data: DailyPlanData
