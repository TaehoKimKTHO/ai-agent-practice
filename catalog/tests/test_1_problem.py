"""문제 1 상품 목록 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

번호는 harness/CONTRACT-1.md 「재현 테스트」 표의 번호다. 통과 조건은 그 표에 적힌 값이다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8  # 검증 기준 G1 통과 조건: 쿼리 8개 이하


class ProductListProblem(TestCase):
    def queries_for_list(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_independent_of_products(self):
        category = make_category("대량", "bulk", display_order=99)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        few = self.queries_for_list()
        make_products(20, category, stores)
        many = self.queries_for_list()
        self.assertEqual(
            (many - few, many <= MAX_QUERIES), (0, True),
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가). "
            f"정답: 증가 0개, 쿼리 {MAX_QUERIES}개 이하",
        )
