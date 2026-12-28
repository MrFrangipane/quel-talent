from fastapi.routing import APIRoute

from app.main import app

PUBLIC_OPERATIONS = {
    "login",
    "get_google_authorize_url",
    "login_with_code",
    "google_mock_consent",
    "get_health",
    "get_public_survey",
    "lookup_survey_order",
    "load_survey_answers",
    "save_survey_answers",
    "get_public_media",  # shown in emails; its address cannot be guessed
    "download_backup",  # authenticated by its signed link token
}


def _dependency_names(dependant) -> set[str]:
    names = set()
    for dependency in dependant.dependencies:
        names.add(getattr(dependency.call, "__name__", ""))
        names |= _dependency_names(dependency)
    return names


def test_every_route_has_operation_id_response_and_auth():
    operation_ids = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        assert route.operation_id, route.path
        operation_ids.append(route.operation_id)
        assert (
            route.response_model is not None or route.status_code == 204 or route.response_class is not None
        )
        if route.operation_id not in PUBLIC_OPERATIONS:
            assert "get_current_user" in _dependency_names(route.dependant), route.path
    assert len(operation_ids) == len(set(operation_ids))


def test_openapi_has_no_nullable_anyof_refs(client=None):
    schema = app.openapi()
    text = str(schema)
    assert "'anyOf': [{'$ref'" not in text
    assert {tag for path in schema["paths"].values() for op in path.values() for tag in op["tags"]} >= {
        "Auth",
        "ExpenseProofs",
        "PublicSurveys",
        "Reporting",
    }
