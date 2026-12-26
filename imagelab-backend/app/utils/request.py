"""Checks on incoming request bodies."""

import json

from fastapi import Request

from app.exceptions import AppException


async def reject_unpaired_surrogates(request: Request) -> None:
    """Answer 422 for JSON text that cannot be encoded as UTF-8, before a route saves any of it.

    JSON allows a lone escape such as ``\\udfff``. It can be written to the database, but every
    response that later includes it fails to encode.
    """
    try:
        json.dumps(await request.json(), ensure_ascii=False).encode()
    except UnicodeEncodeError:
        raise AppException("Text contains an unpaired surrogate character.", status_code=422) from None
    except ValueError:
        pass  # no JSON body; FastAPI reports a malformed one itself
