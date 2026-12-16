# 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 그 영향 범위의 테스트만 골라 돌리려고 기능 · 코드 · 테스트를 잇는 표다. 선별 · 유지 규칙은 CLAUDE.md 「공통 규칙」, ID 규칙은 「이름 규칙」을 따른다.

- 한 행 = 기능 하나: 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호
- 테스트 칸이 여럿이면 `<br>`로 나눈다. 비어 있으면 아직 테스트를 만들기 전인 기능이다(ID 검사 테스트가 건너뛴다).
- 이 파일은 두 담당(문제 2 · 3)이 직접 쓰지 않는다. 두 담당의 보고를 받아 메인 대화가 한 번에 적는다.
- 「공용」 = 모든 화면이 실행하는 코드. 바뀐 파일이 공용이거나 이 표에 없으면 테스트를 전부 돌린다.
- 문제 1의 테스트는 베이스라인에 고정돼 있어 주석에 ID가 없다. 이 표의 ID가 기준이고, 문제 2 · 3부터는 테스트 주석 끝에도 같은 ID를 적는다.
- 번호는 DOMAIN마다 001부터 「지킬 기능」 표 → 「재현 테스트」 표 순서로 매긴다. 지운 ID는 다시 쓰지 않는다.

## 공용 코드 (모든 화면이 실행한다)

| 코드 (파일:함수) | 공용인 이유 |
|---|---|
| `templates/base.html` | 모든 화면의 바탕 템플릿 |
| `templates/partials/header_extra.html` (공용) | base.html이 머리글에 넣는다: 회원 등급 선택 · 골드 배너 |
| `templates/partials/nav_extra.html` (공용) | base.html이 메뉴에 넣는다: 장바구니 · 픽업 예약 링크 |
| `catalog/context_processors.py:member` (공용) | 모든 템플릿에 회원 등급 · 장바구니 수를 넘긴다 |
| `bakery/settings.py` (공용) | 설정 · 미들웨어 · 템플릿 컨텍스트 |
| `bakery/urls.py` (공용) | 모든 주소를 앱으로 나눈다 |
| `bakery/diagnostics.py:DiagnosticsMiddleware` (공용) | 모든 요청을 거친다 |

## 문제 1 — 상품 목록 (`harness/CONTRACT-1.md`)

문제 1은 고쳐진 상태다(`a79f95c 문제 1 수정`). 코드 칸은 지금 코드 기준이다.

