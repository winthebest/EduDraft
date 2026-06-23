"""Test ObservabilityMiddleware: log exception + request_id lan vào route."""
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.main import ObservabilityMiddleware
from src.observability import install_request_id_log_factory, request_id_var

_route_logger = logging.getLogger("test.route")


def _app():
    app = FastAPI()
    app.add_middleware(ObservabilityMiddleware)

    @app.get("/boom")
    def boom():
        raise RuntimeError("nổ")

    @app.get("/ok")
    def ok():
        _route_logger.info("trong route rid=%s", request_id_var.get())
        return {"ok": True}

    return app


def test_middleware_logs_unhandled_exception(caplog):
    client = TestClient(_app(), raise_server_exceptions=False)
    with caplog.at_level(logging.ERROR, logger="edudraft.request"):
        r = client.get("/boom")
    assert r.status_code == 500
    err = [rec for rec in caplog.records if "LỖI CHƯA XỬ LÝ" in rec.getMessage()]
    assert err
    assert err[0].exc_info  # có traceback (exc_info=True) -> biết lỗi ở đâu


def test_request_id_propagates_into_route(caplog):
    install_request_id_log_factory()
    client = TestClient(_app())
    with caplog.at_level(logging.INFO):
        client.get("/ok")
    route_recs = [r for r in caplog.records if r.name == "test.route"]
    assert route_recs
    # request_id set ở middleware phải lan tới route (khác "-") -> trace được cả request.
    assert getattr(route_recs[0], "request_id", "-") != "-"
