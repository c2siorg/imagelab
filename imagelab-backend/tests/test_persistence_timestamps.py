import pytest

from app.models.persistence import Pipeline, PipelineShare, PipelineVersion


@pytest.mark.parametrize(
    ("model", "column"),
    [
        (Pipeline, "created_at"),
        (Pipeline, "updated_at"),
        (PipelineVersion, "created_at"),
        (PipelineShare, "expires_at"),
        (PipelineShare, "created_at"),
    ],
)
def test_timestamps_are_stored_with_time_zone(model, column):
    # Without a time zone, Postgres stores the UTC value in the server's local time and
    # the API returns it without an offset, so browsers show the wrong time.
    assert model.__table__.c[column].type.timezone is True
