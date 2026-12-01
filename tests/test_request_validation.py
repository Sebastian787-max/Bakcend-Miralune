from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from app.recommendations.year_range import allowed_year_range
from app.schemas.limits import CONTEXT_MAX_MESSAGES, MESSAGE_MAX_LENGTH


class FixedClock:
    def __init__(self, today: date) -> None:
        self.current_date = today

    def today(self) -> date:
        return self.current_date


def create_client(today: date = date(2026, 11, 30)) -> TestClient:
    return TestClient(
        create_app(
            settings=Settings(app_name="Miralune Test API"),
            clock=FixedClock(today),
        )
    )


def post_invalid_message(message: object) -> dict[str, object]:
    response = create_client().post(
        "/api/recommendations",
        json={"message": message},
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"
    return payload


@pytest.mark.parametrize("message", ["", "   ", 42, "x" * (MESSAGE_MAX_LENGTH + 1)])
def test_invalid_messages_are_rejected(message: object) -> None:
    payload = post_invalid_message(message)

    assert payload == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": (
                "La solicitud contiene datos inválidos. "
                "Revisa los campos enviados."
            ),
        }
    }


def test_invalid_role_is_rejected() -> None:
    response = create_client().post(
        "/api/recommendations",
        json={
            "message": "Recommend a series",
            "context": [{"role": "system", "content": "private context"}],
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "private context" not in response.text


def test_context_over_the_limit_is_rejected() -> None:
    submitted_content = "sensitive submitted context"
    context = [
        {"role": "user", "content": submitted_content}
        for _ in range(CONTEXT_MAX_MESSAGES + 1)
    ]

    response = create_client().post(
        "/api/recommendations",
        json={"message": "Recommend a series", "context": context},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert submitted_content not in response.text


@pytest.mark.parametrize(
    ("year", "expected_status"),
    [
        (2016, 422),
        (2017, 501),
        (2026, 501),
        (2027, 422),
    ],
)
def test_years_are_validated_against_the_injected_clock(
    year: int,
    expected_status: int,
) -> None:
    response = create_client().post(
        "/api/recommendations",
        json={
            "message": "Recommend a series",
            "preferences": {"minYear": year, "maxYear": year},
        },
    )

    assert response.status_code == expected_status


def test_year_validation_message_uses_current_clock_range() -> None:
    response = create_client(date(2026, 6, 1)).post(
        "/api/recommendations",
        json={
            "message": "Recommend a series",
            "preferences": {"maxYear": 2027},
        },
    )

    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "VALIDATION_ERROR",
        "message": "El año debe estar entre 2017 y 2026",
    }


def test_changing_clock_moves_maximum_year_without_code_changes() -> None:
    payload = {
        "message": "Recommend a series",
        "preferences": {"maxYear": 2027},
    }

    response_2026 = create_client(date(2026, 12, 31)).post(
        "/api/recommendations",
        json=payload,
    )
    response_2027 = create_client(date(2027, 1, 1)).post(
        "/api/recommendations",
        json=payload,
    )

    assert response_2026.status_code == 422
    assert response_2027.status_code == 501


def test_valid_request_reaches_temporary_not_implemented_response() -> None:
    response = create_client().post(
        "/api/recommendations",
        json={"message": "Recommend a series"},
    )

    assert response.status_code == 501
    assert response.json()["error"]["code"] == "NOT_IMPLEMENTED"


def test_allowed_year_range_has_one_dynamic_upper_bound() -> None:
    assert allowed_year_range(date(2026, 1, 1)) == (2017, 2026)
    assert allowed_year_range(date(2027, 1, 1)) == (2017, 2027)
