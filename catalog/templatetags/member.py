"""회원 등급별 할인율과 회원가를 계산하는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}

할인율은 설정(MEMBER_DISCOUNT_RATES)에서 여기서만 읽는다.
화면(목록 · 상세 · 장바구니 · 주문 · 배너)은 모두 이 두 함수를 쓴다.
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(정수 %)을 설정에서 읽어 돌려준다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 할인이 없는 등급은 정가 그대로다."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
