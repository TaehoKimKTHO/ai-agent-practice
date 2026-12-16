# 문제 2 회원가 검증 기준 — 지킬 기능과 재현 테스트

- 검증 기준 = 고치기 전후에 바뀌면 안 되는 기능(회귀 테스트)과, 1단계(문제 재현)에서 본 문제를 재현하는 조건(재현 테스트)의 목록이다. 회귀 테스트가 「지킬 기능」 표를, 재현 테스트가 「재현 테스트」 표를 검사한다.
- 개선 요청서: `docs/request-2.md` · 업무 규칙: `docs/rules-2.md`(P1~P4 · 제약 사항)
- 테스트가 「맞다」고 볼 금액은 **업무 규칙으로 계산한 값**이다. 지금 화면에 나오는 금액을 베끼지 않는다(베끼면 버그까지 정답이 된다).
- 표의 번호(R4 · C1 …)는 「기능 한 줄 → 테스트(`test_r4_…`) → 검사 출력에서 그 기능의 한 줄」을 잇는 고리다. 사람은 기능 이름으로 읽는다.

| 이 문서의 절 | 채우는 때 | 채우는 사람 |
|---|---|---|
| 문제 기록 · 재현 | 1단계 문제 재현 | Claude(재서 채우고 내가 승인) |
| 문제 기록 · 원인 분석 추천안, 영향 범위 표의 앞 세 칸 | 2단계 원인 · 범위 | Claude(내가 읽고 판단) |
| 지킬 기능 · 재현 테스트 표의 비어 있는 칸, 영향 범위 표의 마지막 칸, 비교표 | 3단계 기능 중심 테스트 | Claude(내가 쓰기 확인 창에서 확인) |

## 문제 기록

### 재현 — 1단계에 Claude가 재서 채운다(쓰기 확인 창에서 내가 보고 승인한다)

보낼 말: 교안 「1단계 문제 재현」 장의 측정 프롬프트를 내가 Claude 창에 보낸다. 측정 조건: 골드 등급, 호두 깜빠뉴(정가 4,350원) 2개.

| 화면 | 보인 금액·문구 |
|---|---|
| 목록(식빵·하드빵)의 골드 회원가 | 3,910원 |
| 상세 회원가 | 3,910원 |
| 장바구니 단가 / 합계 | 3,920원 / 7,840원 |
| 주문 완료 금액 | 7,820원 |
| 헤더 배너 문구 | 「골드 회원 10% 할인」 |

- 업무 규칙으로 계산한 회원가와 다른 화면: 규칙 P2로 계산하면 회원가 4,350 × (100 − 10) ÷ 100 = 3,915 → 10원 미만 버림 3,910원, 줄 금액·합계(P3)는 3,910 × 2 = 7,820원이다. 이 값과 다른 화면은 장바구니(단가 3,920원 ≠ 3,910원, 합계 7,840원 ≠ 7,820원)이고, 목록 3,910원 · 상세 3,910원 · 주문 완료 7,820원 · 배너 「골드 회원 10% 할인」(P4, 할인율 10%)은 규칙값과 같다(측정: `harness/measure.py 2 --label repro`, 결과 `harness/results/2/measure-repro.json`).

### 원인 분석 추천안 — 2단계(원인 · 범위)에 분석이 끝나면 Claude가 채운다(내가 쓰기 확인 창에서 읽고 판단한다)

「함께 영향받는 화면」 = 바꿀 코드를 함께 쓰는 다른 화면이다(예: 문제 1에서는 상품 상세의 별점 · 홈의 종류 메뉴).

