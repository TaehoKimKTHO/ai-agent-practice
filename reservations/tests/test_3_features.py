"""문제 3 픽업 예약 — 회귀 테스트(지킬 기능: 고치기 전후 모두 통과).

정답은 docs/rules-3.md(RP1~RP6 · 제약 1~3 · 결정 테이블)로 계산한 값이다(지금 화면 값을 베끼지 않았다).
번호는 harness/CONTRACT-3.md 「지킬 기능」 표의 번호다. 화면의 결과 문구와 저장된 예약 · 알림 수로 확인한다.
테스트 형식은 CLAUDE.md 「테스트 표준」: 본문을 Given → When → Then으로 나누고, 정답 데이터셋의 한 줄이 subTest 한 행이다.
새 도우미 함수는 없다(제공 도구 flow.py · factories.py와 Django 내장 assertion만 쓴다).

공통 조건: 본점 08:00~20:00 · 월요일 휴무, 상품 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00 서울 시각.
지금 시각은 setUp에서 고정한다(이 파일의 모든 테스트가 거친다. test_3_problem.py도 같은 setUp을 가진다).
픽업 날짜는 화~토요일로 잡는다(월 · 일요일은 휴무 요일 판단 C1이 걸려 있어 test_3_problem.py가 맡는다).
  12-01(화) 12-02(수) 12-03(목) 12-04(금) 12-05(토) / 12-08(화) = 오늘부터 7일째 / 12-09(수) = 8일째

행의 정답: 거절이면 그 안내 문구가 화면에 그대로 보이고 저장된 수가 그대로다. 「받는다」(ACCEPTED)이면 「예약 완료」가 보이고
예약 · 알림이 1건씩 늘어난다. 화면 문구는 「예약 완료: 확인 번호 P…」이므로 ": 확인 번호" 앞까지를 정답과 맞춘다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

SLUG = "walnut-campagne"
ACCEPTED = "예약 완료"  # 정답 데이터셋 행의 정답이 「받는다」일 때 적는 표시

MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_LEFT = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."  # RP6 문구 — .format(남은 수량)

# 「예약 현황」 표(templates/reservations/_status.html)의 한 줄 — 본점 기준
STATUS_ROW = (
    '<tr><td data-col="date">{date}</td><td data-col="store">본점 (08:00~20:00, 월요일 휴무)</td>'
    '<td data-col="product">{product}</td><td class="num" data-col="total">{total}개</td>'
    '<td class="num" data-col="limit">{limit}개</td><td data-col="state">{state}</td></tr>'
)
STATE_OK = "정상"
STATE_OVER = '<span class="soldout">한도 초과</span>'


class PickupFeatures(TestCase):
    def setUp(self):
        # 모든 테스트 공통 Given: 지금 = 2026-12-01(화) 14:00 서울 시각 · 본점 · 호두 깜빠뉴(한도 12)
        self.enterContext(frozen_now("2026-12-01 14:00"))
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread", 1), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_saves_one_reservation_and_one_notification(self):
        # Given: E1 — 12-02(수) 11:00, 2개, 그날 0개 / 한도 12

        # When
        result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")

        # Then
        self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
        saved = Reservation.objects.get()
        self.assertEqual((saved.store_id, saved.product_id, saved.quantity), (self.store.pk, self.product.pk, 2))
        self.assertEqual(saved.pickup_at, at("2026-12-02 11:00"))
        self.assertEqual(Notification.objects.get().reservation_id, saved.pk)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-002
    def test_ok_second_reservation_adds_one_more_of_each(self):
        # Given: 다른 날 두 건 — 12-02 11:00 1개, 12-03 15:00 3개

        # When
        first = reserve(self.client, self.store, SLUG, 1, "2026-12-02", "11:00")
        second = reserve(self.client, self.store, SLUG, 3, "2026-12-03", "15:00")

        # Then: 확인 번호 P00001 → P00002, 예약 2건 · 알림 2건
        self.assertEqual(first["message"], "예약 완료: 확인 번호 P00001")
        self.assertEqual(second["message"], "예약 완료: 확인 번호 P00002")
        self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 2})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_business_hours_boundaries(self):
        # Given: 본점 08:00~20:00 → 마감 30분 전 = 19:30. 정답 데이터셋(시각, 수량 → 정답)
        rows = [
            ("19:30", 1, ACCEPTED),  # 마감 30분 전 포함
            ("19:31", 1, MSG_HOURS),  # 한 칸 넘음
            ("08:00", 1, ACCEPTED),  # 여는 시각 포함
            ("07:59", 1, MSG_HOURS),  # 한 칸 넘음
            ("19:45", 2, MSG_HOURS),  # E4
        ]
        for time, quantity, expected in rows:
            with self.subTest(time=time, quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", time)
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-002
    def test_rp2_uses_each_stores_hours(self):
        # Given: 다른 매장 09:00~18:00 → 마감 30분 전 = 17:30. 정답 데이터셋(시각 → 정답)
        other = make_pickup_store("서면점", opens=9, closes=18, closed_weekday=0)
        message = "픽업 시각은 09:00~17:30 사이여야 합니다."
        rows = [
            ("09:00", ACCEPTED),
            ("17:30", ACCEPTED),
            ("08:59", message),  # 한 칸 넘음
            ("17:31", message),  # 한 칸 넘음
        ]
        for time, expected in rows:
            with self.subTest(time=time):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, other, SLUG, 1, "2026-12-02", time)
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_from_now_boundary(self):
        # Given: 지금 12-01(화) 14:00. 정답 데이터셋(오늘 12-01의 시각, 수량 → 정답)
        rows = [
            ("16:00", 1, ACCEPTED),  # 정확히 2시간 뒤 포함
            ("15:59", 1, MSG_LEAD),  # 한 칸 넘음
            ("15:30", 2, MSG_LEAD),  # E5
        ]
        for time, quantity, expected in rows:
            with self.subTest(time=time, quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, quantity, "2026-12-01", time)
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-002
    def test_rp3_after_two_hours_is_accepted(self):
        # Given: 2시간 뒤를 넘긴 값. 정답 데이터셋(날짜, 시각 → 정답)
        rows = [
            ("2026-12-01", "16:01", ACCEPTED),
            ("2026-12-02", "13:00", ACCEPTED),  # 다음 날 같은 시각 전
        ]
        for date, time, expected in rows:
            with self.subTest(date=date, time=time):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, 1, date, time)
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_seven_days_boundary(self):
        # Given: 오늘 12-01. 정답 데이터셋(날짜 → 정답)
        rows = [
            ("2026-12-08", ACCEPTED),  # 7일째 포함
            ("2026-12-09", MSG_DAYS),  # 8일째, 한 칸 넘음(E6)
        ]
        for date, expected in rows:
            with self.subTest(date=date):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, 2, date, "11:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-002
    def test_rp4_today_accepted_and_past_rejected(self):
        # Given: 오늘 12-01(화)과 지난 날짜 11-28(토). 정답 데이터셋(날짜, 시각 → 정답)
        rows = [
            ("2026-12-01", "18:00", ACCEPTED),  # 오늘 포함
            ("2026-11-28", "11:00", MSG_DAYS),  # 지난 날짜
        ]
        for date, time, expected in rows:
            with self.subTest(date=date, time=time):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, 1, date, time)
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_boundaries(self):
        # Given: 정답 데이터셋(수량, 날짜 → 정답). 날짜를 달리해 한도(12)에 걸리지 않게 한다
        rows = [
            (1, "2026-12-02", ACCEPTED),
            (10, "2026-12-03", ACCEPTED),
            (11, "2026-12-02", MSG_QTY),  # 한 칸 넘음(E7)
            (0, "2026-12-02", MSG_QTY),  # 한 칸 모자람
        ]
        for quantity, date, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, quantity, date, "12:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_limit_rejected_with_remaining(self):
        # Given: 한도 12, 12-02 11:00에 10개가 있다. 정답 데이터셋(같은 11:00에 요청한 수량 → 정답, 위에서 아래로 차례로)
        Reservation.objects.create(
            store=self.store, product=self.product, quantity=10,
            pickup_at=at("2026-12-02 11:00"), created_at=at("2026-12-01 09:00"),
        )
        rows = [
            (3, MSG_LEFT.format(2)),  # 10+3=13 > 12
            (2, ACCEPTED),  # 10+2=12, 한도를 딱 채움
            (1, MSG_LEFT.format(0)),  # 12+1=13
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_default_limit_20_when_no_capacity_row(self):
        # Given: 한도 행이 없는 매장은 하루 한도 20, 11:00에 19개가 있다. 정답 데이터셋(수량 → 정답)
        other = make_pickup_store("서면점", opens=8, closes=20, closed_weekday=0)
        Reservation.objects.create(
            store=other, product=self.product, quantity=19,
            pickup_at=at("2026-12-02 11:00"), created_at=at("2026-12-01 09:00"),
        )
        rows = [
            (2, MSG_LEFT.format(1)),  # 19+2=21 > 20
            (1, ACCEPTED),  # 19+1=20
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, other, SLUG, quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-003
    def test_rp6_other_store_and_other_product_not_counted(self):
        with self.subTest("다른 매장의 예약은 더하지 않는다"):
            # Given: 본점 호두가 12-02 11:00에 한도 12를 이미 채웠고, 서면점은 한도 행이 없다(20)
            other_store = make_pickup_store("서면점", opens=8, closes=20, closed_weekday=0)
            Reservation.objects.create(
                store=self.store, product=self.product, quantity=12,
                pickup_at=at("2026-12-02 11:00"), created_at=at("2026-12-01 09:00"),
            )
            before = saved_counts()
            # When
            result = reserve(self.client, other_store, SLUG, 10, "2026-12-02", "11:00")
            # Then: 0+10 ≤ 20 → 완료
            self.assertEqual(result["message"].split(": 확인 번호")[0], ACCEPTED)
            self.assertEqual(
                saved_counts(),
                {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1},
            )

        with self.subTest("다른 상품의 예약은 더하지 않는다"):
            # Given: 본점 단팥빵이 12-03 11:00에 10개 있다(더하면 20 > 12로 거절되므로, 더하지 않아야 받는다)
            other_product = make_product("단팥빵", self.product.category, slug="red-bean-bun")
            Reservation.objects.create(
                store=self.store, product=other_product, quantity=10,
                pickup_at=at("2026-12-03 11:00"), created_at=at("2026-12-01 09:00"),
            )
            before = saved_counts()
            # When
            result = reserve(self.client, self.store, SLUG, 10, "2026-12-03", "11:00")
            # Then: 호두 0+10 ≤ 12 → 완료
            self.assertEqual(result["message"].split(": 확인 번호")[0], ACCEPTED)
            self.assertEqual(
                saved_counts(),
                {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1},
            )

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_quantity_beats_date_and_hours(self):
        # Given: 수량 11개 + 날짜 범위 밖(12-10) + 영업시간 밖(07:00)
        before = saved_counts()

        # When
        result = reserve(self.client, self.store, SLUG, 11, "2026-12-10", "07:00")

        # Then: 수량(RP5) 안내 하나만
        self.assertEqual(result["message"], MSG_QTY)
        self.assertEqual(saved_counts(), before)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-002
    def test_prio_date_range_beats_hours_lead_and_limit(self):
        # Given: 날짜 범위 밖 + 영업시간 밖. 정답 데이터셋(날짜 → 정답): 미래와 과거 모두
        rows = [
            ("2026-12-10", MSG_DAYS),
            ("2026-11-28", MSG_DAYS),
        ]
        for date, expected in rows:
            with self.subTest(date=date):
                before = saved_counts()
                # When
                result = reserve(self.client, self.store, SLUG, 2, date, "07:00")
                # Then: 날짜(RP4) 안내
                self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts(), before)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-003
    def test_prio_hours_beats_lead_time(self):
        # Given: 오늘 12-01 07:00은 영업시간 밖이면서 이미 지난 시각
        before = saved_counts()

        # When
        result = reserve(self.client, self.store, SLUG, 2, "2026-12-01", "07:00")

        # Then: 영업시간(RP2) 안내 하나만
        self.assertEqual(result["message"], MSG_HOURS)
        self.assertEqual(saved_counts(), before)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-004
    def test_prio_lead_time_beats_limit(self):
        # Given: 오늘 12-01 15:00(2시간이 안 됨)에 이미 10개가 있다
        Reservation.objects.create(
            store=self.store, product=self.product, quantity=10,
            pickup_at=at("2026-12-01 15:00"), created_at=at("2026-12-01 09:00"),
        )
        before = saved_counts()

        # When: 3개 요청(10+3=13 > 12로 한도도 넘는다)
        result = reserve(self.client, self.store, SLUG, 3, "2026-12-01", "15:00")

        # Then: 2시간(RP3) 안내 하나만
        self.assertEqual(result["message"], MSG_LEAD)
        self.assertEqual(saved_counts(), before)

    # 기능: 「예약 현황」 표는 날짜 · 매장 · 상품별 예약 합계를 보여 주고, 하루 한도를 넘으면 「한도 초과」로 표시한다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_st_rows_sum_by_seoul_date_store_product(self):
        # Given: 서울 12-02 본점 호두 08:00 6개(UTC로는 전날) + 19:30 8개, 12-03 5개, 한도 행 없는 단팥빵 12-02 3개
        other_product = make_product("단팥빵", self.product.category, slug="red-bean-bun")
        for product, quantity, when in [
            (self.product, 6, "2026-12-02 08:00"),
            (self.product, 8, "2026-12-02 19:30"),
            (self.product, 5, "2026-12-03 11:00"),
            (other_product, 3, "2026-12-02 11:00"),
        ]:
            Reservation.objects.create(
                store=self.store, product=product, quantity=quantity,
                pickup_at=at(when), created_at=at("2026-12-01 09:00"),
            )

        # When
        response = self.client.get("/reservations/new/")

        # Then: 정답 데이터셋 3줄이 표의 한 줄씩(다른 줄은 없다)
        self.assertInHTML(STATUS_ROW.format(date="12-02(수)", product="호두 깜빠뉴", total=14, limit=12, state=STATE_OVER), response.content.decode(), count=1)
        self.assertInHTML(STATUS_ROW.format(date="12-02(수)", product="단팥빵", total=3, limit=20, state=STATE_OK), response.content.decode(), count=1)
        self.assertInHTML(STATUS_ROW.format(date="12-03(목)", product="호두 깜빠뉴", total=5, limit=12, state=STATE_OK), response.content.decode(), count=1)
        self.assertContains(response, 'data-col="date"', count=3)

    # 기능: 「예약 현황」 표는 날짜 · 매장 · 상품별 예약 합계를 보여 주고, 하루 한도를 넘으면 「한도 초과」로 표시한다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-002
    def test_st_over_limit_boundary(self):
        # Given: 정답 데이터셋(날짜, 합계 → 표시). 한도 12
        rows = [
            ("2026-12-04", "12-04(금)", 12, STATE_OK),  # 한도와 같음
            ("2026-12-05", "12-05(토)", 13, STATE_OVER),  # 한도를 1 넘음
        ]
        for day, _, total, _ in rows:
            Reservation.objects.create(
                store=self.store, product=self.product, quantity=total,
                pickup_at=at(f"{day} 11:00"), created_at=at("2026-12-01 09:00"),
            )

        # When
        response = self.client.get("/reservations/new/")

        # Then
        for _, label, total, state in rows:
            with self.subTest(total=total):
                self.assertInHTML(STATUS_ROW.format(date=label, product="호두 깜빠뉴", total=total, limit=12, state=state), response.content.decode(), count=1)

    # 기능: 「예약 현황」 표는 날짜 · 매장 · 상품별 예약 합계를 보여 주고, 하루 한도를 넘으면 「한도 초과」로 표시한다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-003
    def test_st_screen_reservation_appears_in_table(self):
        # Given: 예약이 하나도 없는 표
        empty = self.client.get("/reservations/new/")

        # When: 화면에서 2개를 예약하고, 이어서 수량 거절(11개)을 한 번 요청한다
        accepted = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")
        after_accepted = self.client.get("/reservations/new/")
        rejected = reserve(self.client, self.store, SLUG, 11, "2026-12-02", "12:00")
        after_rejected = self.client.get("/reservations/new/")

        # Then: 받은 예약은 표에 2개로 오르고, 거절된 요청은 표를 바꾸지 않는다
        row = STATUS_ROW.format(date="12-02(수)", product="호두 깜빠뉴", total=2, limit=12, state=STATE_OK)
        self.assertContains(empty, "아직 예약이 없습니다.")
        self.assertContains(empty, 'data-col="date"', count=0)
        self.assertTrue(accepted["ok"])
        self.assertInHTML(row, after_accepted.content.decode(), count=1)
        self.assertFalse(rejected["ok"])
        self.assertInHTML(row, after_rejected.content.decode(), count=1)
        self.assertContains(after_rejected, 'data-col="date"', count=1)
