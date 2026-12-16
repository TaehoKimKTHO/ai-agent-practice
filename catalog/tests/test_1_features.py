"""문제 1 상품 목록 — 회귀 테스트(지킬 기능: 고치기 전후 모두 통과).

정답은 docs/rules-1.md로 계산한 값이다(지금 화면 값을 베끼지 않았다). 번호는 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
화면에 보이는 글자(표의 칸)로 확인하고, 쿼리 모양이나 함수 이름은 보지 않는다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_ingredient, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)  # 상품 상세에서 리뷰 제목 옆 평균 별점


class ProductListFeatures(TestCase):
    def setUp(self):
        # 재료를 이름 가나다순과 정반대 순서로 먼저 만들어 둔다. 재료를 가나다순으로 정렬하지 않고 넣은 순서대로
        # 읽는 코드는 어느 테스트에서든 틀린 순서로 보이게 된다. (가나다순: 달걀 < 밀가루 < 버터 < 설탕 < 호두)
        for name in ["호두", "설탕", "버터", "밀가루", "달걀"]:
            make_ingredient(name)

    def rows(self, url="/products/"):
        return read_rows(self.client.get(url).content)

    def row(self, product_name, url="/products/"):
        return by_name(self.rows(url))[product_name]

    def detail_rating(self, product):
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        found = DETAIL_RATING.search(html)
        return " ".join(found.group(1).split()) if found else None

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        cake = make_category("케이크", "cake", 1)
        for name in ["가 케이크", "나 케이크", "다 케이크"]:
            make_product(name, cake)
        make_product("판매중지 케이크", cake, is_active=False)
        shown = names(self.rows())
        self.assertEqual(shown, ["가 케이크", "나 케이크", "다 케이크"],
                         f"판매 중 3개 + 판매 중지 1개 → 정답 3줄, 화면 {len(shown)}줄: {shown}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", 2)  # 종류 순서(2)가 뒤지만 먼저 만든다
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("가나 식빵", bread)  # 이름만으로 정렬하면 맨 앞이 된다
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "가나 식빵", "우유 식빵"],
                         "케이크(1) 안 가나다순 → 식빵(2) 안 가나다순")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_sorted_and_cut(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료 다섯", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(self.row("재료 다섯")["ingredients"], "달걀, 밀가루, 버터 외 2개",
                         "재료 5개 → 가나다순 3개 + 「외 2개」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_two_three_four_ingredients_boundary(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료 둘", cake, ingredients=["밀가루", "달걀"])
        make_product("재료 셋", cake, ingredients=["버터", "달걀", "밀가루"])
        make_product("재료 넷", cake, ingredients=["설탕", "버터", "밀가루", "달걀"])
        rows = by_name(self.rows())
        self.assertEqual(rows["재료 둘"]["ingredients"], "달걀, 밀가루", "재료 2개 → 그대로")
        self.assertEqual(rows["재료 셋"]["ingredients"], "달걀, 밀가루, 버터", "재료 3개 → 「외」를 붙이지 않는다")
        self.assertEqual(rows["재료 넷"]["ingredients"], "달걀, 밀가루, 버터 외 1개", "재료 4개 → 「외 1개」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sums_open_stores_only(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        make_product("재고 합산", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5])
        self.assertEqual(self.row("재고 합산")["stock"], "7개",
                         "본점 3개 + 강남점 4개 = 7개(휴업 수원점 10개는 뺀다, 리뷰 2개가 있어도 합이 불어나지 않는다)")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_soldout_boundary_zero_and_one(self):
        cake = make_category("케이크", "cake", 1)
        main, closed = make_store("본점"), make_store("수원점", is_open=False)
        make_product("영업 0개", cake, stocks=[(main, 0)])
        make_product("영업 1개", cake, stocks=[(main, 1)])
        make_product("영업 0 휴업 5", cake, stocks=[(main, 0), (closed, 5)])
        make_product("재고 없음", cake)
        rows = by_name(self.rows())
        self.assertEqual(rows["영업 0개"]["stock"], "품절", "영업 매장 재고 0개 → 품절")
        self.assertEqual(rows["영업 1개"]["stock"], "1개", "영업 매장 재고 1개 → 1개")
        self.assertEqual(rows["영업 0 휴업 5"]["stock"], "품절", "영업 0개 + 휴업 5개 → 품절")
        self.assertEqual(rows["재고 없음"]["stock"], "품절", "재고 행 없음 → 품절")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_half_rounds_up_hidden_excluded(self):
        cake = make_category("케이크", "cake", 1)
        make_product("별점 경계", cake, reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(self.row("별점 경계")["rating"], "4.3 (4)",
                         "보이는 4 · 4 · 5 · 4 → 17 ÷ 4 = 4.25 → 4.3(리뷰 4개), 숨김 1개는 뺀다")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_other_averages(self):
        cake = make_category("케이크", "cake", 1)
        make_product("별점 올림", cake, reviews=[5, 5, 4])
        make_product("별점 내림", cake, reviews=[4, 4, 5])
        make_product("별점 정수", cake, reviews=[4, 4])
        rows = by_name(self.rows())
        self.assertEqual(rows["별점 올림"]["rating"], "4.7 (3)", "14 ÷ 3 = 4.67 → 4.7")
        self.assertEqual(rows["별점 내림"]["rating"], "4.3 (3)", "13 ÷ 3 = 4.33 → 4.3")
        self.assertEqual(rows["별점 정수"]["rating"], "4.0 (2)", "8 ÷ 2 = 4.0 → 소수 첫째 자리까지 4.0")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_visible_reviews(self):
        cake = make_category("케이크", "cake", 1)
        make_product("리뷰 없음 상품", cake)
        make_product("숨김만 있는 상품", cake, reviews=[(1, True)])
        rows = by_name(self.rows())
        self.assertEqual(rows["리뷰 없음 상품"]["rating"], "리뷰 없음", "리뷰 0개 → 리뷰 없음")
        self.assertEqual(rows["숨김만 있는 상품"]["rating"], "리뷰 없음", "보이는 리뷰 0개(숨김 1개) → 리뷰 없음")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", 1)
        make_product("링크 상품", cake, slug="cake-001")
        self.assertEqual(self.row("링크 상품")["href"], "/products/cake-001/", "slug cake-001 → /products/cake-001/")
        self.assertEqual(self.client.get("/products/cake-001/").status_code, 200, "링크를 따라가면 상세 화면이 열린다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_and_review_change_show_next_request(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("바뀌는 상품", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 4, 5, 4])
        first = self.row("바뀌는 상품")
        self.assertEqual((first["stock"], first["rating"]), ("7개", "4.3 (4)"), "처음: 재고 3 + 4 = 7 · 별점 17 ÷ 4 = 4.25 → 4.3")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        Review.objects.create(product=product, rating=1)
        second = self.row("바뀌는 상품")
        self.assertEqual(second["stock"], "12개", "본점 재고 3 → 8로 바꾼 뒤 새로 열면 8 + 4 = 12개")
        self.assertEqual(second["rating"], "3.6 (5)", "별점 1 리뷰를 더한 뒤 새로 열면 18 ÷ 5 = 3.6(리뷰 5개)")

    # 상품 상세의 리뷰 옆 평균 별점도 목록과 같은 방식(숨김 리뷰를 뺀 평균, 소수 첫째 자리 반올림)으로 보인다
    def test_r8_detail_rating_same_rule(self):
        cake = make_category("케이크", "cake", 1)
        rated = make_product("상세 별점", cake, reviews=[4, 4, 5, 4, (1, True)])
        empty = make_product("상세 리뷰 없음", cake)
        self.assertEqual(self.detail_rating(rated), "4.3 (4)", "상세: 보이는 4 · 4 · 5 · 4 → 4.25 → 4.3(리뷰 4개), 숨김 1개는 뺀다")
        self.assertEqual(self.detail_rating(empty), "리뷰 없음", "상세: 리뷰 0개 → 리뷰 없음")

    # 종류를 고르면 그 종류의 판매 중인 상품만 보인다
    def test_r9_category_filter(self):
        cake, bread = make_category("케이크", "cake", 1), make_category("식빵", "bread", 2)
        make_product("가 케이크", cake)
        make_product("나 케이크", cake)
        make_product("판매중지 케이크", cake, is_active=False)
        make_product("우유 식빵", bread)
        self.assertEqual(names(self.rows("/products/?category=cake")), ["가 케이크", "나 케이크"],
                         "케이크만(판매 중 2개, 판매 중지 1개 제외)")
        self.assertEqual(names(self.rows("/products/?category=bread")), ["우유 식빵"], "식빵만(1개)")

    # 각 상품의 종류 이름이 종류 칸에 보인다
    def test_r10_category_column(self):
        cake, bread = make_category("케이크", "cake", 1), make_category("식빵", "bread", 2)
        make_product("종류 케이크", cake)
        make_product("종류 식빵", bread)
        rows = by_name(self.rows())
        self.assertEqual(rows["종류 케이크"]["category"], "케이크", "케이크 상품 → 종류 칸 「케이크」")
        self.assertEqual(rows["종류 식빵"]["category"], "식빵", "식빵 상품 → 종류 칸 「식빵」")
