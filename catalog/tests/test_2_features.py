"""문제 2 회원가 — 회귀 테스트(지킬 기능: 고치기 전후 모두 통과).

정답은 docs/rules-2.md(P1~P4)로 계산한 값이다(지금 화면 값을 베끼지 않았다). 번호는 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.
정답 데이터셋(notes/keep-2.md · 검증 기준 표)의 한 줄 = subTest 한 행이다. 화면에 보이는 글자와 저장된 데이터 수로 확인한다.
장바구니의 호두 깜빠뉴(4,350원) 단가는 지금 틀린 알려진 버그라서 재현 테스트 C1(test_2_problem.py)이 맡고, 여기서는 쓰지 않는다.

새 도우미를 만들지 않는다. 제공 도구(factories · pricing_flow의 screen_prices · set_tier)와 Django 내장 확인(assertContains)만 쓴다.
"""

from django.test import TestCase, override_settings

from catalog.models import Order
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pricing_flow import screen_prices, set_tier

GOLD_10 = {"basic": 0, "gold": 10}
# 정가 → 골드 10%일 때 규칙(P2: 정가 × 90 ÷ 100, 10원 미만 버림)으로 계산한 회원가
#   4,350 × 90 ÷ 100 = 3,915 → 3,910 (끝자리 5: 반올림이면 3,920이 되는 경계)
#   5,000 × 90 ÷ 100 = 4,500 → 4,500 (버릴 끝자리 없음)
#   2,990 × 90 ÷ 100 = 2,691 → 2,690 (끝자리 1)
GOLD_PRICE = {4350: 3910, 5000: 4500, 2990: 2690}


