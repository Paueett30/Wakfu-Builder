import pytest

from fragua.datos.catalogo import cargar


@pytest.fixture(scope="session")
def cat():
    return cargar()


def buscar(cat, pred):
    return next(o for o in cat.objetos.values() if pred(o))
