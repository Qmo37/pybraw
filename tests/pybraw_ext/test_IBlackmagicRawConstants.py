import pytest
from pybraw import _pybraw, verify


@pytest.fixture
def clip_attrs(clip):
    return verify(clip.as_IBlackmagicRawClipProcessingAttributes())


@pytest.fixture
def frame_attrs(codec, clip, clip_attrs):
    class CapturingCallback(_pybraw.BlackmagicRawCallback):
        def ReadComplete(self, job, result, frame):
            self.frame = frame

    cb = CapturingCallback()
    verify(codec.SetCallback(cb))
    read_job = verify(clip.CreateJobReadFrame(0))
    verify(read_job.Submit())
    read_job.Release()
    verify(codec.FlushJobs())
    return verify(cb.frame.as_IBlackmagicRawFrameProcessingAttributes())


def test_GetClipAttributeRange(clip_attrs):
    value_min, value_max, is_readonly = verify(clip_attrs.GetClipAttributeRange(
        _pybraw.blackmagicRawClipProcessingAttributeToneCurveWhiteLevel,
    ))
    assert value_min.to_py() == 0.0
    assert value_max.to_py() == 2.0
    assert is_readonly is False


def test_GetClipAttributeList(clip_attrs):
    array, array_len, is_readonly = verify(clip_attrs.GetClipAttributeList(
        _pybraw.blackmagicRawClipProcessingAttributeColorScienceGen,
    ))
    actual = [value.to_py() for value in array]
    assert array_len == len(actual)
    assert is_readonly is False


def test_GetFrameAttributeRange(frame_attrs):
    value_min, value_max, is_readonly = verify(frame_attrs.GetFrameAttributeRange(
        _pybraw.blackmagicRawFrameProcessingAttributeWhiteBalanceKelvin,
    ))
    assert value_min.to_py() == 2000
    assert value_max.to_py() == 50000
    assert is_readonly is False


def test_GetFrameAttributeList(frame_attrs):
    array, array_len, is_readonly = verify(frame_attrs.GetFrameAttributeList(
        _pybraw.blackmagicRawFrameProcessingAttributeISO,
    ))
    actual = [value.to_py() for value in array]
    assert array_len == len(actual)
    assert is_readonly is False


def test_GetISOList(clip_attrs):
    array, array_len, is_readonly = verify(clip_attrs.GetISOList())
    assert array_len > 0
    assert len(array) == array_len
