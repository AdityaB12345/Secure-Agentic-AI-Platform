from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from aegis.api import create_app
from aegis.provider import DEMO_MESSAGE


def test_chat_dashboard_and_human_review(tmp_path, monkeypatch):
    app = create_app(tmp_path / "ui.sqlite3")
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        def local_request(method, url, *, json, headers, timeout, trust_env):
            assert url.startswith("http://127.0.0.1:8000/")
            assert trust_env is False
            return client.request(method, url, json=json, headers=headers)

        monkeypatch.setattr(httpx, "request", local_request)
        page = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30)
        page.run()
        code = app.state.assistant.security.issue_code("coordinator")
        page.text_input[0].set_value(code)
        page.button[0].click().run()
        page.checkbox[0].check()
        page.chat_input[0].set_value(DEMO_MESSAGE).run()
        assert not page.exception
        assert "ticket #1" in page.chat_message[1].text[0].value
        assert len(page.expander[0].table) == 1
        page.chat_input[0].set_value("Check helpdesk status").run()
        assert len(page.chat_message) == 4
        assert "operational" in page.chat_message[3].text[0].value

        page.chat_input[0].set_value("Schedule demo helpdesk maintenance").run()
        assert "Pending human review" in page.chat_message[-1].text[0].value
        page.radio[0].set_value("Approvals").run()
        next(b for b in page.button if b.label == "Approve").click().run()
        assert "Recorded mock action" in page.info[0].value
        page.radio[0].set_value("Security dashboard").run()
        page.multiselect[0].set_value(["require_approval"]).run()
        rows = page.dataframe[1].value
        assert set(rows["decision"]) == {"require_approval"}
        assert "MCP/memory" in set(rows["transport"])
        page.radio[0].set_value("Evaluation").run()
        assert len(page.dataframe[0].value) == 4
        assert "combined" in set(page.dataframe[0].value["Mode"])
        next(b for b in page.button if b.label == "Sign out").click().run()
        assert page.text_input[0].label == "Local login code"
        assert not page.exception
