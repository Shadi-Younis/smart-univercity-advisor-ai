"""Unit tests for app.auth.jwt_utils encode/decode helpers."""

from __future__ import annotations

import os
import time
import unittest
from unittest.mock import patch

import jwt as pyjwt

from app.auth.jwt_utils import (
    SERVER_BOOT_ID_CLAIM,
    TokenExpiredError,
    TokenInvalidError,
    decode_token,
    encode_token,
)
from app.auth.server_boot import override_server_boot_id

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"
OTHER_SECRET = "a-different-secret-that-is-also-long-enough-here"


class JwtUtilsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

    def test_encode_then_decode_round_trips(self) -> None:
        token = encode_token({"user_id": 1, "email": "a@b.com", "role": "student"})
        decoded = decode_token(token)

        self.assertEqual(decoded["user_id"], 1)
        self.assertEqual(decoded["email"], "a@b.com")
        self.assertEqual(decoded["role"], "student")
        self.assertTrue(decoded[SERVER_BOOT_ID_CLAIM])

    def test_token_is_valid_during_the_same_backend_boot(self) -> None:
        with override_server_boot_id("boot-a"):
            token = encode_token({"user_id": 1, "role": "student"})
            decoded = decode_token(token)

        self.assertEqual(decoded[SERVER_BOOT_ID_CLAIM], "boot-a")
        self.assertEqual(decoded["role"], "student")

    def test_token_is_rejected_after_backend_boot_changes(self) -> None:
        with override_server_boot_id("boot-before-restart"):
            token = encode_token({"user_id": 1})

        with override_server_boot_id("boot-after-restart"):
            with self.assertRaises(TokenInvalidError):
                decode_token(token)

    def test_token_without_server_boot_claim_is_rejected(self) -> None:
        token = pyjwt.encode(
            {"user_id": 1, "exp": time.time() + 60},
            TEST_SECRET,
            algorithm="HS256",
        )

        with self.assertRaises(TokenInvalidError):
            decode_token(token)

    def test_encode_token_adds_exp_claim_24_hours_out(self) -> None:
        before = time.time()
        token = encode_token({"user_id": 1})
        decoded = pyjwt.decode(token, TEST_SECRET, algorithms=["HS256"])

        self.assertIn("exp", decoded)
        expected_exp = before + 24 * 60 * 60
        self.assertAlmostEqual(decoded["exp"], expected_exp, delta=5)

    def test_tampered_token_raises_token_invalid_error(self) -> None:
        token = encode_token({"user_id": 1})
        header, payload, signature = token.split(".")
        flipped_char = "A" if payload[0] != "A" else "B"
        tampered_payload = flipped_char + payload[1:]
        tampered = ".".join([header, tampered_payload, signature])

        with self.assertRaises(TokenInvalidError):
            decode_token(tampered)

    def test_wrong_secret_raises_token_invalid_error(self) -> None:
        token = pyjwt.encode({"user_id": 1}, OTHER_SECRET, algorithm="HS256")

        with self.assertRaises(TokenInvalidError):
            decode_token(token)

    def test_malformed_token_raises_token_invalid_error(self) -> None:
        with self.assertRaises(TokenInvalidError):
            decode_token("not-a-jwt-token")

    def test_expired_token_raises_token_expired_error(self) -> None:
        expired_token = pyjwt.encode(
            {"user_id": 1, "exp": time.time() - 10},
            TEST_SECRET,
            algorithm="HS256",
        )

        with self.assertRaises(TokenExpiredError):
            decode_token(expired_token)


if __name__ == "__main__":
    unittest.main()