- 원인: 회원가 계산이 네 군데(목록 · 상세 · 장바구니 · 주문)에 따로 있고 장바구니와 주문 줄이 설정과 규칙을 따르지 않는다. 장바구니 `catalog/shop_views.py:70`은 `정가 × 0.9`를 「10원 단위 반올림(ROUND_HALF_UP)」해서 4,350 × 0.9 = 3,915 → 3,920원(규칙은 버림 → 3,910원)이고, 주문 `catalog/shop_views.py:92`는 `int(정가 × 0.9) // 10 * 10`으로 버림이라 3,910원이다(×2 = 7,820원). 상세 `catalog/shop_views.py:17-19`와 목록 `catalog/templatetags/member.py:16-18`만 설정 `MEMBER_DISCOUNT_RATES`를 읽고 10원 미만 버림으로 3,910원을 낸다. 배너 `templates/partials/header_extra.html:11`은 「골드 회원 10% 할인」 글자를 직접 적었다. 그래서 설정을 15%로 바꾸면 목록 · 상세만 3,690원으로 따라가고 장바구니(3,920원) · 주문(3,910원) · 배너(10%)는 그대로다(`harness/results/2/measure-repro.json`).
- 추천 방법과 이유: 방법 A(추천) — 회원가 계산 함수 하나(`member_price`)와 할인율 읽기 하나(`discount_rate`)를 설정을 읽는 `catalog/templatetags/member.py`에 두고, 상세 · 장바구니 · 주문이 그 함수를 불러 쓰고 배너는 같은 모듈의 필터로 할인율을 받는다. 설정 읽는 곳이 1곳이 되고 직접 적은 숫자 · 끝자리 처리가 0곳이 된다(제약 1 · 2). 화면 값(목록 · 상세 · 주문 3,910원)은 그대로고 틀린 장바구니만 3,910원이 된다. 방법 B(새 `catalog/pricing.py`를 만들어 함수를 옮김)는 같은 효과이나 파일이 하나 더 늘어서 뒤로 둔다.
- 수정 파일(이 파일만 수정 스킬이 고친다 — 경로만): catalog/templatetags/member.py · catalog/shop_views.py · templates/partials/header_extra.html
- 건드리지 않을 파일: bakery/settings.py(할인율 설정값은 운영팀이 바꾼다 — 제약 3) · templates/catalog/product_list.html · templates/catalog/product_detail.html · templates/catalog/cart.html · templates/catalog/order_complete.html(금액 표시 형식 그대로 — 제약 4) · catalog/templatetags/bakery_format.py · catalog/context_processors.py(공용) · catalog/models.py · catalog/views.py · catalog/urls.py · templates/base.html · harness/ · 테스트 · seed · bakery/diagnostics.py · reservations/(문제 3)
- 함께 영향받는 화면: 상품 목록(회원가 칸 — 필터 `member_price` 공용) · 상품 상세(회원가) · 장바구니(단가 · 줄 금액 · 합계) · 주문 완료(주문 줄 단가 · 금액) · 헤더 배너(`header_extra.html`을 base.html이 모든 화면에 넣는다 — 모든 화면의 골드 배너)
- 영향 요약(한 문장 — 기능마다의 근거는 아래 「영향 범위」 표): 파일 3개를 바꾸면 상품 목록 · 상세의 골드 회원가, 장바구니의 단가 · 합계, 주문 완료 금액, 모든 화면 헤더의 할인율 배너가 영향을 받는다.
- 자세한 분석: `notes/analysis-2.md`

## 지킬 기능 (회귀 테스트: 고치기 전후 모두 통과)

데이터 · 금액 칸은 3단계(기능 중심 테스트)에 테스트 스킬이 채운다. 금액은 업무 규칙으로 계산한 값과 그 식이다.

