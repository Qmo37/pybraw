import pytest

from pybraw import verify, ResolutionScale


@pytest.fixture
def clip_resolutions(clip):
    return verify(clip.as_IBlackmagicRawClipResolutions())


def test_GetResolutionCount(clip_resolutions):
    assert verify(clip_resolutions.GetResolutionCount()) == 4


@pytest.mark.parametrize('index,width,height', [
    (0, 4096, 2160),
    (1, 2048, 1080),
    (2, 1024, 540),
    (3, 512, 270),
])
def test_GetResolution(clip_resolutions, index, width, height):
    assert verify(clip_resolutions.GetResolution(index)) == (width, height)


@pytest.mark.parametrize('width,height,scale', [
    (4096, 2160, ResolutionScale.Full),
    (4095, 2159, ResolutionScale.Half),
])
def test_GetClosestScaleForResolution(clip_resolutions, width, height, scale):
    actual = ResolutionScale(verify(clip_resolutions.GetClosestScaleForResolution(width, height)))
    assert actual == scale
