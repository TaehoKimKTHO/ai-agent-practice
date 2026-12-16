"""문제 3 픽업 예약 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

정답은 docs/rules-3.md(RP1 · RP6 · 결정 테이블 E2 · E3 · E8 · E9)로 계산한 값이다. 지금 화면의 결과를 베끼지 않았다.
번호는 harness/CONTRACT-3.md 「재현 테스트」 표의 번호다. 형식은 test_3_features.py와 같다(Given → When → Then · 한 줄 = subTest 한 행).
새 도우미 함수는 없다(제공 도구 flow.py · factories.py만 쓴다).

공통 조건: 본점 08:00~20:00 · 월요일 휴무, 상품 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00 서울 시각
(setUp에서 고정한다. test_3_features.py와 같은 꼴이다).
  12-06 = 일요일 · 12-07 = 월요일 · 12-02 = 수요일 (모두 오늘부터 7일 이내)

행의 정답: 거절이면 그 안내 문구가 화면에 그대로 보이고 저장된 수가 그대로다. 「받는다」(ACCEPTED)이면 「예약 완료」가 보이고
예약 · 알림이 1건씩 늘어난다. 화면 문구는 「예약 완료: 확인 번호 P…」이므로 ": 확인 번호" 앞까지를 정답과 맞춘다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

SLUG = "walnut-campagne"
ACCEPTED = "예약 완료"  # 정답 데이터셋 행의 정답이 「받는다」일 때 적는 표시

MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_CLOSED_MON = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_LEFT = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."  # RP6 문구 — .format(남은 수량)


class PickupProblem(TestCase):
    def setUp(self):
        # 모든 테스트 공통 Given: 지금 = 2026-12-01(화) 14:00 서울 시각 · 본점 · 호두 깜빠뉴(한도 12)
        self.enterContext(frozen_now("2026-12-01 14:00"))
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread", 1), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_monday_closed_sunday_open(self):
        # Given: 본점은 월요일 휴무. 정답 데이터셋(날짜 → 정답, 11:00 · 2개)
        rows = [
            ("2026-12-07", MSG_CLOSED_MON),  # E2 월요일 → 휴무 안내
            ("2026-12-06", ACCEPTED),  # E3 일요일은 휴무가 아니라 받는다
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

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_weekday_follows_store_setting(self):
        # Given: 다른 매장은 수요일(2) 휴무 — 월요일로 못 박은 코드를 잡는다. 정답 데이터셋(날짜 → 정답, 11:00 · 1개)
        other = make_pickup_store("서면점", opens=8, closes=20, closed_weekday=2)
        rows = [
            ("2026-12-02", "선택한 날(수요일)은 서면점 휴무일입니다."),  # 수요일
            ("2026-12-07", ACCEPTED),  # 월요일은 서면점 휴무가 아니다
            ("2026-12-03", ACCEPTED),  # 목요일
        ]
        for date, expected in rows:
            with self.subTest(date=date):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, other, SLUG, 1, date, "11:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-003
    def test_c1_closed_day_beats_business_hours(self):
        # Given: 07:00(영업시간 밖) 요청. 정답 데이터셋(날짜 → 정답, 2개) — 제약 1: 휴무(RP1) → 영업시간(RP2)
        rows = [
            ("2026-12-07", MSG_CLOSED_MON),  # 월요일 07:00도 휴무 안내가 우선
            ("2026-12-02", MSG_HOURS),  # 휴무가 아닌 수요일 07:00은 영업시간 안내(비교용)
        ]
        for date, expected in rows:
            with self.subTest(date=date):
                before = saved_counts()
                # When
                result = reserve(self.client, self.store, SLUG, 2, date, "07:00")
                # Then
                self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts(), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_other_time_same_day_is_counted(self):
        # Given: 한도 12, 12-02 11:00에 10개. 정답 데이터셋(시각, 수량 → 정답, 위에서 아래로 차례로)
        Reservation.objects.create(
            store=self.store, product=self.product, quantity=10,
            pickup_at=at("2026-12-02 11:00"), created_at=at("2026-12-01 09:00"),
        )
        rows = [
            ("12:00", 3, MSG_LEFT.format(2)),  # E8 10+3=13 > 12
            ("12:00", 2, ACCEPTED),  # E9 10+2=12, 한도를 딱 채움
            ("15:00", 1, MSG_LEFT.format(0)),  # 12+1=13, 또 다른 시각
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

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_seoul_day_boundary_merges_morning_and_evening(self):
        # Given: 서울 12-02의 08:00(UTC로는 전날 23:00) 6개 + 19:30 4개 = 10개. 정답 데이터셋(수량 → 정답, 12:00)
        for quantity, when in [(6, "2026-12-02 08:00"), (4, "2026-12-02 19:30")]:
            Reservation.objects.create(
                store=self.store, product=self.product, quantity=quantity,
                pickup_at=at(when), created_at=at("2026-12-01 09:00"),
            )
        rows = [
            (3, MSG_LEFT.format(2)),  # 6+4+3=13
            (2, ACCEPTED),  # 6+4+2=12
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "12:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-003
    def test_c2_request_at_opening_time_counts_same_seoul_day(self):
        # Given: 서울 12-02 19:30에 10개. 같은 날 08:00(UTC로는 전날)에 요청한다. 정답 데이터셋(수량 → 정답)
        Reservation.objects.create(
            store=self.store, product=self.product, quantity=10,
            pickup_at=at("2026-12-02 19:30"), created_at=at("2026-12-01 09:00"),
        )
        rows = [
            (3, MSG_LEFT.format(2)),  # 19:30의 10개와 합쳐 13
            (2, ACCEPTED),  # 10+2=12
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                added = int(expected == ACCEPTED)
                # When
                result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "08:00")
                # Then
                self.assertEqual(result["message"].split(": 확인 번호")[0], expected)
                self.assertEqual(
                    saved_counts(),
                    {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
                )

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-004
    def test_c2_other_seoul_dates_are_not_counted(self):
        # Given: 서울 날짜가 다른 예약 — 12-01 19:30 · 12-03 08:00(UTC로는 12-02 23:00) · 12-03 11:00의 각 10개
        for when in ["2026-12-01 19:30", "2026-12-03 08:00", "2026-12-03 11:00"]:
            Reservation.objects.create(
                store=self.store, product=self.product, quantity=10,
                pickup_at=at(when), created_at=at("2026-12-01 09:00"),
            )
        before = saved_counts()

        # When: 12-02 12:00에 10개
        result = reserve(self.client, self.store, SLUG, 10, "2026-12-02", "12:00")

        # Then: 0+10 ≤ 12 → 완료(다른 날의 예약은 세지 않는다)
        self.assertEqual(result["message"].split(": 확인 번호")[0], ACCEPTED)
        self.assertEqual(
            saved_counts(),
            {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1},
        )