| 번호 | 지킬 기능 (사람이 읽는 이름) | 확인할 화면과 입력 | 규칙으로 계산한 금액·문구 (식) |
|---|---|---|---|
| P1 | 일반 등급에는 모든 화면에서 정가가 보인다 | 일반 등급으로 정가 4,350 · 5,000 · 2,990원 상품 각각 2개를 목록 → 상세 → 장바구니 → 주문(`screen_prices`) | 정가 그대로: 목록 · 상세 · 장바구니 단가 · 주문 단가 = 정가, 줄 금액 · 합계 · 주문 금액 = 정가 × 2(4,350 → 8,700 · 5,000 → 10,000 · 2,990 → 5,980원), 배너 없음 |
| P2 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | 골드 10%(`override_settings`로 고정)로 정가 4,350 · 5,000 · 2,990원 상품의 목록 · 상세 · 주문 단가, 장바구니 단가(5,000 · 2,990만 — 4,350의 장바구니는 C1) | 4,350 × 90 ÷ 100 = 3,915 → 3,910원(끝자리 5, 반올림이면 3,920) · 5,000 × 90 ÷ 100 = 4,500원(버릴 끝자리 없음) · 2,990 × 90 ÷ 100 = 2,691 → 2,690원 |
| P3 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | 골드로 5,000원 × 2개 + 2,990원 × 3개를 담은 장바구니, 같은 장바구니를 주문한 주문 완료 화면. 일반 등급 같은 장바구니 | 골드 단가 4,500 · 2,690 → 줄 금액 4,500 × 2 = 9,000원 · 2,690 × 3 = 8,070원 → 합계 · 주문 금액 9,000 + 8,070 = 17,070원. 일반: 5,000 × 2 = 10,000원 · 2,990 × 3 = 8,970원 → 합계 · 주문 금액 18,970원 |
| P4 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | 할인율 10%(`override_settings`로 고정)에서 골드로 홈 · 목록 · 상세 · 장바구니 · 주문 완료 화면의 배너. 일반 등급으로 홈 · 목록 · 상세 · 장바구니 | 골드: 다섯 화면 모두 「골드 회원 10% 할인」. 일반: 배너 없음(15%일 때의 배너는 G1) |
| P5 | 상품 상세에 재료 · 영업 매장 재고 · 보이는 리뷰 목록이 보인다 | 재료 호두 · 밀가루 · 버터, 재고 가매장(영업) 3 · 나매장(영업) 5 · 다매장(휴업) 10, 리뷰 별점 4 · 5와 숨김 1을 가진 상품의 상세. 재료 · 리뷰가 없고 재고가 휴업 매장 7개뿐인 상품의 상세 | 「재료: 밀가루, 버터, 호두」(가나다순) · 「가매장: 3개」 앞에 「나매장: 5개」 · 다매장 안 보임 · ★5가 ★4보다 앞(최근 리뷰 먼저) · ★1(숨김) 안 보임. 빈 상품: 「등록된 재료 없음」 · 「품절」 · 「리뷰 없음」 |
| P6 | 주문하면 주문 줄과 주문 합계가 저장되고 장바구니가 비워진다 | 골드로 5,000원 × 2개 + 2,990원 × 1개를 담고 주문. 빈 장바구니로 주문 | 주문 1건(등급 gold), 주문 줄 2개(5,000: 4,500원 × 2 = 9,000 · 2,990: 2,690원 × 1 = 2,690), 합계 9,000 + 2,690 = 11,690원, 주문 뒤 장바구니 비어 있음. 빈 장바구니 주문: 주문 0건, 장바구니로 돌아감 |
| P7 | 머리글에서 회원 등급을 고르면 지금 보던 화면으로 돌아오고 선택 상태가 유지된다 | 목록 · 상세 · 장바구니에서 골드를 고르고(`/member/tier/`, next=그 화면), 홈 · 목록 · 상세 · 장바구니를 다시 열기. 일반으로 되돌리기. 모르는 등급(platinum) 보내기 | 고르면 그 화면 주소로 돌아옴(302). 이후 모든 화면 머리글에서 골드가 선택됨, 「적용」 버튼 있음. 일반으로 되돌리면 일반이 선택되고 목록에 회원가 칸 없음. 모르는 등급은 무시하고 이전 등급 유지 |

- P5 · P6 · P7은 기존 기능이라 지금 코드에서도 통과한다. 사람이 쓴 `notes/keep-2.md`에는 없고, 같은 파일을 고치는 수정이 깨뜨릴 수 있어 3단계에 더했다(기능 ID는 F-PRICING-008 · 009 · 010).
- 목록의 골드 회원가 · 일반 정가 칸(F-PRICING-001 · 002)은 `screen_prices`의 `list` 값으로 읽는다.

## 재현 테스트 (1단계의 문제를 재현: 고치기 전에는 실패가 정상, 고친 뒤 통과)

