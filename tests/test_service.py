from contextlib import nullcontext
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.domain import ErrInvalidInput, ErrConflict
from app.service import Library, fine_for

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def service(status="active"):
    repo = Mock()
    repo.users.get_by_id.return_value = SimpleNamespace(status=status, role="reader")
    store = SimpleNamespace(transaction=lambda: nullcontext(repo))
    return Library(store, lambda: NOW), repo


def test_blocked_reader():
    lib, repo = service("blocked")
    with pytest.raises(ErrInvalidInput):
        lib.reserve("user", "copy")
    repo.reservations.create.assert_not_called()


def test_maximum_interval():
    lib, repo = service()
    lib.reserve("user", "copy")
    repo.reservations.create.assert_called_once_with("user", "copy", NOW, NOW + timedelta(hours=48))


def test_long_reservation():
    lib, repo = service()
    with pytest.raises(ErrInvalidInput):
        lib.reserve("user", "copy", 49)
    repo.reservations.create.assert_not_called()


def test_return_once():
    lib, repo = service()
    repo.loans.lock.return_value.returned_at = NOW
    with pytest.raises(ErrConflict):
        lib.give_back("loan")
    repo.loans.close.assert_not_called()


def test_late_fee():
    assert fine_for(NOW, NOW - timedelta(days=1)) == 0
    assert fine_for(NOW, NOW + timedelta(days=3)) == 150
