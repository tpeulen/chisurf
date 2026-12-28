"""What ``fetch`` says when the PDB or the EMDB is away: a matter of the day, not of the program."""

from __future__ import annotations

import re

import pytest

#: What ``fetch`` says when the server is down or refuses. An entry that does not exist (404) and
#: a certificate that cannot be checked are errors of the program and are not in here.
SERVER_AWAY = re.compile(
    r"fetch: could not reach .+"
    r"|fetch: .+ returned (?:429|5\d\d) for .+"
    r"|fetch: could not get .+(?:timed out|reset by peer|IncompleteRead).*"
)


def skip_if_the_server_is_away(errors: str) -> None:
    """Skip a test whose structure or map could not be downloaded: PDB or EMDB refused."""
    found = SERVER_AWAY.search(errors)
    if found:
        pytest.skip(found.group(0))
