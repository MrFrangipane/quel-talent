from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.content.domain.models.content import ContentField, ContentScope, EditionContent, FieldType


def _with_hash(color: str) -> str:
    return color if not color or color.startswith("#") else f"#{color}"


Color = Annotated[str, Field(pattern=r"^#?[0-9a-fA-F]{6}$"), AfterValidator(_with_hash)]
OptionalColor = Annotated[str, Field(pattern=r"^(#?[0-9a-fA-F]{6})?$"), AfterValidator(_with_hash)]
# Emails need a complete address.
ImageUrl = Annotated[str, Field(max_length=2000, pattern=r"^(https?://\S+)?$")]


class ContentRequest(BaseModel):
    """What the sheets of an edition and of a team have in common. The whole sheet: what is left out is
    emptied. `field_values` are by field key."""

    name: str = Field(min_length=1, max_length=255)
    secondary_color: OptionalColor = ""
    background_color: OptionalColor = ""
    text_color: OptionalColor = ""
    banner_url: ImageUrl = ""
    logo_url: ImageUrl = ""
    description: str = Field(default="", max_length=10_000)
    field_values: dict[str, Annotated[str, Field(max_length=10_000)]] = Field(
        default_factory=dict, max_length=100
    )


class EditionContentRequest(ContentRequest):
    name: str = Field(default="", max_length=255)  # empty: emails use the edition's own name
    color: OptionalColor = ""


class ContentResponse(BaseModel):
    edition_id: int
    name: str
    color: str
    secondary_color: str
    background_color: str
    text_color: str
    banner_url: str
    logo_url: str
    description: str
    field_values: dict[str, str]


class EditionContentResponse(ContentResponse):
    default_name: str  # the edition's own name, for emails when `name` is empty


class ContentFieldRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    scope: ContentScope
    key: str | None = Field(default=None, max_length=64)  # none: a new field
    label: str = Field(min_length=1, max_length=100)
    type: FieldType


class ContentFieldsRequest(BaseModel):
    fields: list[ContentFieldRequest] = Field(max_length=60)


class ContentFieldResponse(BaseModel):
    scope: ContentScope
    key: str
    label: str
    type: FieldType
    variable: str  # what a template writes: `team.biome`


def to_edition_content_response(content: EditionContent) -> EditionContentResponse:
    return EditionContentResponse(**vars(content))


def to_field_response(field: ContentField) -> ContentFieldResponse:
    return ContentFieldResponse(**vars(field), variable=f"{field.scope.value}.{field.key}")
