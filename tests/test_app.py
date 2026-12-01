from app.core.settings import Settings
from app.main import create_app


def test_openapi_is_generated() -> None:
    application = create_app(Settings(app_name="Miralune Test API"))

    schema = application.openapi()

    assert schema["info"]["title"] == "Miralune Test API"


def test_settings_parse_comma_separated_origins() -> None:
    settings = Settings(
        cors_origins="http://localhost:5173, https://miralune.example"
    )

    assert settings.allowed_origins == [
        "http://localhost:5173",
        "https://miralune.example",
    ]
