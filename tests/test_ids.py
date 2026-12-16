import random

import pytest

from trdoc.ids import find_tax_ids, is_tckn, is_vkn, random_vkn


@pytest.mark.parametrize("value", ["4540536920", "5260181599", "0830166136", "1860913903"])
def test_valid_vkn(value):
    assert is_vkn(value)


@pytest.mark.parametrize("value", ["4540536921", "454053692", "45405369200", "45405a6920", ""])
def test_invalid_vkn(value):
    assert not is_vkn(value)


def test_tckn():
    assert is_tckn("10000000146")
    assert not is_tckn("10000000147")
    assert not is_tckn("01234567890")


def test_random_vkn_is_valid():
    rng = random.Random(1)
    assert all(is_vkn(random_vkn(rng)) for _ in range(200))


def test_find_tax_ids_skips_other_numbers():
    text = "VKN: 4540536920  Tel: 0332 000 00 00  Fatura No DHT2026000000147  TCKN 10000000146"
    assert find_tax_ids(text) == [("4540536920", "VKN"), ("10000000146", "TCKN")]
