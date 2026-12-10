from pydantic import BaseModel, ConfigDict


class UserOut(BaseModel):
    """What the frontend may know about the signed-in user. No tokens, ever."""

    model_config = ConfigDict(from_attributes=True)  # build it straight from a User row

    id: int
    login: str
    name: str | None
    avatar_url: str | None
