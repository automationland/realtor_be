from collections.abc import Callable

from app.domain.repositories import UnitOfWork


def data_summary(uow_factory: Callable[[], UnitOfWork]) -> dict:
    with uow_factory() as uow:
        return uow.stats.summary()