| 기능 ID | 기능 | 코드 (파일:함수) | 테스트 (ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` | T-CATALOG-001-FUNC-001 → test_r1_only_active_products | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names` · `catalog/views.py:product_list` | T-CATALOG-003-FUNC-001 → test_r3_five_ingredients_sorted_and_cut<br>T-CATALOG-003-FUNC-002 → test_r3_two_three_four_ingredients_boundary | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total` · `catalog/views.py:product_list` | T-CATALOG-004-FUNC-001 → test_r4_sums_open_stores_only<br>T-CATALOG-004-FUNC-002 → test_r4_soldout_boundary_zero_and_one | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/models.py:Product.rating_summary` · `catalog/views.py:product_list` | T-CATALOG-005-FUNC-001 → test_r5_half_rounds_up_hidden_excluded<br>T-CATALOG-005-FUNC-002 → test_r5_other_averages<br>T-CATALOG-005-FUNC-003 → test_r5_no_visible_reviews | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `templates/catalog/product_list.html` · `catalog/urls.py` | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list` · `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` | T-CATALOG-007-FUNC-001 → test_r7_stock_and_review_change_show_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 리뷰 옆 평균 별점도 목록과 같은 방식으로 보인다 | `catalog/shop_views.py:product_detail` · `catalog/models.py:Product.rating_summary` · `templates/catalog/product_detail.html` | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_same_rule | R8 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 판매 중인 상품만 보인다 | `catalog/views.py:product_list` | T-CATALOG-009-FUNC-001 → test_r9_category_filter | R9 |
| F-CATALOG-010 | 각 상품의 종류 이름이 종류 칸에 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-010-FUNC-001 → test_r10_category_column | R10 |
| F-CATALOG-011 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/models.py:Product.ingredient_names` · `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` | T-CATALOG-011-REG-001 → test_g1_query_count_independent_of_products | G1 |

- 상품 목록의 골드 회원가 칸(`templates/catalog/product_list.html` · `catalog/templatetags/member.py:member_price`)은 값이 P2라서 도메인은 PRICING이다. 문제 1의 「지킬 기능」 표에 없어 이 표에 행이 없다. 문제 2에서 기능 ID를 붙인다.

## 문제 2 — 골드 회원 금액 (`harness/CONTRACT-2.md`)

원인 분석(`notes/analysis-2.md`) 뒤 상태다. 코드 칸은 지금 코드 기준이고, 수정 파일은 `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html`이다. 번호는 CONTRACT-2의 「지킬 기능」 표(P1~P4) → 「재현 테스트」 표(C1 · G1 · G2) 순서다. 테스트 칸은 3단계(기능 중심 테스트)에 채운다.

| 기능 ID | 기능 | 코드 (파일:함수) | 테스트 (ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price_everywhere | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-002-FUNC-001 → test_p2_gold_price_in_list_detail_and_order_floors_to_ten<br>T-PRICING-002-FUNC-002 → test_p2_gold_price_in_cart_when_rounding_and_floor_agree | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-003-FUNC-001 → test_p3_cart_line_is_unit_times_quantity_and_total_is_sum<br>T-PRICING-003-FUNC-002 → test_p3_order_lines_and_total_match_cart_rule | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `templates/partials/header_extra.html` (공용) · `catalog/templatetags/member.py` | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate_on_every_screen<br>T-PRICING-004-FUNC-002 → test_p4_basic_tier_has_no_banner | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:product_detail` | T-PRICING-005-REG-001 → test_c1_cart_unit_equals_detail_price<br>T-PRICING-005-REG-002 → test_c1_cart_total_equals_order_total | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `bakery/settings.py` (공용) · `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html` (공용) | T-PRICING-006-REG-001 → test_g1_discount_setting_followed_by_five_screens | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html` (공용) | T-PRICING-007-REG-001 → test_g2_discount_setting_read_in_one_place<br>T-PRICING-007-REG-002 → test_g2_no_discount_numbers_in_screen_code | G2 |
| F-PRICING-008 | 상품 상세에 재료 · 영업 매장 재고 · 보이는 리뷰 목록이 보인다 | `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-PRICING-008-FUNC-001 → test_p5_detail_shows_ingredients_open_stocks_and_visible_reviews<br>T-PRICING-008-FUNC-002 → test_p5_detail_empty_states | P5 |
| F-PRICING-009 | 주문하면 주문 줄과 주문 합계가 저장되고 장바구니가 비워진다 | `catalog/shop_views.py:order_create` | T-PRICING-009-FUNC-001 → test_p6_order_saves_lines_and_total_and_empties_cart<br>T-PRICING-009-FUNC-002 → test_p6_empty_cart_makes_no_order | P6 |
| F-PRICING-010 | 머리글에서 회원 등급을 고르면 지금 보던 화면으로 돌아오고 선택 상태가 유지된다 | `templates/partials/header_extra.html` (공용) · `catalog/shop_views.py:set_tier` | T-PRICING-010-FUNC-001 → test_p7_tier_choice_returns_to_current_screen_and_persists<br>T-PRICING-010-FUNC-002 → test_p7_unknown_tier_is_ignored | P7 |

- 수정 파일 중 `templates/partials/header_extra.html`이 공용이라, 이 수정 뒤에는 테스트를 전부 돌린다(선별 규칙).
- `catalog/shop_views.py:product_detail`은 문제 1의 F-CATALOG-008(상세 평균 별점)도 쓴다. 이 파일을 고치면 그 테스트(`T-CATALOG-008-FUNC-001`)도 함께 돌린다.
- 상품 목록의 골드 회원가 칸(`product_list.html:22`)은 `member_price` 필터를 쓰므로 F-PRICING-002가 맡는다.
- F-PRICING-008~010(P5~P7)은 원인 분석이 「새 기능」으로 찾은 것을 3단계에 지킬 기능 표에 더한 것이다. `notes/keep-2.md`에는 아직 없다(사람이 적는 파일).
- 문제 1의 F-CATALOG-008(`test_r8_detail_rating_same_rule`)도 `product_detail`을 쓰므로 영향 범위 표에 연결돼 있다.

## 문제 3 — 픽업 예약 (`harness/CONTRACT-3.md`)

원인 분석(`notes/analysis-3.md`) 뒤 상태다. 수정 파일은 `reservations/views.py` 하나이고 공용이 아니다. 번호는 CONTRACT-3의 「지킬 기능」 표(OK · RP2~RP6 · PRIO) → 「재현 테스트」 표(C1 · C2) 순서다. 테스트 칸은 3단계에 채운다.

| 기능 ID | 기능 | 코드 (파일:함수) | 테스트 (ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` | T-PICKUP-001-FUNC-001 → test_ok_saves_one_reservation_and_one_notification<br>T-PICKUP-001-FUNC-002 → test_ok_second_reservation_adds_one_more_of_each | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-002-FUNC-001 → test_rp2_business_hours_boundaries<br>T-PICKUP-002-FUNC-002 → test_rp2_uses_each_stores_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-003-FUNC-001 → test_rp3_two_hours_from_now_boundary<br>T-PICKUP-003-FUNC-002 → test_rp3_after_two_hours_is_accepted | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-004-FUNC-001 → test_rp4_seven_days_boundary<br>T-PICKUP-004-FUNC-002 → test_rp4_today_accepted_and_past_rejected | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-005-FUNC-001 → test_rp5_quantity_boundaries | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_limit_rejected_with_remaining<br>T-PICKUP-006-FUNC-002 → test_rp6_default_limit_20_when_no_capacity_row<br>T-PICKUP-006-FUNC-003 → test_rp6_other_store_and_other_product_not_counted | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` | T-PICKUP-007-FUNC-001 → test_prio_quantity_beats_date_and_hours<br>T-PICKUP-007-FUNC-002 → test_prio_date_range_beats_hours_lead_and_limit<br>T-PICKUP-007-FUNC-003 → test_prio_hours_beats_lead_time<br>T-PICKUP-007-FUNC-004 → test_prio_lead_time_beats_limit | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-008-REG-001 → test_c1_monday_closed_sunday_open<br>T-PICKUP-008-REG-002 → test_c1_closed_weekday_follows_store_setting<br>T-PICKUP-008-REG-003 → test_c1_closed_day_beats_business_hours | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new` | T-PICKUP-009-REG-001 → test_c2_other_time_same_day_is_counted<br>T-PICKUP-009-REG-002 → test_c2_seoul_day_boundary_merges_morning_and_evening<br>T-PICKUP-009-REG-003 → test_c2_request_at_opening_time_counts_same_seoul_day<br>T-PICKUP-009-REG-004 → test_c2_other_seoul_dates_are_not_counted | C2 |
| F-PICKUP-010 | 「예약 현황」 표는 날짜 · 매장 · 상품별 예약 합계를 보여 주고, 하루 한도를 넘으면 「한도 초과」로 표시한다 | `reservations/status.py:daily_status` · `templates/reservations/_status.html` · `reservations/views.py:reservation_new` | T-PICKUP-010-FUNC-001 → test_st_rows_sum_by_seoul_date_store_product<br>T-PICKUP-010-FUNC-002 → test_st_over_limit_boundary<br>T-PICKUP-010-FUNC-003 → test_st_screen_reservation_appears_in_table | ST |

- F-PICKUP-010(ST, 「예약 현황」 표)은 이번에 바꿀 코드는 아니지만 저장된 예약이 달라져 영향을 받아 3단계에 지킬 기능 표에 더했다. `notes/keep-3.md`에는 아직 없다(사람이 적는 파일).
- 같은 함수 안에서 이번에 바꾸지 않지만 「새 기능」인 것(ID 없음): 입력이 잘못되면 400과 입력 안내(`views.py:36-39`) · 처음 열면 내일 · 11:00 · 1개가 채워진 화면(`views.py:23-26`). 근거는 `notes/analysis-3.md` 「7-1」.
