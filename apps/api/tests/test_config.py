import os
import unittest
from unittest.mock import patch

from app.config import database_url_from_environment


class DatabaseUrlTests(unittest.TestCase):
    def test_trims_environment_whitespace(self):
        with patch.dict(os.environ, {"VITALX_DATABASE_URL": "sqlite:///example.db\r\n"}):
            self.assertEqual(database_url_from_environment(), "sqlite:///example.db")


if __name__ == "__main__":
    unittest.main()
