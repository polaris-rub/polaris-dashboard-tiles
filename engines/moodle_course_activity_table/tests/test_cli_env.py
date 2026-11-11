"""Kommandozeile: Token und URL als Argumente oder aus der Umgebung (Runner-Betrieb)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_main(args, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k not in ("ANALYTICS_TOKEN", "POLARIS_URL")}
    env.update(env_extra or {})
    return subprocess.run([sys.executable, "main.py", *args], cwd=ENGINE_DIR, env=env,
                          capture_output=True, text=True, timeout=60)


def write_empty_statements(directory):
    path = os.path.join(directory, "statements.json")
    with open(path, "w") as handle:
        json.dump([], handle)
    return path


class CliEnvTest(unittest.TestCase):
    def test_missing_token_and_url_is_an_error(self):
        result = run_main([])
        self.assertEqual(result.returncode, 2)
        self.assertIn("ANALYTICS_TOKEN", result.stderr)

    def test_environment_is_used_when_no_arguments_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_empty_statements(tmp)
            result = run_main(["--local-file", path],
                              {"ANALYTICS_TOKEN": "test-token", "POLARIS_URL": "https://polaris.invalid"})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_positional_arguments_still_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_empty_statements(tmp)
            result = run_main(["test-token", "https://polaris.invalid", "--local-file", path])
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
