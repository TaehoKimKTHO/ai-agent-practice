"""기능 · 테스트 ID 검사 (문제 3). 공통 로직은 catalog/tests/ids.py.

실제 매핑(notes/FEATURE_MAP.md)과 테스트 주석을 읽어 어긋나는 곳을 잡는다. 문제 3의 행과 test_3_*.py를 본다.
"""
from django.test import SimpleTestCase

from catalog.tests import ids


class FeatureMapIds(SimpleTestCase):
    def setUp(self):
        self.rows, self.tests = ids.load()

    def test_ids_format_and_duplicates_in_map_and_comments(self):
        errors = ids.global_errors(self.rows, self.tests)
        self.assertEqual(errors, [], ids.report(errors))

    def test_ids_map_matches_test_comments_problem_3(self):
        errors = ids.problem_errors(self.rows, self.tests, 3)
        self.assertEqual(errors, [], ids.report(errors))
