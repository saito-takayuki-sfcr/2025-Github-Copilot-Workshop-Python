import pytest
from app import app

def test_index_route():
    """トップページが正常に表示されることをテスト"""
    tester = app.test_client()
    response = tester.get("/")
    assert response.status_code == 200
    html = response.data.decode("utf-8")
    assert "ポモドーロタイマー" in html
    assert "25:00" in html
    assert "開始" in html
    assert "リセット" in html
