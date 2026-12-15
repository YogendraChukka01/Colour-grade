from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.engine.grading import controls, styles


class RequestConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    style: str = "Auto"
    intensity: float = Field(1, ge=0, le=1)
    protect: bool = True
    colour_only: bool = False
    lut_id: str | None = Field(None, pattern=r"^[a-f0-9]{32}$")
    lut_strength: float = Field(1, ge=0, le=1)
    manual: dict[str, float] = {}
    format: Literal["JPEG", "PNG", "WEBP"] = "PNG"

    @model_validator(mode="after")
    def check(self):
        if self.style not in styles or any(
            k not in controls or abs(v) > 1 for k, v in self.manual.items()
        ):
            raise ValueError("Invalid adjustment")
        return self
