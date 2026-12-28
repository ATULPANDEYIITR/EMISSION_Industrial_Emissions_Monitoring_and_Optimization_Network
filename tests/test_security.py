"""Unit tests for the in-process request rate limiter."""
import unittest

from emission.security import SlidingWindowRateLimiter


class SlidingWindowRateLimiterTests(unittest.TestCase):
    def test_sliding_window_blocks_and_recovers(self):
        limiter = SlidingWindowRateLimiter(requests_per_window=2, window_seconds=60)
        self.assertEqual(limiter.allow("127.0.0.1", now=100), (True, 0))
        self.assertEqual(limiter.allow("127.0.0.1", now=101), (True, 0))
        allowed, retry_after = limiter.allow("127.0.0.1", now=102)
        self.assertFalse(allowed)
        self.assertEqual(retry_after, 58)
        self.assertEqual(limiter.allow("127.0.0.1", now=160), (True, 0))

    def test_clients_have_independent_buckets(self):
        limiter = SlidingWindowRateLimiter(requests_per_window=1)
        self.assertTrue(limiter.allow("client-a", now=10)[0])
        self.assertFalse(limiter.allow("client-a", now=11)[0])
        self.assertTrue(limiter.allow("client-b", now=11)[0])

    def test_client_table_is_bounded(self):
        limiter = SlidingWindowRateLimiter(requests_per_window=1, max_clients=1)
        self.assertTrue(limiter.allow("client-a", now=10)[0])
        self.assertFalse(limiter.allow("client-b", now=11)[0])
        self.assertTrue(limiter.allow("client-b", now=70)[0])

    def test_rejects_invalid_configuration(self):
        with self.assertRaises(ValueError):
            SlidingWindowRateLimiter(requests_per_window=0)
        with self.assertRaises(ValueError):
            SlidingWindowRateLimiter(window_seconds=float("nan"))
        with self.assertRaises(ValueError):
            SlidingWindowRateLimiter(max_clients=0)


if __name__ == "__main__":
    unittest.main()
