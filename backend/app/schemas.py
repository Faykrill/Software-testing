from pydantic import BaseModel, HttpUrl, field_validator


class LinkCreate(BaseModel):
    long_url: HttpUrl

    @field_validator("long_url", mode="before")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class LinkResponse(BaseModel):
    short_url: str

    class Config:
        from_attributes = True