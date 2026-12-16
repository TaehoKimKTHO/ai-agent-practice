# 문제 1 상품 목록 — 원인 분석 (코드는 고치지 않았다)

근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」(재현 표) · 직접 읽은 코드.

## 1. 왜 느린가

### 따라간 길
요청 `/products/` → `catalog/urls.py:9` → `catalog/views.py:27` `product_list` → `templates/catalog/product_list.html` → `catalog/models.py`의 `Product` 속성들.

- 뷰(`catalog/views.py:29-40`)는 상품 목록 쿼리 하나와 종류 필터용 `category_nav()`(쿼리 1번)만 만든다. 상품마다 필요한 값(종류 · 재료 · 재고 · 별점)은 가져오지 않는다.
- 템플릿이 상품 한 줄(`product_list.html:17-28`)마다 아래 값을 **그때그때** 읽는다. 읽을 때마다 DB에 쿼리가 나간다.

| 템플릿 줄 | 읽는 값 | 모델 코드 | 상품 1개당 쿼리 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | `models.py:43` FK, 뷰에 `select_related` 없음 | 1 |
| `product_list.html:23` | `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` — 호출할 때마다 새 쿼리 | 1 |
| `product_list.html:24` | `product.stock_total` (`{% with %}`로 한 번만 부름) | `models.py:62` `self.stocks.filter(...).aggregate(...)` | 1 |
| `product_list.html:27` | `product.rating_summary` **두 번** (`{% if %}`와 `{{ }}`) | `models.py:68` `self.reviews.filter(...).aggregate(...)` — 호출마다 쿼리 | 2 |
| | | 합계 | **5** |

### 계산한 쿼리 수 = 잰 숫자
고정 쿼리: 상품 목록 1번(`{{ products|length }}`가 한 번 읽어 와 저장해 두고, `{% for %}`가 그것을 재사용한다) + `category_nav()` 1번 + (`?category=`가 있으면) 종류 조회 1번. 세션은 서명 쿠키(`bakery/settings.py:31`)라 쿼리가 없다.

| 화면 | 상품 수 | 계산 | 계산값 | 잰 값(`harness/results/1/measure-repro.json`) |
|---|---|---|---|---|
| 케이크 | 20 | 20×5 + 1 + 1 + 1 | 103 | 103 |
| 식빵·하드빵 | 120 | 120×5 + 1 + 1 + 1 | 603 | 603 |
| 전체 | 600 | 600×5 + 1 + 1 | 3,002 | 3,002 |

세 화면 모두 계산값과 잰 값이 같다. → **원인**: 상품마다 종류 · 재료 · 재고 · 별점(2번)을 따로 조회하는 N+1이다. 쿼리 수가 상품 수에 비례하므로 시간도 비례해 늘었다(13.1 → 70.8 → 345.1ms).

## 2. 어떻게 고칠까 — 두 방법

제약: 제약 1(페이지 나누지 않는다) · 제약 2(화면 결과를 저장해 두지 않는다 = 캐시 금지, R7).

| | 방법 1: 미리 모아 오기(prefetch) | 방법 2: DB에서 집계(annotate) |
|---|---|---|
| 뷰 | `select_related("category")` + 재료 · 영업 매장 재고 · 숨김 아닌 리뷰를 `Prefetch(... to_attr)`로 한 번에 | `select_related("category")` + 재고 합 · 별점 합 · 리뷰 수를 `annotate`(서브쿼리) + 재료 prefetch |
| 모델 | 세 속성이 미리 가져온 값이 있으면 그걸로 계산하고, 없으면 지금처럼 쿼리(상세 화면 호환) | 같은 이유로 속성 수정이 필요하거나, 포맷 로직(R3 「외 N개」 · R5 반올림)을 뷰/템플릿으로 옮긴다 |
| 템플릿 | 안 바꾼다 | 주석한 값을 쓰려면 바꾼다 |
| 바뀌는 파일 | **2개** (`catalog/views.py` · `catalog/models.py`) | **3개** (+ `templates/catalog/product_list.html`) |
| 목록 쿼리 수 | 고정 5개(종류 필터 시 6개), 상품 수와 무관 | 고정 3~4개 |
| 주의 | 리뷰 · 재고 행을 메모리로 가져온다(상품 600개 규모에서는 문제 없음) | 재고와 리뷰를 한 `annotate`에서 함께 `Sum`/`Count`하면 행이 곱해져 합이 틀어진다(R4 · R5 위반). 서브쿼리로 나눠야 한다 |

