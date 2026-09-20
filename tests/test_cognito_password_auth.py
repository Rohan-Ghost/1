"""Cognito password auth must survive OAuth callback registration."""

from unittest.mock import MagicMock, patch

from services.cognito_oauth_service import (
    REQUIRED_PASSWORD_AUTH_FLOWS,
    _password_auth_flows,
    register_tenant_oauth_urls,
)


def test_password_auth_flows_merge_existing():
    merged = _password_auth_flows(["ALLOW_CUSTOM_AUTH"])
    assert "ALLOW_CUSTOM_AUTH" in merged
    for flow in REQUIRED_PASSWORD_AUTH_FLOWS:
        assert flow in merged


@patch("services.cognito_oauth_service._client")
def test_register_tenant_oauth_urls_preserves_password_auth(mock_client_factory):
    client = MagicMock()
    mock_client_factory.return_value = client
    client.describe_user_pool_client.return_value = {
        "UserPoolClient": {
            "CallbackURLs": ["https://zappora.co"],
            "LogoutURLs": ["https://zappora.co/home"],
            "ExplicitAuthFlows": [],
        }
    }

    with patch.dict(
        "os.environ",
        {
            "COGNITO_USER_POOL_ID": "pool-1",
            "COGNITO_APP_CLIENT_ID": "client-1",
        },
        clear=False,
    ):
        result = register_tenant_oauth_urls(live_url="https://main.d2example.amplifyapp.com")

    assert result.get("registered") is True
    client.update_user_pool_client.assert_called_once()
    kwargs = client.update_user_pool_client.call_args.kwargs
    assert set(REQUIRED_PASSWORD_AUTH_FLOWS).issubset(set(kwargs.get("ExplicitAuthFlows") or []))
