from app.content.application.dto.content_dto import (
    ContentFieldResponse,
    ContentFieldsRequest,
    EditionContentRequest,
    EditionContentResponse,
    to_edition_response,
    to_field_response,
)
from app.content.domain.models.content import (
    ContentField,
    ContentScope,
    EditionContent,
    FieldType,
    merge_values,
    new_field_key,
)
from app.content.domain.repositories.content_repository import ContentRepository
from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.shared.domain.errors import BusinessRuleViolation

_TEXTS = {FieldType.TEXT, FieldType.LONG_TEXT}


class EditionContents:
    """The sheet of an edition, blank until someone fills it in."""

    def __init__(self, repo: ContentRepository, events: EventRepository, occurrences: OccurrenceRepository):
        self._repo = repo
        self._events = events
        self._occurrences = occurrences

    async def find(self, occurrence_id: int) -> EditionContent | None:
        occurrence = await self._occurrences.find_occurrence_by_id(occurrence_id)
        if occurrence is None or occurrence.is_deleted:
            return None
        content = await self._repo.find_edition(occurrence_id)
        if content is not None:
            return content
        event = await self._events.find_event_by_id(occurrence.event_id)
        return EditionContent(occurrence_id, f"{event.name if event else ''} {occurrence.name}".strip())


class GetEditionContentQuery:
    def __init__(self, contents: EditionContents):
        self._contents = contents

    async def execute(self, occurrence_id: int) -> EditionContentResponse | None:
        content = await self._contents.find(occurrence_id)
        return to_edition_response(content) if content else None


class SaveEditionContentCommand:
    def __init__(self, repo: ContentRepository, contents: EditionContents):
        self._repo = repo
        self._contents = contents

    async def execute(self, occurrence_id: int, body: EditionContentRequest) -> EditionContentResponse | None:
        current = await self._contents.find(occurrence_id)
        if current is None:
            return None
        fields = [f for f in await self._repo.get_fields(occurrence_id) if f.scope is ContentScope.EDITION]
        content = EditionContent(
            occurrence_id,
            **body.model_dump(exclude={"name", "description", "field_values"}),
            name=body.name.strip(),
            description=body.description.strip(),
            field_values=merge_values(fields, current.field_values, body.field_values),
        )
        await self._repo.save_edition(content)
        return to_edition_response(content)


class SaveContentFieldsCommand:
    """The edition's whole list of fields. A removed field disappears from the forms and the templates."""

    def __init__(self, repo: ContentRepository, contents: EditionContents):
        self._repo = repo
        self._contents = contents

    async def execute(
        self, occurrence_id: int, body: ContentFieldsRequest
    ) -> list[ContentFieldResponse] | None:
        if await self._contents.find(occurrence_id) is None:
            return None
        current = {(f.scope, f.key): f for f in await self._repo.get_fields(occurrence_id)}
        taken = {scope: {key for s, key in current if s is scope} for scope in ContentScope}
        fields: list[ContentField] = []
        for sent in body.fields:
            if any(f.scope is sent.scope and f.label.lower() == sent.label.lower() for f in fields):
                raise BusinessRuleViolation(f"Deux champs s'appellent « {sent.label} »")
            key = sent.key
            if key is None:
                key = new_field_key(sent.label, taken[sent.scope])
                taken[sent.scope].add(key)
            else:
                known = current.pop((sent.scope, key), None)
                if known is None:
                    raise BusinessRuleViolation(
                        f"Le champ « {sent.label} » n'existe plus : rechargez la page"
                    )
                if known.type is not sent.type and not {known.type, sent.type} <= _TEXTS:
                    raise BusinessRuleViolation(
                        f"« {sent.label} » ne peut pas changer de type : supprimez-le et ajoutez-en un autre"
                    )
            fields.append(ContentField(sent.scope, key, sent.label, sent.type))
        await self._repo.replace_fields(occurrence_id, fields)
        return [to_field_response(f) for f in fields]
