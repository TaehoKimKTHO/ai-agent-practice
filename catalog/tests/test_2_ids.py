"""기능 · 테스트 ID 검사 (문제 2). 공통 로직은 catalog/tests/ids.py.

- 실제 매핑(notes/FEATURE_MAP.md)과 테스트 주석을 읽어 어긋나는 곳을 잡는다. 문제 1 · 2의 행을 본다.
- 검사 자신이 어긋남을 잡는지는 가짜 매핑 · 가짜 테스트 줄로 확인한다.
"""
from django.test import SimpleTestCase

from . import ids


class FeatureMapIds(SimpleTestCase):
    def setUp(self):
        self.rows, self.tests = ids.load()

    def test_ids_format_and_duplicates_in_map_and_comments(self):
        errors = ids.global_errors(self.rows, self.tests)
        self.assertEqual(errors, [], ids.report(errors))

    def test_ids_map_matches_test_comments_problem_1(self):
        errors = ids.problem_errors(self.rows, self.tests, 1)
        self.assertEqual(errors, [], ids.report(errors))

    def test_ids_map_matches_test_comments_problem_2(self):
        errors = ids.problem_errors(self.rows, self.tests, 2)
        self.assertEqual(errors, [], ids.report(errors))


MAP_HEAD = "## 문제 2\n\n| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호 |\n|---|---|---|---|---|\n"
BANNER = "# 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001"


def check(map_rows, test_lines):
    rows = ids.parse_map(MAP_HEAD + map_rows)
    tests = ids.parse_test_lines("catalog/tests/test_2_features.py", test_lines)
    return ids.global_errors(rows, tests) + ids.problem_errors(rows, tests, 2)


class IdCheckerCatchesMistakes(SimpleTestCase):
    GOOD_ROW = "| F-PRICING-004 | 배너 | templates/partials/header_extra.html | T-PRICING-004-FUNC-001 → test_p4_banner_rate | P4 |\n"
    GOOD_TEST = [BANNER, "def test_p4_banner_rate(self):", "    pass"]

    def test_ids_checker_accepts_matching_map_and_comment(self):
        self.assertEqual(check(self.GOOD_ROW, self.GOOD_TEST), [])

    def test_ids_checker_skips_row_with_empty_test_cell(self):
        row = "| F-PRICING-005 | 아직 테스트 없는 기능 | catalog/shop_views.py:cart_view | | P5 |\n"
        self.assertEqual(check(row, []), [])

    def test_ids_checker_catches_bad_format(self):
        errors = check("| F-PRICING-4 | 배너 | x | | P4 |\n| F-SHOP-001 | 배너 | x | | P4 |\n", [])
        self.assertEqual(len(errors), 2, errors)

    def test_ids_checker_catches_duplicate_ids(self):
        rows = self.GOOD_ROW + self.GOOD_ROW
        errors = check(rows, self.GOOD_TEST)
        self.assertTrue(any("겹친다" in error for error in errors), errors)

    def test_ids_checker_catches_comment_that_differs_from_map(self):
        wrong = [BANNER.replace("T-PRICING-004-FUNC-001", "T-PRICING-004-FUNC-002"), "def test_p4_banner_rate(self):"]
        errors = check(self.GOOD_ROW, wrong)
        self.assertTrue(any("매핑" in error and "다르다" in error for error in errors), errors)

    def test_ids_checker_catches_missing_comment_id(self):
        errors = check(self.GOOD_ROW, ["# 기능: 헤더 배너", "def test_p4_banner_rate(self):"])
        self.assertTrue(any("ID가 없다" in error for error in errors), errors)

    def test_ids_checker_catches_missing_test_and_wrong_number_prefix(self):
        errors = check(self.GOOD_ROW, [BANNER, "def test_p9_other_name(self):"])
        self.assertTrue(any("찾지 못했다" in error for error in errors), errors)
        row = "| F-PRICING-004 | 배너 | x | T-PRICING-004-FUNC-001 → test_p9_other_name | P4 |\n"
        errors = check(row, [BANNER, "def test_p9_other_name(self):"])
        self.assertTrue(any("로 시작하지 않는다" in error for error in errors), errors)

    def test_ids_checker_catches_comment_id_missing_from_map(self):
        errors = check("", [BANNER, "def test_p4_banner_rate(self):"])
        self.assertTrue(any("매핑에 없다" in error for error in errors), errors)