| 번호 | 문제 (한 줄) | 확인할 화면과 입력 | 통과 조건 |
|---|---|---|---|
| C1 | 장바구니 단가도 상세 화면의 회원가와 같다 | 골드(할인율 10%), 호두 깜빠뉴 정가 4,350원 2개를 `screen_prices`로 상세 → 장바구니 → 주문 | 골드, 호두 깜빠뉴 2개: 장바구니 단가 = 상세 회원가, 장바구니 합계 = 주문 금액. 규칙값: 4,350 × 90 ÷ 100 = 3,915 → 3,910원, 줄 금액 · 합계 · 주문 금액 3,910 × 2 = 7,820원 |
| G1 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | 같은 상품 · 같은 흐름에서 테스트 안에서만 골드 할인율을 15%로 덮어씀(`override_settings`, 설정 파일은 그대로) | 테스트 안에서만 할인율을 15%로 덮어쓰고(`override_settings`) `follow_report()`로 다섯 곳 모두 따름(5/5). 규칙값: 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원(목록 · 상세 · 장바구니 · 주문), 배너 「골드 회원 15% 할인」 |
| G2 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | 앱 코드(`catalog/`의 `.py`, `templates/`의 `.html`)를 `source_report()`로 읽는다(화면을 열지 않는다) | `source_report()`: 설정 참조 1곳, 하드코딩 0곳 |

- C1은 지금 틀린 **알려진 버그**다. 지금 화면의 장바구니 단가를 정답으로 옮겨 적지 않는다.
- 설정 참조 = 앱 코드가 할인율 설정 `MEMBER_DISCOUNT_RATES`에 접근하는 곳이다. 하드코딩 = 앱 코드(`catalog/`의 `.py`, `templates/`의 `.html`)에 할인 숫자나 문구(`0.9`, `10%` 등)를 직접 적은 곳이다.

## 영향 범위 — 바꿀 코드가 영향을 주는 기능과 그 기능을 지키는 테스트

이번 수정이 어디까지 영향을 주는지를 **기능의 말로** 적는 표다. 왼쪽에서 오른쪽으로 읽는다: 무엇을 바꾸나 → 어느 기능이 영향을 받나 → 근거 → 그 기능을 어느 테스트가 지키나.

- 2단계(원인 · 범위): 원인 분석이 앞의 세 칸을 채운다. 바꿀 함수 · 템플릿마다 그것을 쓰는 곳을 검색해, 영향을 받는 기능을 화면의 말로 적는다. 「지킬 기능」 표에 있는 기능이면 번호를 괄호에 적고, 없으면 「새 기능」이라고 적는다.
- 3단계(기능 중심 테스트): 테스트 스킬이 마지막 칸을 채운다. 영향을 받는 기능마다 그 코드를 실행하는 테스트 번호를 적고, 테스트가 없는 기능은 이유를 적는다.
- 영향을 받는 기능이 내 체크리스트(`notes/keep-2.md`)에 없으면 ★ 줄로 더한다. 검사 출력은 이 표의 기능에 ★를 붙이고, 테스트가 없는 기능을 `[영향 범위]` 줄로 알린다.

