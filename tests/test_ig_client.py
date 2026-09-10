import unittest
from unittest.mock import patch, MagicMock
from src.interfaces.ig_client import IGClient


class TestIGClient(unittest.TestCase):

    def setUp(self):
        # Patch env vars to avoid reading local .env values during tests
        self.env_patcher = patch.dict("os.environ", {
            "IG_USERNAME": "test_user",
            "IG_PASSWORD": "test_password",
            "IG_API_KEY": "test_api_key",
            "IG_ENVIRONMENT": "demo"
        })
        self.env_patcher.start()

        # Mock the authenticate call during initialization by default
        self.auth_patcher = patch.object(IGClient, "_authenticate")
        self.mock_authenticate = self.auth_patcher.start()

    def tearDown(self):
        self.auth_patcher.stop()
        self.env_patcher.stop()

    def test_ig_client_initialization_loads_correct_environment(self):
        # Test default environment from env vars (demo)
        client_demo = IGClient()
        self.assertEqual(client_demo.environment, "demo")
        self.assertEqual(
            client_demo.base_url, "https://demo-api.ig.com/gateway/deal"
        )

        # Test live environment parameter override
        client_live = IGClient(environment="live")
        self.assertEqual(client_live.environment, "live")
        self.assertEqual(
            client_live.base_url, "https://api.ig.com/gateway/deal"
        )

    @patch("requests.post")
    def test_ig_client_authenticate_success(self, mock_post):
        # Stop default auth patcher so we can test the real method
        self.auth_patcher.stop()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {
            "CST": "MOCK_CST_TOKEN",
            "X-SECURITY-TOKEN": "MOCK_X_SEC_TOKEN"
        }
        mock_post.return_value = mock_response

        client = IGClient()
        # Verify post is called with correct parameters
        mock_post.assert_called_with(
            "https://demo-api.ig.com/gateway/deal/session",
            json={"identifier": "test_user", "password": "test_password"},
            headers={
                "VERSION": "2",
                "X-IG-API-KEY": "test_api_key",
                "Content-Type": "application/json"
            },
            timeout=15.0
        )
        self.assertEqual(client.cst_token, "MOCK_CST_TOKEN")
        self.assertEqual(client.x_sec_token, "MOCK_X_SEC_TOKEN")

        # Re-start the patcher so tearDown doesn't complain
        self.auth_patcher.start()

    @patch("src.interfaces.ig_client.requests.post")
    @patch("src.interfaces.ig_client.requests.get")
    @patch("time.sleep")  # speed up polling
    def test_ig_client_execute_trade_success(
        self, mock_sleep, mock_get, mock_post
    ):
        client = IGClient()
        client.cst_token = "CST_TOKEN"
        client.x_sec_token = "SEC_TOKEN"

        # Mock execute trade response
        post_response = MagicMock()
        post_response.status_code = 200
        post_response.json.return_value = {"dealReference": "REF_123"}
        mock_post.return_value = post_response

        # Mock confirm polling response
        get_response = MagicMock()
        get_response.status_code = 200
        get_response.json.return_value = {
            "status": "CONFIRMED",
            "dealId": "DEAL_456"
        }
        mock_get.return_value = get_response

        deal_id = client.execute_trade(
            "S&P 500", is_long=True, size=1.5, sl=1.0700, tp=1.0900
        )

        self.assertEqual(deal_id, "DEAL_456")
        # Check payload
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertEqual(payload["epic"], "IX.D.SPTRD.IBE.IP")
        self.assertEqual(payload["direction"], "BUY")
        self.assertEqual(payload["size"], 1.5)
        self.assertEqual(payload["stopLevel"], 1.0700)
        self.assertEqual(payload["limitLevel"], 1.0900)

    @patch("src.interfaces.ig_client.requests.post")
    @patch("src.interfaces.ig_client.requests.get")
    @patch("time.sleep")
    def test_ig_client_place_pending_order_success(
        self, mock_sleep, mock_get, mock_post
    ):
        client = IGClient()
        client.cst_token = "CST_TOKEN"
        client.x_sec_token = "SEC_TOKEN"

        post_response = MagicMock()
        post_response.status_code = 200
        post_response.json.return_value = {"dealReference": "REF_PENDING"}
        mock_post.return_value = post_response

        get_response = MagicMock()
        get_response.status_code = 200
        get_response.json.return_value = {
            "status": "OPENED",
            "dealId": "DEAL_PENDING_789"
        }
        mock_get.return_value = get_response

        deal_id = client.place_pending_order(
            symbol="S&P 500",
            order_type="LIMIT",
            is_long=False,
            size=2.0,
            price=1.0850,
            sl=1.0900,
            tp=1.0700
        )

        self.assertEqual(deal_id, "DEAL_PENDING_789")
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertEqual(payload["epic"], "IX.D.SPTRD.IBE.IP")
        self.assertEqual(payload["direction"], "SELL")
        self.assertEqual(payload["price"], 1.0850)
        self.assertEqual(payload["level"], 1.0850)
        self.assertEqual(payload["stopLevel"], 1.0900)
        self.assertEqual(payload["limitLevel"], 1.0700)
        self.assertEqual(payload["type"], "LIMIT")

    @patch("src.interfaces.ig_client.requests.get")
    def test_ig_client_get_open_positions_normalization(self, mock_get):
        client = IGClient()
        client.cst_token = "CST_TOKEN"
        client.x_sec_token = "SEC_TOKEN"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "positions": [
                {
                    "position": {
                        "dealId": "DEAL_1",
                        "direction": "BUY",
                        "size": 1.0,
                        "level": 1.0800,
                        "stopLevel": 1.0750,
                        "limitLevel": 1.0900
                    },
                    "market": {
                        "epic": "IX.D.SPTRD.IBE.IP"
                    }
                },
                {
                    "position": {
                        "dealId": "DEAL_2",
                        "direction": "SELL",
                        "size": 0.5,
                        "level": 1.0820,
                        "stopLevel": None,
                        "limitLevel": None
                    },
                    "market": {
                        "epic": "UNKNOWN_EPIC"
                    }
                }
            ]
        }
        mock_get.return_value = mock_response

        positions = client.get_open_positions()

        self.assertEqual(len(positions), 2)

        # Check first position
        self.assertEqual(positions[0]["ticket_id"], "DEAL_1")
        self.assertEqual(positions[0]["symbol"], "S&P 500")
        self.assertTrue(positions[0]["is_long"])
        self.assertEqual(positions[0]["size"], 1.0)
        self.assertEqual(positions[0]["entry_price"], 1.0800)
        self.assertEqual(positions[0]["sl"], 1.0750)
        self.assertEqual(positions[0]["tp"], 1.0900)
        self.assertEqual(positions[0]["status"], "OPEN")

        # Check second position (with fallback epic and None stop/limit levels)
        self.assertEqual(positions[1]["ticket_id"], "DEAL_2")
        self.assertEqual(positions[1]["symbol"], "UNKNOWN_EPIC")
        self.assertFalse(positions[1]["is_long"])
        self.assertEqual(positions[1]["size"], 0.5)
        self.assertEqual(positions[1]["entry_price"], 1.0820)
        self.assertEqual(positions[1]["sl"], 0.0)
        self.assertEqual(positions[1]["tp"], 0.0)

    @patch("src.interfaces.ig_client.requests.get")
    @patch("src.interfaces.ig_client.requests.post")
    @patch("time.sleep")
    def test_ig_client_close_position_success(
        self, mock_sleep, mock_post, mock_get
    ):
        client = IGClient()
        client.cst_token = "CST_TOKEN"
        client.x_sec_token = "SEC_TOKEN"

        # Mock get_open_positions
        get_response = MagicMock()
        get_response.status_code = 200
        get_response.json.return_value = {
            "positions": [
                {
                    "position": {
                        "dealId": "DEAL_TO_CLOSE",
                        "direction": "BUY",
                        "size": 1.5,
                        "level": 1.0800
                    },
                    "market": {
                        "epic": "IX.D.SPTRD.IBE.IP"
                    }
                }
            ]
        }

        # Mock confirm polling response
        confirm_response = MagicMock()
        confirm_response.status_code = 200
        confirm_response.json.return_value = {
            "status": "CONFIRMED",
            "dealId": "DEAL_TO_CLOSE"
        }

        mock_get.side_effect = [get_response, confirm_response]

        # Mock post response
        post_response = MagicMock()
        post_response.status_code = 200
        post_response.json.return_value = {"dealReference": "REF_CLOSE"}
        mock_post.return_value = post_response

        success = client.close_position("DEAL_TO_CLOSE", direction="SELL", size=1.5)

        self.assertTrue(success)
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertEqual(payload["dealId"], "DEAL_TO_CLOSE")
        self.assertEqual(payload["direction"], "SELL")

    def test_ig_client_close_position_not_found(self):
        client = IGClient()
        # Mock get_open_positions to return empty list
        with patch.object(client, "get_open_positions", return_value=[]):
            success = client.close_position("NON_EXISTENT", direction="SELL", size=1.0)
            self.assertFalse(success)

    @patch("src.interfaces.ig_client.requests.get")
    def test_ig_client_token_renewal_on_401(self, mock_get):
        client = IGClient()
        client.cst_token = "OLD_CST"
        client.x_sec_token = "OLD_SEC"

        # First request returns 401, second returns 200
        response_401 = MagicMock()
        response_401.status_code = 401

        response_200 = MagicMock()
        response_200.status_code = 200
        response_200.json.return_value = {
            "accounts": [
                {
                    "preferred": True,
                    "balance": {"balance": 12345.67}
                }
            ]
        }

        mock_get.side_effect = [response_401, response_200]

        # We also need to mock _authenticate to update tokens when called
        def side_effect_auth():
            client.cst_token = "NEW_CST"
            client.x_sec_token = "NEW_SEC"
        client._authenticate.side_effect = side_effect_auth

        client._authenticate.reset_mock()
        balance = client.get_account_balance()

        self.assertEqual(balance, 12345.67)
        self.assertEqual(client._authenticate.call_count, 1)
        self.assertEqual(mock_get.call_count, 2)

    @patch("src.interfaces.ig_client.requests.post")
    @patch("src.interfaces.ig_client.requests.get")
    @patch("time.sleep")
    def test_ig_client_currency_code_fallback_and_cache(
        self, mock_sleep, mock_get, mock_post
    ):
        client = IGClient()
        client.cst_token = "CST_TOKEN"
        client.x_sec_token = "SEC_TOKEN"

        # 1. Test fallback without cache
        # IX.D.SPTRD.IBE.IP fallback is USD
        fallback_currency = client._get_currency_code("IX.D.SPTRD.IBE.IP")
        self.assertEqual(fallback_currency, "EUR")

        # 2. Test get_current_price populating the cache
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "instrument": {
                "currencies": [{"name": "EUR"}]
            },
            "snapshot": {
                "bid": 1.0800,
                "offer": 1.0802
            }
        }
        mock_get.return_value = mock_response

        prices = client.get_current_price("S&P 500")
        self.assertEqual(prices["bid"], 1.0800)
        self.assertEqual(prices["ask"], 1.0802)
        # Verify cache got populated with EUR
        self.assertEqual(client._epic_currency_cache["IX.D.SPTRD.IBE.IP"], "EUR")

        # 3. Test resolved currency code from cache is used in execute_trade
        post_response = MagicMock()
        post_response.status_code = 200
        post_response.json.return_value = {"dealReference": "REF_CURR_TEST"}
        mock_post.return_value = post_response

        confirm_response = MagicMock()
        confirm_response.status_code = 200
        confirm_response.json.return_value = {
            "status": "CONFIRMED",
            "dealId": "DEAL_CURR_TEST"
        }
        mock_get.return_value = confirm_response

        deal_id = client.execute_trade(
            "S&P 500", is_long=True, size=1.0, sl=1.0700, tp=1.0900
        )
        self.assertEqual(deal_id, "DEAL_CURR_TEST")

        # Check that post payload had currencyCode="EUR" (from cache)
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertEqual(payload["currencyCode"], "EUR")

    @patch("src.interfaces.ig_client.requests.get")
    @patch("time.sleep")
    def test_ig_client_poll_confirmation_accepted_status(
        self, mock_sleep, mock_get
    ):
        client = IGClient()
        client.cst_token = "CST_TOKEN"
        client.x_sec_token = "SEC_TOKEN"

        # Mock confirm response with null status but dealStatus="ACCEPTED"
        confirm_response = MagicMock()
        confirm_response.status_code = 200
        confirm_response.json.return_value = {
            "status": None,
            "dealStatus": "ACCEPTED",
            "dealId": "DEAL_ACCEPTED_OK"
        }
        mock_get.return_value = confirm_response

        deal_id = client._poll_confirmation("REF_ACCEPTED")
        self.assertEqual(deal_id, "DEAL_ACCEPTED_OK")

