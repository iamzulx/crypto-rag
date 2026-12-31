import json
import unittest
from unittest.mock import patch

import route_quotes as quotes


class QuoteTests(unittest.TestCase):
    def setUp(self):
        clock = patch("route_quotes.time.time", return_value=1700000000)
        clock.start()
        self.addCleanup(clock.stop)
        self.swap = "simulasi swap 0,01 SOL ke USDC"
        self.bridge = "simulasi bridge 100 USDC dari Ethereum ke Base"
        self.result = {
            "state": "available", "servedAt": 1700000000000,
            "data": dict(quotes._ROUTES[quotes._SWAP], amount="10000000", submitted=False,
                         slippageBps=50, outAmount="610000", minOut="606950"),
        }

    def test_existing_questions_do_not_request_quotes(self):
        with patch.object(quotes, "_quote") as call:
            for question in ("harga SOL", "apa itu bridge", "TVL Aave", "simulasi swap 1 ETH ke USDC",
                             self.bridge + " dan beli BTC", "kirim 1 SOL ke USDC"):
                self.assertIsNone(quotes.quote_answer(question))
            call.assert_not_called()

    def test_bad_amounts_stay_local(self):
        with patch.object(quotes, "_quote") as call:
            for amount in ("0", "1.000", "0,0000001", "-1", "1e2", "NaN"):
                answer = quotes.quote_answer(self.bridge.replace("100", amount))
                self.assertIn("jumlah positif", answer)
            call.assert_not_called()

    def test_swap_uses_lamports_and_usdc_decimals(self):
        with patch.object(quotes, "_quote", return_value=self.result) as call:
            answer = quotes.quote_answer(self.swap)
            call.assert_called_once_with("bitpont_solQuote", "10000000")
        self.assertIn("0.610000 USDC", answer)
        self.assertIn("0.606950 USDC", answer)

    def test_bridge_separates_eth_fee_and_rejects_expired_or_mismatched_results(self):
        route = quotes._ROUTES[quotes._BRIDGE]
        d = self.result["data"]
        d.pop("slippageBps")  # Respons bridge tidak selalu memuat parameter permintaan.
        d.update(amount="100000000", outAmount="99500000", minOut="99000000",
                 source=dict(chainId="evm:1", address=route["from"], symbol="USDC", decimals=6),
                 destination=dict(chainId="evm:8453", address=route["to"], symbol="USDC", decimals=6),
                 expiresAt=1700000030000,
                 additionalSourceFee=dict(symbol="ETH", amount="1000000000000000", decimals=18))
        with patch.object(quotes, "_quote", return_value=self.result) as call:
            answer = quotes.quote_answer(self.bridge)
            call.assert_called_once_with("bitpont_bridgeQuote", "100000000")
            self.assertIn("Batas slippage yang diminta: 0,5%", answer)
            self.assertIn("99.500000 USDC", answer)
            self.assertIn("0.001 ETH", answer)
            with patch.dict(d, expiresAt=1700000000000):
                self.assertIn("tidak tersedia", quotes.quote_answer(self.bridge))
            with patch.dict(d["destination"], chainId="evm:1"):
                self.assertIn("tidak tersedia", quotes.quote_answer(self.bridge))

    def test_bad_response_is_not_a_price(self):
        with patch.object(quotes, "_quote", return_value=self.result):
            for change in ({"submitted": True}, {"outAmount": "abc"}, {"amount": "1"},
                           {"inputMint": "other"}, {"minOut": "700000"}, {"warning": "stop"}):
                with patch.dict(self.result["data"], change):
                    self.assertIn("tidak tersedia", quotes.quote_answer(self.swap))
            with patch.dict(self.result, servedAt=1699999900000):
                self.assertIn("tidak tersedia", quotes.quote_answer(self.swap))

    def test_write_permission_stops_before_quote(self):
        with patch.object(quotes.http.client, "HTTPSConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.getheader.return_value = None

            def replies():
                messages = [
                    (200, 1, {"protocolVersion": quotes._VERSION}),
                    (202, None, {}),
                    (200, 2, {"structuredContent": {"access": "write"}}),
                ]
                for status, seq, result in messages:
                    response.status = status
                    yield json.dumps({"id": seq, "result": result}).encode()

            response.read.side_effect = replies()
            self.assertIn("tidak tersedia", quotes.quote_answer(self.swap))
            self.assertEqual(connect.return_value.request.call_count, 3)
            connect.return_value.close.assert_called_once()

    def test_timeout(self):
        with patch.object(quotes, "_quote", side_effect=TimeoutError):
            self.assertIn("tidak tersedia", quotes.quote_answer(self.swap))