| 바꿀 코드 (파일:함수) | 영향을 받는 기능 (어느 화면의 무엇) | 근거 (쓰는 곳 파일:줄) | 실행하는 테스트 |
|---|---|---|---|
| `catalog/templatetags/member.py:member_price` (함수로 승격해 상세 · 장바구니 · 주문이 함께 쓴다) | 상품 목록의 골드 회원가 칸 (P2 · 일반 등급 정가 P1) | `templates/catalog/product_list.html:22` | P1 test_p1_basic_tier_sees_list_price_everywhere · P2 test_p2_gold_price_in_list_detail_and_order_floors_to_ten · G1 test_g1_discount_setting_followed_by_five_screens |
| `catalog/shop_views.py:product_detail` | 상품 상세의 회원가 (P2 · P1) | `catalog/urls.py:10` · `templates/catalog/product_detail.html:9` | P1 test_p1_basic_tier_sees_list_price_everywhere · P2 test_p2_gold_price_in_list_detail_and_order_floors_to_ten · C1 test_c1_cart_unit_equals_detail_price · G1 test_g1_discount_setting_followed_by_five_screens |
| `catalog/shop_views.py:cart_view` | 장바구니의 단가 · 줄 금액 · 합계 (P2 · P3 · P1 · C1) | `catalog/urls.py:12` · `templates/catalog/cart.html:13-20` | P1 test_p1_basic_tier_sees_list_price_everywhere · P2 test_p2_gold_price_in_cart_when_rounding_and_floor_agree · P3 test_p3_cart_line_is_unit_times_quantity_and_total_is_sum · C1 test_c1_cart_unit_equals_detail_price · C1 test_c1_cart_total_equals_order_total · G1 test_g1_discount_setting_followed_by_five_screens |
| `catalog/shop_views.py:order_create` | 주문 완료의 단가 · 줄 금액 · 주문 금액 (P2 · P3 · P1 · C1) | `catalog/urls.py:15` · `templates/catalog/order_complete.html:12-19` | P1 test_p1_basic_tier_sees_list_price_everywhere · P2 test_p2_gold_price_in_list_detail_and_order_floors_to_ten · P3 test_p3_order_lines_and_total_match_cart_rule · C1 test_c1_cart_total_equals_order_total · G1 test_g1_discount_setting_followed_by_five_screens |
| `templates/partials/header_extra.html` (+ `member.py`의 할인율 필터) | 모든 화면 헤더의 「골드 회원 N% 할인」 배너 (P4) | `templates/base.html`이 include(모든 화면) | P4 test_p4_banner_shows_applied_rate_on_every_screen · P4 test_p4_basic_tier_has_no_banner · G1 test_g1_discount_setting_followed_by_five_screens |
| `catalog/templatetags/member.py` · `catalog/shop_views.py`의 설정 읽기 | 할인율 설정 한 곳만 바꾸면 다섯 화면이 따라간다 · 화면 코드에 숫자가 없다 (G1 · G2) | `bakery/settings.py:69` · 지금 설정 읽는 곳 `catalog/shop_views.py:17` · `catalog/templatetags/member.py:16` | G1 test_g1_discount_setting_followed_by_five_screens · G2 test_g2_discount_setting_read_in_one_place · G2 test_g2_no_discount_numbers_in_screen_code |
| `catalog/shop_views.py:product_detail` | 상품 상세의 리뷰 옆 평균 별점 — 문제 1 기능 (F-CATALOG-008) | `templates/catalog/product_detail.html:21`(같은 뷰가 그린다) | test_r8_detail_rating_same_rule (문제 1 `catalog/tests/test_1_features.py`, F-CATALOG-008 — 이 문서의 번호는 없고 새 테스트를 만들지 않았다) |
| `catalog/shop_views.py:product_detail` | 상품 상세의 재료 · 영업 매장 재고 · 리뷰 목록 (새 기능 — 3단계에 P5로 더함) | `catalog/shop_views.py:24-26` · `templates/catalog/product_detail.html:14 · 18 · 22` | P5 test_p5_detail_shows_ingredients_open_stocks_and_visible_reviews · P5 test_p5_detail_empty_states |
| `catalog/shop_views.py:order_create` | 주문하면 주문 줄과 주문 합계가 저장되고 장바구니가 비워지는 부분 (새 기능 — 3단계에 P6으로 더함) | `catalog/shop_views.py:79-101` · `catalog/urls.py:15-16` | P6 test_p6_order_saves_lines_and_total_and_empties_cart · P6 test_p6_empty_cart_makes_no_order |
| `templates/partials/header_extra.html` | 모든 화면 머리글의 회원 등급 선택과 「적용」 — 고르면 지금 보던 화면으로 돌아오고 선택 상태가 유지된다 (새 기능 — 3단계에 P7로 더함) | 같은 파일 2-10행 · `catalog/shop_views.py:32`(`set_tier`) · `templates/base.html:57`이 모든 화면에 include | P7 test_p7_tier_choice_returns_to_current_screen_and_persists · P7 test_p7_unknown_tier_is_ignored |

## 비교표 — 규칙으로 계산한 값과 지금 코드가 낸 값 (3단계에 테스트를 돌린 뒤 Claude가 채운다)

회귀는 같아야 하고(지금 코드도 규칙을 지킨다), 재현은 지금 달라야 한다(4단계 수정에서 고칠 이번 문제다). 회귀인데 다르면 Claude가 멈추고 묻는다.