class PricingFeatures(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_everywhere(self):
        bread = make_category("빵", "bread", 1)
        for price in GOLD_PRICE:  # 정답 데이터셋: 정가 4,350 · 5,000 · 2,990원 상품을 일반 등급으로 → 정가 그대로
            with self.subTest(price=price):
                # Given: 일반 등급으로 볼 정가 상품
                product = make_product(f"일반 {price}", bread, price=price)
                # When: 목록 → 상세 → 장바구니(2개) → 주문 흐름
                seen = screen_prices(self.client, product.slug, quantity=2, tier="basic")
                # Then: 모든 화면에 정가, 줄 금액 · 합계 · 주문 금액은 정가 × 2, 배너 없음
                expected = {"list": f"{price:,}원", "detail": f"{price:,}원", "cart_unit": f"{price:,}원", "cart_line": f"{price * 2:,}원",
                            "cart_total": f"{price * 2:,}원", "order_unit": f"{price:,}원", "order_total": f"{price * 2:,}원", "banner": ""}
                self.assertEqual(seen, expected, f"일반 등급 2개: 정답 {expected}, 화면 {seen}")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_in_list_detail_and_order_floors_to_ten(self):
        bread = make_category("빵", "bread", 1)
        for price, member in GOLD_PRICE.items():  # 정답 데이터셋: 4,350 → 3,910 · 5,000 → 4,500 · 2,990 → 2,690 (골드 10%)
            with self.subTest(price=price):
                # Given: 골드 등급으로 볼 정가 상품
                product = make_product(f"골드 {price}", bread, price=price)
                # When: 목록 → 상세 → 장바구니(2개) → 주문 흐름
                seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")
                # Then: 목록 · 상세 · 주문 단가가 정가 × 90 ÷ 100에서 10원 미만을 버린 값
                actual = (seen["list"], seen["detail"], seen["order_unit"])
                self.assertEqual(actual, (f"{member:,}원",) * 3,
                                 f"골드 10%: {price} × 90 ÷ 100 → {member} (10원 미만 버림, 반올림 아님). (목록, 상세, 주문 단가) 화면 {actual}")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-002
    def test_p2_gold_price_in_cart_when_rounding_and_floor_agree(self):
        bread = make_category("빵", "bread", 1)
        for price in (5000, 2990):  # 4,350(반올림과 버림이 갈리는 정가)의 장바구니 단가는 재현 테스트 C1이 맡는다
            with self.subTest(price=price):
                # Given: 골드 등급으로 볼 정가 상품
                product = make_product(f"장바구니 {price}", bread, price=price)
                # When: 목록 → 상세 → 장바구니(2개) → 주문 흐름
                seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")
                # Then: 장바구니 단가가 규칙으로 계산한 회원가
                self.assertEqual(seen["cart_unit"], f"{GOLD_PRICE[price]:,}원",
                                 f"골드 10% 장바구니 단가: {price} → {GOLD_PRICE[price]:,}원, 화면 {seen['cart_unit']}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_cart_line_is_unit_times_quantity_and_total_is_sum(self):
        bread = make_category("빵", "bread", 1)
        five, cheap = make_product("줄 금액 5000", bread, price=5000), make_product("줄 금액 2990", bread, price=2990)
        # 정답 데이터셋: (등급, 5,000원 상품의 (단가, 줄 금액), 2,990원 상품의 (단가, 줄 금액), 합계) — 수량은 각각 2개 · 3개
        dataset = [
            ("gold", ("4,500원", "9,000원"), ("2,690원", "8,070원"), "17,070원"),  # 4,500 × 2 · 2,690 × 3 → 9,000 + 8,070
            ("basic", ("5,000원", "10,000원"), ("2,990원", "8,970원"), "18,970원"),  # 5,000 × 2 · 2,990 × 3 → 10,000 + 8,970
        ]
        for tier, (five_unit, five_line), (cheap_unit, cheap_line), total in dataset:
            with self.subTest(tier=tier):
                # Given: 등급을 고르고 5,000원 × 2개 + 2,990원 × 3개를 담은 장바구니
                set_tier(self.client, tier)
                self.client.post("/cart/clear/")
                self.client.post(f"/cart/add/{five.slug}/", {"quantity": 2})
                self.client.post(f"/cart/add/{cheap.slug}/", {"quantity": 3})
                # When: 장바구니를 연다
                response = self.client.get("/cart/")
                # Then: 줄마다 단가 · 수량 · 줄 금액, 그리고 합계
                for product, unit, quantity, line in ((five, five_unit, 2, five_line), (cheap, cheap_unit, 3, cheap_line)):
                    row = (f'<tr data-line="{product.slug}"><td data-col="name"><a href="/products/{product.slug}/">{product.name}</a></td>'
                           f'<td data-col="unit_price" class="num">{unit}</td><td data-col="quantity" class="num">{quantity}</td>'
                           f'<td data-col="line_total" class="num">{line}</td></tr>')
                    self.assertContains(response, row, html=True, msg_prefix=f"{tier}: 단가 × 수량 = 줄 금액. 정답 {unit} × {quantity} = {line}")
                self.assertContains(response, f'<strong id="cart-total">{total}</strong>', html=True, msg_prefix=f"{tier}: 합계 = 줄 금액의 합 {total}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_order_lines_and_total_match_cart_rule(self):
        bread = make_category("빵", "bread", 1)
        five, cheap = make_product("주문 줄 5000", bread, price=5000), make_product("주문 줄 2990", bread, price=2990)
        # 정답 데이터셋: (등급, 5,000원 상품의 (단가, 줄 금액), 2,990원 상품의 (단가, 줄 금액), 주문 금액) — 수량은 각각 2개 · 3개
        dataset = [
            ("gold", ("4,500원", "9,000원"), ("2,690원", "8,070원"), "17,070원"),  # 4,500 × 2 · 2,690 × 3 → 9,000 + 8,070
            ("basic", ("5,000원", "10,000원"), ("2,990원", "8,970원"), "18,970원"),  # 5,000 × 2 · 2,990 × 3 → 10,000 + 8,970
        ]
        for tier, (five_unit, five_line), (cheap_unit, cheap_line), total in dataset:
            with self.subTest(tier=tier):
                # Given: 등급을 고르고 5,000원 × 2개 + 2,990원 × 3개를 담은 장바구니
                set_tier(self.client, tier)
                self.client.post("/cart/clear/")
                self.client.post(f"/cart/add/{five.slug}/", {"quantity": 2})
                self.client.post(f"/cart/add/{cheap.slug}/", {"quantity": 3})
                # When: 주문한다
                response = self.client.post("/order/", follow=True)
                # Then: 주문 완료 화면의 줄마다 단가 · 수량 · 줄 금액, 그리고 주문 금액
                for product, unit, quantity, line in ((five, five_unit, 2, five_line), (cheap, cheap_unit, 3, cheap_line)):
                    row = (f'<tr data-line="{product.slug}"><td data-col="name">{product.name}</td>'
                           f'<td data-col="unit_price" class="num">{unit}</td><td data-col="quantity" class="num">{quantity}</td>'
                           f'<td data-col="line_total" class="num">{line}</td></tr>')
                    self.assertContains(response, row, html=True, msg_prefix=f"{tier}: 주문 줄 정답 {unit} × {quantity} = {line}")
                self.assertContains(response, f'<strong id="order-total">{total}</strong>', html=True, msg_prefix=f"{tier}: 주문 금액 = 줄 금액의 합 {total}")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    @override_settings(MEMBER_DISCOUNT_RATES=GOLD_10)
    def test_p4_banner_shows_applied_rate_on_every_screen(self):
        # Given: 골드 10%, 장바구니에 담은 상품
        bread = make_category("빵", "bread", 1)
        product = make_product("배너 상품", bread, price=4350)
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        self.client.post(f"/cart/add/{product.slug}/", {"quantity": 1})
        # When: 주문 완료 화면을 열고, 장바구니를 다시 채워 나머지 화면도 연다
        order_page = self.client.post("/order/", follow=True)
        self.client.post(f"/cart/add/{product.slug}/", {"quantity": 1})
        screens = {
            "홈": self.client.get("/"), "목록": self.client.get("/products/"), "상세": self.client.get(f"/products/{product.slug}/"),
            "장바구니": self.client.get("/cart/"), "주문 완료": order_page,
        }
        # Then: 정답 데이터셋 — 다섯 화면 모두 「골드 회원 10% 할인」
        for name, response in screens.items():
            with self.subTest(screen=name):
                self.assertContains(response, '<span class="banner" id="member-banner">골드 회원 10% 할인</span>', html=True,
                                    msg_prefix=f"할인율 10%면 {name} 배너는 「골드 회원 10% 할인」")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-002
    def test_p4_basic_tier_has_no_banner(self):
        # Given: 일반 등급
        bread = make_category("빵", "bread", 1)
        product = make_product("배너 없는 상품", bread, price=4350)
        set_tier(self.client, "basic")
        # When: 홈 · 목록 · 상세 · 장바구니를 연다
        screens = {url: self.client.get(url) for url in ("/", "/products/", f"/products/{product.slug}/", "/cart/")}
        # Then: 정답 데이터셋 — 홈 · 목록 · 상세 · 장바구니 모두 배너 없음
        for url, response in screens.items():
            with self.subTest(url=url):
                self.assertNotContains(response, 'id="member-banner"', msg_prefix=f"일반 등급에는 {url}에 할인 배너가 없다")

    # 기능: 상품 상세에 재료 · 영업 매장 재고 · 보이는 리뷰 목록이 보인다 (P5) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_p5_detail_shows_ingredients_open_stocks_and_visible_reviews(self):
        # Given: 재료 3개, 영업 매장 2곳 + 휴업 매장 1곳 재고, 보이는 리뷰 2개 + 숨김 리뷰 1개
        bread = make_category("빵", "bread", 1)
        open_a, open_b, closed = make_store("가매장"), make_store("나매장"), make_store("다매장", is_open=False)
        product = make_product("상세 상품", bread, price=4350, ingredients=["호두", "밀가루", "버터"],
                               stocks=[(open_b, 5), (open_a, 3), (closed, 10)], reviews=[4, 5, (1, True)])
        # When: 상품 상세를 연다
        response = self.client.get(f"/products/{product.slug}/")
        html = response.content.decode("utf-8")
        # Then: 재료 가나다순 · 영업 매장 재고 · 최근 순 보이는 리뷰, 휴업 매장과 숨김 리뷰는 없음
        self.assertContains(response, "<p>재료: 밀가루, 버터, 호두</p>", html=True, msg_prefix="재료는 가나다순 전부(밀가루, 버터, 호두)")
        self.assertContains(response, "<p>가매장: 3개</p>", html=True, msg_prefix="영업 중인 가매장 재고 3개")
        self.assertContains(response, "<p>나매장: 5개</p>", html=True, msg_prefix="영업 중인 나매장 재고 5개")
        self.assertLess(html.index("가매장: 3개"), html.index("나매장: 5개"), "매장은 이름 가나다순")
        self.assertNotContains(response, "다매장", msg_prefix="휴업 매장(다매장 10개)은 보이지 않는다")
        self.assertContains(response, "★5", msg_prefix="보이는 리뷰 별점 5")
        self.assertContains(response, "★4", msg_prefix="보이는 리뷰 별점 4")
        self.assertLess(html.index("★5"), html.index("★4"), "리뷰는 최근 것(나중에 만든 5점)이 먼저")
        self.assertNotContains(response, "★1", msg_prefix="숨김 리뷰(별점 1)는 보이지 않는다")

    # 기능: 상품 상세에 재료 · 영업 매장 재고 · 보이는 리뷰 목록이 보인다 (P5) · F-PRICING-008 · T-PRICING-008-FUNC-002
    def test_p5_detail_empty_states(self):
        # Given: 재료 · 리뷰가 없고 재고가 휴업 매장 7개뿐인 상품
        bread = make_category("빵", "bread", 1)
        closed = make_store("휴업매장", is_open=False)
        product = make_product("빈 상세 상품", bread, price=4350, stocks=[(closed, 7)])
        # When: 상품 상세를 연다
        response = self.client.get(f"/products/{product.slug}/")
        # Then: 빈 상태 문구가 보이고 휴업 매장은 보이지 않는다
        self.assertContains(response, '<span class="muted">등록된 재료 없음</span>', html=True, msg_prefix="재료 0개 → 등록된 재료 없음")
        self.assertContains(response, '<p class="soldout">품절</p>', html=True, msg_prefix="영업 중인 매장 재고 없음(휴업 매장만 7개) → 품절")
        self.assertContains(response, '<p class="muted">리뷰 없음</p>', html=True, msg_prefix="리뷰 0개 → 리뷰 없음")
        self.assertNotContains(response, "휴업매장", msg_prefix="휴업 매장은 보이지 않는다")

    # 기능: 주문하면 주문 줄과 주문 합계가 저장되고 장바구니가 비워진다 (P6) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p6_order_saves_lines_and_total_and_empties_cart(self):
        # Given: 골드로 5,000원 × 2개 + 2,990원 × 1개를 담은 장바구니
        bread = make_category("빵", "bread", 1)
        five, cheap = make_product("저장 5000", bread, price=5000), make_product("저장 2990", bread, price=2990)
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        self.client.post(f"/cart/add/{five.slug}/", {"quantity": 2})
        self.client.post(f"/cart/add/{cheap.slug}/", {"quantity": 1})
        # When: 주문한다
        self.client.post("/order/")
        # Then: 주문 1건, 줄 2개, 합계 9,000 + 2,690 = 11,690원, 장바구니 비워짐
        self.assertEqual(Order.objects.count(), 1, "주문 1건이 저장된다")
        order = Order.objects.get()
        lines = {line.product.slug: (line.quantity, line.unit_price, line.line_total) for line in order.lines.all()}
        # 골드: 5,000 → 4,500 × 2 = 9,000 · 2,990 → 2,690 × 1 = 2,690
        self.assertEqual(lines, {five.slug: (2, 4500, 9000), cheap.slug: (1, 2690, 2690)}, f"주문 줄(수량, 단가, 금액) 정답 2줄, 저장 {lines}")
        self.assertEqual((order.tier, order.total), ("gold", 11690), f"주문 등급 gold · 합계 11,690원, 저장 {(order.tier, order.total)}")
        self.assertContains(self.client.get("/cart/"), "장바구니가 비어 있습니다", msg_prefix="주문 뒤 장바구니는 비워진다")

    # 기능: 주문하면 주문 줄과 주문 합계가 저장되고 장바구니가 비워진다 (P6) · F-PRICING-009 · T-PRICING-009-FUNC-002
    def test_p6_empty_cart_makes_no_order(self):
        # Given: 비어 있는 장바구니
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        # When: 주문한다
        response = self.client.post("/order/")
        # Then: 주문 0건, 장바구니 화면으로 돌아감
        self.assertEqual(Order.objects.count(), 0, "빈 장바구니로 주문하면 주문은 0건")
        self.assertEqual(response.status_code, 302, "빈 장바구니 주문은 장바구니 화면으로 돌려보낸다")
        self.assertEqual(response["Location"], "/cart/", "돌아가는 곳은 장바구니")

    # 기능: 머리글에서 회원 등급을 고르면 지금 보던 화면으로 돌아오고 선택 상태가 유지된다 (P7) · F-PRICING-010 · T-PRICING-010-FUNC-001
    def test_p7_tier_choice_returns_to_current_screen_and_persists(self):
        # Given: 상품 하나
        bread = make_category("빵", "bread", 1)
        product = make_product("등급 상품", bread, price=4350)
        gold_selected = '<option value="gold" selected>골드</option>'
        basic_selected = '<option value="basic" selected>일반</option>'
        # When: 목록 · 상세 · 장바구니에서 각각 골드를 고른다
        for url in ("/products/", f"/products/{product.slug}/", "/cart/"):
            with self.subTest(choose_on=url):
                response = self.client.post("/member/tier/", {"tier": "gold", "next": url})
                # Then: 정답 데이터셋 — 고른 화면으로 돌아온다
                self.assertEqual((response.status_code, response["Location"]), (302, url), f"{url}에서 골드를 고르면 {url}로 돌아온다")
        # Then: 이후 홈 · 목록 · 상세 · 장바구니 머리글에서 골드가 선택돼 있고 「적용」 버튼이 있다
        for url in ("/", "/products/", f"/products/{product.slug}/", "/cart/"):
            with self.subTest(selected_on=url):
                response = self.client.get(url)
                self.assertContains(response, gold_selected, html=True, msg_prefix=f"{url}: 골드가 선택된 채로 보인다")
                self.assertNotContains(response, basic_selected, html=True, msg_prefix=f"{url}: 일반은 선택되지 않는다")
                self.assertContains(response, 'id="tier-apply"', msg_prefix=f"{url}: 「적용」 버튼이 머리글에 있다")
        # When: 일반으로 되돌린다
        self.client.post("/member/tier/", {"tier": "basic", "next": "/products/"})
        response = self.client.get("/products/")
        # Then: 일반이 선택되고 회원가 칸이 없다
        self.assertContains(response, basic_selected, html=True, msg_prefix="일반으로 되돌리면 일반이 선택된다")
        self.assertNotContains(response, gold_selected, html=True, msg_prefix="골드는 선택 해제된다")
        self.assertNotContains(response, 'data-col="member_price"', msg_prefix="일반 등급에는 회원가 칸이 없다")

    # 기능: 머리글에서 회원 등급을 고르면 지금 보던 화면으로 돌아오고 선택 상태가 유지된다 (P7) · F-PRICING-010 · T-PRICING-010-FUNC-002
    def test_p7_unknown_tier_is_ignored(self):
        # Given: 골드를 고른 상태
        set_tier(self.client, "gold")
        # When: 모르는 등급을 보낸다
        self.client.post("/member/tier/", {"tier": "platinum", "next": "/products/"})
        # Then: 이전 등급(골드)이 유지된다
        self.assertContains(self.client.get("/"), '<option value="gold" selected>골드</option>', html=True,
                            msg_prefix="모르는 등급(platinum)은 무시하고 골드가 그대로 유지된다")
