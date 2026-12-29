import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")
from lab.baseline import canonical, splits


def test_groups():
    assert canonical("  EXAMPLE/%2541 ") == "example/a"
    text = np.array([str(i // 4) for i in range(400)])
    y = np.arange(400) % 2
    (_name, train, test), (_name2, t2, s2) = list(splits(text, y))
    assert (len(train), len(test)) == (280, 60)
    assert not set(text[t2]) & set(text[s2])