| 번호 | 규칙으로 계산한 값 | 지금 코드가 낸 값 | 같나 | 뜻 |
|---|---|---|---|---|
| P1 | 일반 등급: 정가 4,350 · 5,000 · 2,990원 그대로, 2개 줄 금액 · 합계 · 주문 금액 8,700 · 10,000 · 5,980원, 배너 없음 | 규칙값과 같다(`check.py 2` 출력: 일반 등급에는 모든 화면에서 정가가 보인다 통과) | 같다 | 지금 코드도 P1을 지킨다 |
| P2 | 목록 · 상세 · 주문 단가: 4,350 → 3,910 · 5,000 → 4,500 · 2,990 → 2,690원. 장바구니 단가: 5,000 → 4,500 · 2,990 → 2,690원 | 규칙값과 같다(골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 통과, 테스트 2개) | 같다 | 목록 · 상세 · 주문은 규칙대로이고, 장바구니는 반올림과 버림이 갈리지 않는 정가에서만 규칙과 같다(4,350의 장바구니는 C1) |
| P3 | 줄 금액 9,000 · 8,070원, 합계 · 주문 금액 17,070원(일반: 줄 금액 10,000 · 8,970원, 합계 · 주문 금액 18,970원) | 규칙값과 같다(줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 통과, 테스트 2개) | 같다 | 지금 코드도 P3을 지킨다 |
| P4 | 할인율 10%: 다섯 화면 배너 「골드 회원 10% 할인」, 일반 등급은 배너 없음 | 규칙값과 같다(헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 통과, 테스트 2개). 배너 글자가 직접 적혀 있어 설정이 10%인 지금만 우연히 같다 | 같다 | 지금 설정에서는 맞다. 할인율이 바뀌면 틀리는 것은 G1이 잡는다 |
| C1 | 장바구니 단가 3,910원 = 상세 회원가 3,910원, 장바구니 줄 금액 · 합계 = 주문 금액 7,820원 | 장바구니 단가 3,920원(상세 3,910원), 장바구니 줄 금액 · 합계 7,840원(주문 금액 7,820원). 출력: `'7,840원' != '7,820원'` | 다르다 | 알려진 버그: 장바구니만 10원 단위 반올림(3,915 → 3,920) |
| G1 | 할인율 15%: 목록 · 상세 · 장바구니 · 주문 3,690원, 배너 「골드 회원 15% 할인」 → 5/5 | 설정 반영 화면 2/5: 목록 O(3,690원), 상세 O, 장바구니 X(3,920원), 주문 X(3,910원), 헤더 배너 X(골드 회원 10% 할인) | 다르다 | 알려진 버그: 장바구니 · 주문 · 배너가 설정을 따르지 않는다 |
| G2 | 설정 참조 1곳, 하드코딩 0곳 | 설정 참조 2곳(`catalog/shop_views.py:17` · `catalog/templatetags/member.py:16`), 하드코딩 3곳(`catalog/shop_views.py:70` · `catalog/shop_views.py:92` · `templates/partials/header_extra.html:11` — 테스트 실패 메시지의 「지금 3곳」 목록) | 다르다 | 알려진 버그: 계산 사본이 여럿이고 숫자를 직접 적은 곳이 있다 |

## 테스트 작성 규칙

- 테스트 파일: `catalog/tests/test_2_features.py`(회귀) · `catalog/tests/test_2_problem.py`(재현). 테스트 이름은 이 문서의 번호로 시작한다(`test_p2_…` · `test_c1_…` · `test_g1_…`).
- 제공 도구(고치지 않는다):
  - `catalog/tests/pricing_flow.py`: `screen_prices(client, slug, quantity, tier)` — 등급 선택 → 목록 → 상세 → 장바구니 → 주문을 따라 하고, 다섯 곳에 보이는 금액과 문구를 읽는다
  - `harness/problems/p2_member_price.py`: `follow_report(seen)`(할인율 15%일 때 다섯 곳이 따르는가), `source_report()`(설정 참조와 하드코딩 위치)
  - `catalog/tests/factories.py`: `make_category` · `make_product`

## 하지 말 것

- 베이스라인 커밋(`baseline-2` 태그) 뒤 테스트 · 검증 기준(「문제 기록」 절은 빼고) · 검증 도구 · seed 수정
