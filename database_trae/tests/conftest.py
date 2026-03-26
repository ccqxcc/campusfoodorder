# 在导入 create_app 之前启用内存库测试模式
import os

os.environ.setdefault("APP_TESTING", "1")

import pytest

from app_factory import create_app


@pytest.fixture
def app():
    application = create_app()
    with application.app_context():
        from models.sqlite_fixes import init_db_tables

        init_db_tables(application)
    yield application


@pytest.fixture
def client(app):
    return app.test_client()
