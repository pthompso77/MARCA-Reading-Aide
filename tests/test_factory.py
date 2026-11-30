from marca import create_app


def test_config():
    assert not create_app().testing
    assert create_app({"TESTING": True}).testing


def test_index(client):
    assert client.get("/").status_code == 200


def test_db_upgrade_and_status(runner):
    # the test database is already migrated by the fixtures
    result = runner.invoke(args=["db", "upgrade"])
    assert result.exit_code == 0, result.output
    assert "Database is up to date" in result.output
    assert "Applied" not in result.output

    result = runner.invoke(args=["db", "status"])
    assert result.exit_code == 0, result.output
    assert "applied  0001_initial_schema" in result.output
    assert "pending" not in result.output


def test_dev_db_hidden_unless_debug(app, client, auth):
    auth.register()
    assert client.get("/dev/db").status_code == 404
    app.debug = True
    assert client.get("/dev/db").status_code == 200
