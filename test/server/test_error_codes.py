"""Every application error has its own JSON-RPC code, apart from the protocol's."""

from chisurf.server import protocol
from chisurf.server.services import _SERVICE_TO_JSONRPC, service_error


def test_application_codes_are_their_own():
    codes = list(_SERVICE_TO_JSONRPC.values())
    assert len(set(codes)) == len(codes), "two application errors share a code"
    assert all(-32099 <= c <= -32000 for c in codes)
    assert not set(codes) & {
        protocol.METHOD_NOT_FOUND,
        protocol.INVALID_PARAMS,
        protocol.INTERNAL_ERROR,
    }


def test_not_found_is_not_method_not_found():
    assert service_error("no fit", error_code="NOT_FOUND")["jsonrpc_code"] == -32004
