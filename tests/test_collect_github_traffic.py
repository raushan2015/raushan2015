import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from scripts import collect_github_traffic as collector


class TrafficCollectorTests(unittest.TestCase):
    def test_metadata_404_is_skippable_but_other_errors_are_not(self):
        for status, endpoint, expected in [
            (404, "", collector.RepositoryUnavailableError),
            (404, "views", collector.GitHubApiError),
            (401, "", collector.GitHubApiError),
            (451, "", collector.RepositoryBlockedError),
        ]:
            error = urllib.error.HTTPError("https://api.github.com", status, "error", {}, io.BytesIO(b"{}"))
            with self.subTest(status=status, endpoint=endpoint), patch.object(collector.urllib.request, "urlopen", side_effect=error):
                with self.assertRaises(expected) as raised:
                    collector.api_get("raushan2015/example", endpoint)
                self.assertIs(type(raised.exception), expected)
                error.close()

    def test_only_verified_public_repositories_are_collected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repos = root / "repos.json"
            repos.write_text(json.dumps(["raushan2015/missing", "raushan2015/private", "raushan2015/public"]))
            data = root / "traffic.json"
            readme = root / "README.md"
            readme.write_text(f"{collector.README_START}\n{collector.README_END}")

            def api(repo, endpoint=""):
                if repo.endswith("missing"):
                    raise collector.RepositoryUnavailableError("unavailable")
                if repo.endswith("private"):
                    return {"private": True, "visibility": "private"}
                if not endpoint:
                    return {"private": False, "visibility": "public"}
                if endpoint.startswith("popular/"):
                    return []
                return {"count": 1, "uniques": 1, endpoint: []}

            with patch.multiple(collector, TOKEN="token", REPOS_FILE=repos, DATA_FILE=data, README_FILE=readme), patch.object(collector, "api_get", side_effect=api):
                self.assertEqual(collector.main(), 0)
            result = json.loads(data.read_text())
            self.assertEqual(list(result["repositories"]), ["raushan2015/public"])
            self.assertEqual(result["repositories_configured"], ["raushan2015/public"])


if __name__ == "__main__":
    unittest.main()