**추천: 방법 1.** 화면에 보이는 값을 만드는 R3 · R4 · R5 계산식을 지금 모델에 그대로 두고, 값을 가져오는 방식만 바꾼다. 파일이 적고(2개), 템플릿을 안 바꾸므로 R6 링크 · 회원가 칸(요청 2) 같은 같은 화면의 다른 부분은 손대지 않는다.

고칠 때 지킬 점(수정 단계로 넘기는 메모):
- 재고 prefetch 조건은 `store__is_open=True`(R4), 리뷰는 `is_hidden=False`(R5), 재료는 `name` 순(R3).
- 별점 평균은 지금처럼 `ROUND_HALF_UP`로 계산한다. Python `round()`로 바꾸지 않는다(`docs/rules-1.md` 용어).
- `order_by("category__display_order", "name")`와 `is_active=True`는 그대로 둔다(R1 · R2).
- 쿼리 결과를 저장해 두는 캐시는 쓰지 않는다(제약 2, R7). prefetch는 요청 안에서만 값을 모아 오는 것이라 해당하지 않는다.
- 속성은 미리 가져온 값이 없을 때 지금과 같은 값을 돌려줘야 한다(상세 화면이 `rating_summary`를 그대로 쓴다).

## 3. 영향 범위

### 파일
- 수정 파일(추천): `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `catalog/urls.py` · `reservations/` 전체 · `catalog/seeding.py` · `bakery/diagnostics.py` · `docs/` · `harness/`의 `.py`

### 함께 영향받는 화면 (바꿀 코드를 함께 쓰는 곳)
- **상품 상세** `/products/<slug>/`: `templates/catalog/product_detail.html:21`이 `product.rating_summary`를 그대로 쓴다. `models.py`의 이 속성을 바꾸면 상세의 평균 별점도 바뀔 수 있다. (같은 파일의 `ingredient_names` · `stock_total`은 상세가 쓰지 않는다: `shop_views.py:19-21`이 자기 쿼리를 쓴다.)
- **홈** `/`: `catalog/views.py`의 `home`과 `category_nav`가 같은 파일에 있지만, `product_list`만 바꾸면 영향이 없다. `category_nav`는 바꾸지 않는다.
- **픽업 예약 화면** `reservations/new.html`: `Product`를 쓰지만 자기 뷰에서 `select_related("category")`로 따로 조회한다(`reservations/views.py:21`). 세 속성을 쓰지 않으므로 영향이 없다.

### 영향 범위 표(요약)
| 바꿀 코드 | 영향을 받는 기능 | 근거 | 지킬 기능 표 |
|---|---|---|---|
| `catalog/views.py:product_list` | 목록의 판매 중 상품 목록과 정렬 | `views.py:29` `is_active` · `order_by` 유지 | R1 · R2 |
| `catalog/views.py:product_list` | 종류 선택 필터(`?category=`)와 선택한 종류 안의 목록 | `views.py:30-34` | 새 기능 |
| `catalog/views.py:product_list` | 목록의 종류 칸 | `product_list.html:20` | 새 기능 |
| `catalog/models.py:Product.ingredient_names` | 목록의 주요 재료 칸(3개까지 · 「외 N개」) | `product_list.html:23` | R3 |
| `catalog/models.py:Product.stock_total` | 목록의 재고 칸(영업 매장만 합 · 「품절」) | `product_list.html:24-25` | R4 |
| `catalog/models.py:Product.rating_summary` | 목록의 평균 별점 칸 | `product_list.html:27` | R5 |
| `catalog/models.py:Product.rating_summary` | 상품 상세의 리뷰 제목 옆 평균 별점 | `product_detail.html:21` | 새 기능 |
| 위 전부(요청 안에서 모아 오는 방식) | 재고 · 리뷰를 바꾼 뒤 다음 요청에 바로 보임 | 제약 2 · R7 | R7 |
| (바꾸지 않지만 같은 뷰 안) | 상품명 링크 | `product_list.html:19` | R6 |

### 지킬 기능 체크리스트(`notes/keep-1.md`)에 없는 기능 — 테스트로 지켜야 한다
`notes/keep-1.md`에는 예시 한 줄만 있고, 위 표의 「새 기능」 셋이 모두 빠져 있다.
1. 상품 상세의 리뷰 옆 평균 별점(숨김 리뷰 제외, 반올림 · 「리뷰 없음」)
2. 목록의 종류 선택 필터(`?category=`)
3. 목록의 종류 칸

## 바꿀 파일의 근거 — 그 코드를 쓰는 곳 검색 결과

검색 범위: `catalog` · `bakery` · `reservations` · `templates` · `harness`의 `.py` · `.html`(마이그레이션 제외). 모두 `grep -rnE`로 찾았다.

| 찾은 것 | 나온 곳 (전부) | 뜻 |
|---|---|---|
| `ingredient_names` | `catalog/models.py:52`(정의) · `templates/catalog/product_list.html:23` | 쓰는 곳이 목록 템플릿 한 곳 |
| `stock_total` | `catalog/models.py:60`(정의) · `templates/catalog/product_list.html:24` | 쓰는 곳이 목록 템플릿 한 곳 |
| `rating_summary` | `catalog/models.py:66`(정의) · `product_list.html:27`(두 번) · `product_detail.html:21` | 목록 말고 상품 상세도 쓴다 |
| `views.product_list` · `product_list.html` | `catalog/urls.py:9` · `catalog/views.py:27,40` | 목록 화면을 만드는 뷰는 `product_list` 하나, 템플릿을 그리는 곳도 `views.py:40` 하나 |
| `.ingredients` · `.stocks` · `.reviews` | `catalog/models.py:54,62,68`(속성들) · `catalog/shop_views.py:24-26`(상세) | 관계를 직접 읽는 곳은 모델 속성과 상세 화면뿐 |
| `Product.objects` | `views.py:18`(홈 개수) · `views.py:29`(목록) · `shop_views.py:62,82`(장바구니 · 주문) · `reservations/views.py:21,32`(예약) | 기본 조회는 6군데가 함께 쓴다 |
| 템플릿에서 `product.category` | `product_list.html:20` · `product_detail.html:5,8` · `reservations/new.html:15` | 목록 뷰만 `select_related`가 없다(`reservations/views.py:21`은 이미 있음) |

### 왜 이 두 파일인가
1. **`catalog/views.py`** — 상품 목록 조회가 `views.py:29` 한 곳이고 이 뷰만 `product_list.html`을 그린다. 종류 · 재료 · 재고 · 리뷰를 한꺼번에 모아 올 자리가 여기뿐이다.
2. **`catalog/models.py`** — 세 속성은 `self.ingredients.order_by(...)`, `self.stocks.filter(...)`, `self.reviews.filter(...)`로 호출마다 새 쿼리를 만든다. 이런 `filter` · `order_by`는 뷰에서 미리 모아 둔 값을 쓰지 못한다. 그래서 속성이 모아 온 값을 쓰게 바꾸지 않으면 뷰만 고쳐서는 쿼리가 줄지 않는다.
3. 뷰만 바꿔서는 안 되고(속성이 새로 조회한다), 모델만 바꿔서는 안 되므로(모아 올 자리가 없다) 최소가 2개다.

### 왜 다른 파일은 아닌가
- `templates/catalog/product_list.html`: 세 속성이 지금과 같은 값을 돌려주면 바꿀 이유가 없다(방법 2는 여기를 바꿔야 해서 3개가 된다).
- `catalog/shop_views.py`: 상세는 자기 쿼리로 읽고(`:24-26`) 상품 1개라 N+1이 아니다. 장바구니 · 주문은 세 속성을 쓰지 않는다.
- `Product.objects`(기본 조회) 자체: 6군데가 함께 쓰므로 바꾸면 홈 · 장바구니 · 예약까지 영향이 간다.
- `reservations/`: 예약 뷰가 따로 조회하고(`reservations/views.py:21`) 세 속성을 쓰지 않는다.

## 확인하지 못한 것(추측)
- 방법 1의 고친 뒤 쿼리 수(5~6개)는 코드를 읽고 센 값이다. 고치지 않았으므로 실제로 재지 않았다.
- 상품 · 리뷰가 지금 규모(상품 600개)보다 훨씬 커졌을 때 prefetch한 리뷰 행의 메모리 사용은 재지 않았다.
