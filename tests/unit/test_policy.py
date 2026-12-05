import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'services'))
from common.policy import VN, days, late_fee, validate_booking


@pytest.fixture
def start():
    return datetime(2027, 1, 10, 10, 0, tzinfo=VN)


def test_under_60_minutes_rejected(start):
    with pytest.raises(ValueError, match='60'):
        validate_booking(start, start + timedelta(days=1), start - timedelta(minutes=59))


@pytest.mark.parametrize('hour,minute', [(10, 15), (10, 1), (22, 0), (7, 30)])
def test_invalid_slot(start, hour, minute):
    bad = start.replace(hour=hour, minute=minute)
    with pytest.raises(ValueError):
        validate_booking(bad, bad + timedelta(days=1), bad - timedelta(hours=3))


def test_exact_lead_and_2130_allowed(start):
    end = (start + timedelta(days=1)).replace(hour=21, minute=30)
    validate_booking(start, end, start - timedelta(hours=1))


@pytest.mark.parametrize('seconds,expected', [(1, 1), (86400, 1), (86401, 2), (172800, 2)])
def test_continuous_rental_round_up(start, seconds, expected):
    assert days(start, start + timedelta(seconds=seconds)) == expected


@pytest.mark.parametrize('seconds,expected', [(0, 0), (7200, 0), (7201, 10000), (10800, 10000), (10801, 20000)])
def test_late_fee_grace_and_hour_rounding(start, seconds, expected):
    assert late_fee(240000, start, start + timedelta(seconds=seconds)) == expected


def test_final_vnd_half_up_rounding(start):
    assert late_fee(100001, start, start + timedelta(hours=3)) == 4167


def test_utc_conversion_preserves_policy(start):
    validate_booking(start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc), start - timedelta(hours=2))


def test_microsecond_over_grace_uses_exact_decimal(start):
    assert late_fee(240000,start,start+timedelta(hours=2,microseconds=1))==10000


def test_minimum_rental_is_24_hours(start):
    with pytest.raises(ValueError, match="24"):
        validate_booking(start, start + timedelta(hours=23, minutes=30), start - timedelta(hours=2))
    validate_booking(start, start + timedelta(days=1), start - timedelta(hours=2))
