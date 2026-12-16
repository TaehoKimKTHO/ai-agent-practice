"""문제 2 회원가 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

번호는 harness/CONTRACT-2.md 「재현 테스트」 표의 번호다. 정답은 docs/rules-2.md로 계산한 값이다.
  호두 깜빠뉴 정가 4,350원, 골드 10%: 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 3,910원, 2개 → 7,820원
  골드 15%: 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원, 배너 「골드 회원 15% 할인」
이 파일은 도우미를 따로 만들지 않고 제공 도구(factories · pricing_flow · harness/problems/p2_member_price)만 쓴다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report

GOLD_10 = {"basic": 0, "gold": 10}
GOLD_15 = {"basic": 0, "gold": 15}


class MemberPriceProblem(TestCase):
    def setUp(self):
        bread = make_category("하드빵", "hard-bread", 1)
        self.product = make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    @override_settings(MEMBER_DISCOUNT_RATES=GOLD_10)
    def test_c1_cart_unit_equals_detail_price(self):
        # Given: 골드 10%, 호두 깜빠뉴(정가 4,350원)
        # When: 상세 → 장바구니(2개) → 주문 흐름
        seen = screen_prices(self.client, self.product.slug, quantity=2, tier="gold")
        # Then: 상세 회원가 3,910원, 장바구니 단가도 같은 값
        self.assertEqual(seen["detail"], "3,910원", f"상세 회원가 4,350 × 90 ÷ 100 = 3,915 → 3,910원, 화면 {seen['detail']}")
        self.assertEqual(seen["cart_unit"], seen["detail"],
                         f"골드 호두 깜빠뉴: 장바구니 단가는 상세 회원가({seen['detail']})와 같아야 한다(규칙 3,910원), 장바구니 {seen['cart_unit']}")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-002
    @override_settings(MEMBER_DISCOUNT_RATES=GOLD_10)
    def test_c1_cart_total_equals_order_total(self):
        # Given: 골드 10%, 호두 깜빠뉴(정가 4,350원)
        # When: 장바구니(2개) → 주문 흐름
        seen = screen_prices(self.client, self.product.slug, quantity=2, tier="gold")
        # Then: 주문 금액 · 장바구니 줄 금액 · 합계가 모두 3,910 × 2 = 7,820원
        self.assertEqual(seen["order_total"], "7,820원", f"주문 금액 3,910 × 2 = 7,820원, 화면 {seen['order_total']}")
        self.assertEqual(seen["cart_line"], "7,820원", f"장바구니 줄 금액 3,910 × 2 = 7,820원, 화면 {seen['cart_line']}")
        self.assertEqual(seen["cart_total"], seen["order_total"],
                         f"장바구니 합계({seen['cart_total']})는 주문 금액({seen['order_total']})과 같아야 한다(규칙 7,820원)")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_discount_setting_followed_by_five_screens(self):
        # Given: 테스트 안에서만 골드 할인율을 15%로 덮어쓴다
        with override_settings(MEMBER_DISCOUNT_RATES=GOLD_15):
            # When: 같은 흐름을 따라 하고 다섯 곳에 보이는 값을 읽는다
            report = follow_report(screen_prices(self.client, self.product.slug, quantity=2, tier="gold"))
        # Then: 다섯 곳 모두 규칙값(3,690원 · 「골드 회원 15% 할인」)을 따른다
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report),
                         "할인율을 15%로 덮어쓰면 목록 · 상세 · 장바구니 · 주문은 3,690원, 배너는 「골드 회원 15% 할인」이어야 한다. " + describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_discount_setting_read_in_one_place(self):
        # Given: 앱 코드(화면은 열지 않는다)
        # When: 제공 도구로 소스를 읽는다
        reads = source_report()["setting_reads"]
        # Then: 설정 참조 1곳
        self.assertEqual(len(reads), 1, f"할인율 설정(MEMBER_DISCOUNT_RATES)을 읽는 곳은 1곳이어야 한다. 지금 {len(reads)}곳: {reads}")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-002
    def test_g2_no_discount_numbers_in_screen_code(self):
        # Given: 앱 코드(화면은 열지 않는다)
        # When: 제공 도구로 소스를 읽는다
        literals = source_report()["literals"]
        # Then: 하드코딩 0곳
        self.assertEqual(literals, [], f"화면 코드(뷰 · 템플릿)에 할인 숫자 · 문구를 직접 적은 곳은 0곳이어야 한다. 지금 {len(literals)}곳: {literals}")
