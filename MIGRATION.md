# Migrating pybraw from Blackmagic RAW SDK 2.1 to 5.1

This document records every change made when adapting pybraw from Blackmagic RAW SDK 2.1 to SDK 5.1. It is intended as a reference for future maintainers and as a guide for anyone upgrading again.

---

## Table of Contents

1. [Overview](#overview)
2. [Files Changed — Quick Reference](#files-changed--quick-reference)
3. [Breaking Changes](#breaking-changes)
4. [New Enums](#new-enums)
5. [New Interfaces](#new-interfaces)
6. [New Methods on Existing Interfaces](#new-methods-on-existing-interfaces)
7. [Changed Method Signatures](#changed-method-signatures)
8. [Updated Enum Values](#updated-enum-values)
9. [New Image Format Support](#new-image-format-support)
10. [Python `constants.py` Changes](#python-constantspy-changes)
11. [Build Configuration](#build-configuration)
12. [Test Changes](#test-changes)
13. [Build and Runtime Instructions](#build-and-runtime-instructions)

---

## Overview

SDK 2.1 → 5.1 is a **vtable-breaking change**. The IID (interface identifier) values changed for many interfaces, and new virtual method slots were inserted. The compiled C extension (`_pybraw.so`) must be linked against the SDK 5.1 `libBlackmagicRawAPI.so` — mixing versions will cause undefined behaviour or crashes.

**Platform:** Linux (Ubuntu 24), CPU-only decoding. No GPU support was needed or tested.

**SDK source:** The SDK 5.1 files were extracted from the RPM package at `BlackmagicRAW_5.1/`. The `.so` runtime library is at `BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI/libBlackmagicRawAPI.so`.

**Unchanged SDK files:** `vendor/linux/include/LinuxCOM.h` and `vendor/linux/include/BlackmagicRawAPIDispatch.cpp` are byte-for-byte identical between SDK 2.1 and 5.1 — neither was modified.

**Build tooling:** `uv` is used instead of conda. The virtual environment lives in `.venv/`.

---

## Files Changed — Quick Reference

| File | What changed |
|---|---|
| `vendor/linux/include/BlackmagicRawAPI.h` | Replaced entirely with the SDK 5.1 version |
| `ext/pybraw_ext.cpp` | 8 new interfaces, 6 new enums, ~20 new methods on existing interfaces; `IBlackmagicRawConstants` removed; internal struct fixes; added `DEF_QUERY_INTERFACE(IBlackmagicRawFrame, IBlackmagicRawFrameProcessingAttributes)` |
| `src/pybraw/constants.py` | 5 new `PixelFormat` variants; 4 `ResolutionScale` Flipped variants removed; `is_flipped()` removed |
| `setup.py` | Version bumped `2.1.0` → `5.1.0`; `library_dirs` and `runtime_library_dirs` added for SDK 5.1 |
| `tests/pybraw_ext/conftest.py` | `constants` fixture removed (`IBlackmagicRawConstants` no longer exists) |
| `tests/pybraw_ext/test_IBlackmagicRawConstants.py` | Fully rewritten to use the new clip/frame-level APIs |
| `tests/pybraw_ext/test_IBlackmagicRawClipResolutions.py` | Removed `flipped` parameter from `GetClosestScaleForResolution` test |
| `tests/test_constants.py` | `test_factor` updated to use `Eighth` instead of `Eighth_Flipped` |
| `tests/pybraw_ext/test_IBlackmagicRawPipelineDevice.py` | `test_GetIndex` no longer asserts a hardcoded device index of 0 |

---

## Breaking Changes

These are changes that require updates to calling code when upgrading from SDK 2.1.

### 1. `IBlackmagicRawConstants` interface removed

SDK 5.1 deleted `IBlackmagicRawConstants` entirely. Its three methods were moved to per-clip and per-frame interfaces, losing the camera-type string parameter (the clip implicitly knows its own camera type).

| SDK 2.1 | SDK 5.1 |
|---|---|
| `codec.as_IBlackmagicRawConstants()` | *(no equivalent — acquire from a clip)* |
| `constants.GetClipProcessingAttributeRange(cameraType, attr)` | `clip_attrs.GetClipAttributeRange(attr)` |
| `constants.GetClipProcessingAttributeList(cameraType, attr)` | `clip_attrs.GetClipAttributeList(attr)` |
| `constants.GetISOListForAnalogGain(cameraType, gain, dualISO)` | `clip_attrs.GetISOList()` |

Where `clip_attrs` is obtained via:
```python
clip_attrs = verify(clip.as_IBlackmagicRawClipProcessingAttributes())
```

Frame-level equivalents are also now available on `IBlackmagicRawFrameProcessingAttributes`:
```python
frame_attrs = verify(frame.as_IBlackmagicRawFrameProcessingAttributes())
frame_attrs.GetFrameAttributeRange(attr)
frame_attrs.GetFrameAttributeList(attr)
frame_attrs.GetISOList()
```

### 2. `IBlackmagicRawJob.PopUserData` removed

SDK 5.1's `IBlackmagicRawJob` has only four vtable methods: `Submit`, `Abort`, `SetUserData`, `GetUserData`. The SDK 2.1 `PopUserData` vtable slot is gone. The pybraw Python-level helper `PopUserData` (which was implemented on top of `Get`/`SetUserData`) was kept as a convenience method and does not make a direct vtable call, so it is unaffected.

### 3. `ResolutionScale` Flipped variants removed

SDK 5.1 dropped the four `UpsideDown` resolution scale enum values. The corresponding Python wrappers no longer exist:

```python
# These no longer work in SDK 5.1:
ResolutionScale.Full_Flipped
ResolutionScale.Half_Flipped
ResolutionScale.Quarter_Flipped
ResolutionScale.Eighth_Flipped
```

The `is_flipped()` method on `ResolutionScale` was also removed.

### 4. `GetClosestScaleForResolution` signature changed

The `requestUpsideDown: bool` parameter was removed from `IBlackmagicRawClipResolutions.GetClosestScaleForResolution`.

```python
# SDK 2.1:
scale = verify(clip_resolutions.GetClosestScaleForResolution(width, height, False))

# SDK 5.1:
scale = verify(clip_resolutions.GetClosestScaleForResolution(width, height))
```

### 5. `SafeArray.data` type changed (internal, transparent to Python)

In the C++ header, `SafeArray.data` changed from `void*` to `uint8_t*`. The pybind11 binding was updated with an explicit cast. This is invisible to Python callers.

---

## New Enums

Six new enum types are exposed in SDK 5.1.

### `_BlackmagicRawImmersiveAttribute`

Attribute keys for immersive (VR/360°) video metadata.

| Python constant | Description |
|---|---|
| `blackmagicRawImmersiveAttributeOpticalLensProcessingDataFileUUID` | Lens processing data file UUID |
| `blackmagicRawImmersiveAttributeOpticalILPDFileName` | ILPD file name |
| `blackmagicRawImmersiveAttributeOpticalInteraxial` | Interaxial distance |
| `blackmagicRawImmersiveAttributeOpticalProjectionKind` | Projection kind |
| `blackmagicRawImmersiveAttributeOpticalCalibrationType` | Calibration type |
| `blackmagicRawImmersiveAttributeOpticalProjectionData` | Projection data blob |

### `_BlackmagicRawAnamorphicRatio`

Anamorphic de-squeeze ratio for geometry correction.

| Python constant | Description |
|---|---|
| `blackmagicRawAnamorphicRatioFromMetadata` | Read ratio from clip metadata |
| `blackmagicRawAnamorphicRatioDisabled` | No de-squeeze |
| `blackmagicRawAnamorphicRatio133x` | 1.33× |
| `blackmagicRawAnamorphicRatio15x` | 1.5× |
| `blackmagicRawAnamorphicRatio16x` | 1.6× |
| `blackmagicRawAnamorphicRatio166x` | 1.66× |
| `blackmagicRawAnamorphicRatio18x` | 1.8× |
| `blackmagicRawAnamorphicRatio2x` | 2× |

### `_BlackmagicRawRotation`

Rotation applied during decode.

| Python constant |
|---|
| `blackmagicRawRotationFromMetadata` |
| `blackmagicRawRotationDisabled` |
| `blackmagicRawRotationClockwise90` |
| `blackmagicRawRotationClockwise180` |
| `blackmagicRawRotationClockwise270` |

### `_BlackmagicRawFlip`

Flip applied during decode.

| Python constant |
|---|
| `blackmagicRawFlipFromMetadata` |
| `blackmagicRawFlipDisabled` |
| `blackmagicRawFlipHorizontal` |
| `blackmagicRawFlipVertical` |
| `blackmagicRawFlipBoth` |

### `_BlackmagicRawSizeLimit`

Output size limiting mode.

| Python constant | Description |
|---|---|
| `blackmagicRawSizeLimitNone` | No limit |
| `blackmagicRawSizeLimitScale` | Scale down to fit |
| `blackmagicRawSizeLimitCrop` | Crop to fit |

### `_BlackmagicRawImmersiveVideoTrack`

Which eye track in an immersive video clip.

| Python constant |
|---|
| `blackmagicRawImmersiveVideoTrackLeft` |
| `blackmagicRawImmersiveVideoTrackRight` |

---

## New Interfaces

Eight new interface classes were added. Each follows the existing pybind11 COM pattern: methods return `(HRESULT, value)` tuples, and parent interfaces gain an `as_XXX()` query method.

### `IBlackmagicRawClipGeometry`

Geometry overrides applied at decode time (anamorphic de-squeeze, rotation, flip).

Obtained via:
- `clip.as_IBlackmagicRawClipGeometry()` — query from an open clip
- `factory.CreateClipGeometry()` — create a standalone geometry object, pass to `OpenClipWithGeometry` or `CloneWithGeometry`

| Method | Returns |
|---|---|
| `GetAnamorphicRatio()` | `(HRESULT, BlackmagicRawAnamorphicRatio)` |
| `SetAnamorphicRatio(anamorphic)` | `HRESULT` |
| `GetRotation()` | `(HRESULT, BlackmagicRawRotation)` |
| `SetRotation(rotation)` | `HRESULT` |
| `GetFlip()` | `(HRESULT, BlackmagicRawFlip)` |
| `SetFlip(flip)` | `HRESULT` |

### `IBlackmagicRawClipAccelerometerMotion`

Accelerometer motion sensor samples embedded in the clip.

Obtained via `clip.as_IBlackmagicRawClipAccelerometerMotion()`.

| Method | Returns |
|---|---|
| `GetSampleRate()` | `(HRESULT, float)` |
| `GetSampleCount()` | `(HRESULT, int)` |
| `GetSampleSize()` | `(HRESULT, int)` |
| `GetSampleRange(startIndex, count)` | `(HRESULT, numpy.ndarray, int)` — float32 array |

### `IBlackmagicRawClipGyroscopeMotion`

Gyroscope motion sensor samples. Identical structure to accelerometer.

Obtained via `clip.as_IBlackmagicRawClipGyroscopeMotion()`.

| Method | Returns |
|---|---|
| `GetSampleRate()` | `(HRESULT, float)` |
| `GetSampleCount()` | `(HRESULT, int)` |
| `GetSampleSize()` | `(HRESULT, int)` |
| `GetSampleRange(startIndex, count)` | `(HRESULT, numpy.ndarray, int)` — float32 array |

### `IBlackmagicRawClipPDAFData`

Phase-detection autofocus (PDAF) image data embedded in the clip.

Obtained via `clip.as_IBlackmagicRawClipPDAFData()`.

| Method | Returns |
|---|---|
| `GetSampleImageWidthInPixels()` | `(HRESULT, int)` |
| `GetSampleImageHeightInPixels()` | `(HRESULT, int)` |
| `GetSampleImageBytesPerPixel()` | `(HRESULT, int)` |
| `GetSampleSize()` | `(HRESULT, int)` |
| `GetSampleCount()` | `(HRESULT, int)` |
| `GetSampleImages(sampleIndex)` | `(HRESULT, numpy.ndarray, numpy.ndarray)` — pair of uint8 images |

### `IBlackmagicRawFrameMultiVideo`

Identifies which video track a frame belongs to (for multi-track clips).

Obtained via `frame.as_IBlackmagicRawFrameMultiVideo()`.

| Method | Returns |
|---|---|
| `GetVideoTrackIndex()` | `(HRESULT, int)` |

### `IBlackmagicRawReadJobHints`

Hints to the reader for a specific read job (e.g. request a reduced resolution decode).

Obtained via `job.as_IBlackmagicRawReadJobHints()` before submitting the job.

| Method | Returns |
|---|---|
| `SetReaderResolutionScale(readerResolutionScale)` | `HRESULT` |

### `IBlackmagicRawClipMultiVideo`

Access to individual video tracks in a multi-track clip.

Obtained via `clip.as_IBlackmagicRawClipMultiVideo()`.

| Method | Returns |
|---|---|
| `GetVideoTrackCount()` | `(HRESULT, int)` |
| `GetVideoFrameCount(videoTrackIndex)` | `(HRESULT, int)` |
| `GetVideoTrackSource(videoTrackIndex)` | `(HRESULT, int)` |
| `CreateJobReadFrame(videoTrackIndex, frameIndex)` | `(HRESULT, IBlackmagicRawJob)` |
| `GetBitStreamSizeBytes(videoTrackIndex, frameIndex)` | `(HRESULT, int)` |
| `CreateJobReadFrameEx(videoTrackIndex, frameIndex, bitStream, bitStreamSizeBytes)` | `(HRESULT, IBlackmagicRawJob)` |

### `IBlackmagicRawClipImmersiveVideo`

Immersive (VR/360°) video support — per-eye job creation and metadata.

Obtained via `clip.as_IBlackmagicRawClipImmersiveVideo()`.

| Method | Returns |
|---|---|
| `CreateJobImmersiveReadFrame(videoTrack, frameIndex)` | `(HRESULT, IBlackmagicRawJob)` |
| `GetImmersiveBitStreamSizeBytes(videoTrack, frameIndex)` | `(HRESULT, int)` |
| `CreateJobImmersiveReadFrameEx(videoTrack, frameIndex, bitStream, bitStreamSizeBytes)` | `(HRESULT, IBlackmagicRawJob)` |
| `GetDistanceBetweenLenses()` | `(HRESULT, int)` |
| `GetComfortDisparityAdjustment()` | `(HRESULT, int)` |
| `GetHorizontalFieldOfView()` | `(HRESULT, int)` |
| `GetImmersiveAttribute(attribute)` | `(HRESULT, Variant)` |

---

## New Methods on Existing Interfaces

### `IBlackmagicRaw`

| Method | Returns | Notes |
|---|---|---|
| `OpenClipWithGeometry(fileName, geometry)` | `(HRESULT, IBlackmagicRawClip)` | Opens a clip with geometry pre-applied. Inserted in vtable between `OpenClip` and `SetCallback`. |

### `IBlackmagicRawFactory`

| Method | Returns |
|---|---|
| `CreateClipGeometry()` | `(HRESULT, IBlackmagicRawClipGeometry)` |

### `IBlackmagicRawConfiguration`

| Method | Returns |
|---|---|
| `GetVersion()` | `(HRESULT, str)` — SDK version string, e.g. `"5.1"` |
| `GetCameraSupportVersion()` | `(HRESULT, str)` — camera support library version |

### `IBlackmagicRawConfigurationEx`

| Method | Returns |
|---|---|
| `GetSizeLimit()` | `(HRESULT, BlackmagicRawSizeLimit, int, int)` — mode, width, height |
| `SetSizeLimit(sizeLimit, sizeLimitWidth, sizeLimitHeight)` | `HRESULT` |

### `IBlackmagicRawPipelineDevice`

| Method | Returns | Notes |
|---|---|---|
| `GetSupportedResourceFormats()` | `(HRESULT, list[int])` | Two-call pattern: first call with `nullptr` to get count, second call fills the list. |
| `GetMaximumTextureSize()` | `(HRESULT, int, int)` | Max texture width and height. |

### `IBlackmagicRawClipProcessingAttributes`

These methods were moved here from the deleted `IBlackmagicRawConstants` (see [Breaking Changes](#breaking-changes)). They operate implicitly on the clip's own camera type.

| Method | Returns |
|---|---|
| `GetClipAttributeRange(attribute)` | `(HRESULT, Variant, Variant, bool)` — min, max, isReadOnly |
| `GetClipAttributeList(attribute)` | `(HRESULT, list[Variant], int, bool)` — values, count, isReadOnly |
| `GetISOList()` | `(HRESULT, list[int], int, bool)` — ISO values, count, isReadOnly |

### `IBlackmagicRawFrameProcessingAttributes`

New frame-level counterparts (no equivalent existed in SDK 2.1).

| Method | Returns |
|---|---|
| `GetFrameAttributeRange(attribute)` | `(HRESULT, Variant, Variant, bool)` |
| `GetFrameAttributeList(attribute)` | `(HRESULT, list[Variant], int, bool)` |
| `GetISOList()` | `(HRESULT, list[int], int, bool)` |

### `IBlackmagicRawPost3DLUT`

| Method | Returns |
|---|---|
| `WriteCubeFile(fileName)` | `HRESULT` — exports the LUT to a `.cube` file |

### `IBlackmagicRawFrame`

| Method | Returns | Notes |
|---|---|---|
| `GetSensorRate()` | `(HRESULT, float)` | Sensor frame rate for this specific frame. Inserted in vtable before `CreateJobDecodeAndProcessFrame`. |

### `IBlackmagicRawClip`

| Method | Returns |
|---|---|
| `CloneWithGeometry(geometry)` | `(HRESULT, IBlackmagicRawClip)` |

### `IBlackmagicRawClipResolutions`

| Method | Returns | Notes |
|---|---|---|
| `GetRecordedResolution(resolutionIndex)` | `(HRESULT, int, int)` — width, height | New in SDK 5.1 |
| `GetClosestResolutionForScale(scale)` | `(HRESULT, int, int)` — width, height | New in SDK 5.1 |

---

## Changed Method Signatures

| Interface | Method | SDK 2.1 signature | SDK 5.1 signature |
|---|---|---|---|
| `IBlackmagicRawClipResolutions` | `GetClosestScaleForResolution` | `(width, height, requestUpsideDown: bool)` | `(width, height)` |

---

## Updated Enum Values

### `_BlackmagicRawResourceFormat` — 5 new values

These were added in SDK 5.1 enum order (matters for vtable correctness):

| C++ constant | Python `PixelFormat` alias |
|---|---|
| `blackmagicRawResourceFormatRGBAF32` | `PixelFormat.RGBA_F32_Packed` |
| `blackmagicRawResourceFormatRGBF16` | `PixelFormat.RGB_F16_Packed` |
| `blackmagicRawResourceFormatRGBAF16` | `PixelFormat.RGBA_F16_Packed` |
| `blackmagicRawResourceFormatBGRAF16` | `PixelFormat.BGRA_F16_Packed` |
| `blackmagicRawResourceFormatRGBF16Planar` | `PixelFormat.RGB_F16_Planar` |

### `_BlackmagicRawResolutionScale` — 4 values removed

The four `UpsideDown` variants were removed from the SDK 5.1 enum:

- `blackmagicRawResolutionScaleFullUpsideDown`
- `blackmagicRawResolutionScaleHalfUpsideDown`
- `blackmagicRawResolutionScaleQuarterUpsideDown`
- `blackmagicRawResolutionScaleEighthUpsideDown`

### `_BlackmagicRawVariantType` — 1 new value

| C++ constant | Description |
|---|---|
| `blackmagicRawVariantTypeFloat64` | 64-bit double stored in `Variant.dblVal` |

The `Variant.to_py()` method and `VariantCreateFloat64()` helper were updated accordingly.

---

## New Image Format Support

`IBlackmagicRawProcessedImage.to_py()` gained five new numpy conversion cases:

| `PixelFormat` | numpy dtype | numpy shape |
|---|---|---|
| `RGBA_F32_Packed` | `float32` | `(H, W, 4)` |
| `RGB_F16_Packed` | `uint16` | `(H, W, 3)` |
| `RGBA_F16_Packed` | `uint16` | `(H, W, 4)` |
| `BGRA_F16_Packed` | `uint16` | `(H, W, 4)` |
| `RGB_F16_Planar` | `uint16` | `(3, H, W)` |

**Note on F16 formats:** The raw bit pattern is returned as `uint16`. To get actual half-precision float values, cast after the call:

```python
image_u16 = processed_image.to_py()    # dtype=uint16
image_f16 = image_u16.view(np.float16)  # reinterpret bits as float16
```

---

## Python `constants.py` Changes

### `PixelFormat` enum — 5 new members

```python
RGBA_F32_Packed = _pybraw.blackmagicRawResourceFormatRGBAF32
RGB_F16_Packed  = _pybraw.blackmagicRawResourceFormatRGBF16
RGBA_F16_Packed = _pybraw.blackmagicRawResourceFormatRGBAF16
BGRA_F16_Packed = _pybraw.blackmagicRawResourceFormatBGRAF16
RGB_F16_Planar  = _pybraw.blackmagicRawResourceFormatRGBF16Planar
```

The `data_type()` method assertion was updated to accept `'F16'`:

```python
# Before:
assert parts[1] in {'U8', 'U16', 'F32'}

# After:
assert parts[1] in {'U8', 'U16', 'F32', 'F16'}
```

### `ResolutionScale` enum — 4 members removed

```python
# Removed (no longer exist in SDK 5.1):
Full_Flipped    = _pybraw.blackmagicRawResolutionScaleFullUpsideDown
Half_Flipped    = _pybraw.blackmagicRawResolutionScaleHalfUpsideDown
Quarter_Flipped = _pybraw.blackmagicRawResolutionScaleQuarterUpsideDown
Eighth_Flipped  = _pybraw.blackmagicRawResolutionScaleEighthUpsideDown
```

The `is_flipped()` method was also removed. The `factor()` method was simplified (no longer needs to strip a `_Flipped` suffix):

```python
# Before:
def factor(self):
    parts = self.name.split('_')
    lookup = {'Full': 1, 'Half': 2, 'Quarter': 4, 'Eighth': 8}
    assert parts[0] in lookup
    return lookup[parts[0]]

# After:
def factor(self):
    lookup = {'Full': 1, 'Half': 2, 'Quarter': 4, 'Eighth': 8}
    assert self.name in lookup
    return lookup[self.name]
```

---

## Build Configuration

### `setup.py`

```python
# Version bump
version='5.1.0'   # was '2.1.0'

# New library search paths
library_dirs=['BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI'],
runtime_library_dirs=['$ORIGIN/../BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI'],
```

`$ORIGIN` is an ELF rpath token meaning "the directory containing the `.so` being loaded." This lets the extension find `libBlackmagicRawAPI.so` relative to its own location at runtime, without requiring `LD_LIBRARY_PATH` to be set — provided the installed package preserves the relative directory structure.

---

## Test Changes

### `tests/pybraw_ext/conftest.py`

Removed the `constants` fixture, which used `codec.as_IBlackmagicRawConstants()`. That method no longer exists.

### `tests/pybraw_ext/test_IBlackmagicRawConstants.py`

Completely rewritten. The old tests called methods on `IBlackmagicRawConstants` with a camera-type string argument. The new tests query the same information via `IBlackmagicRawClipProcessingAttributes` and `IBlackmagicRawFrameProcessingAttributes`, which require an open clip and (for frame attributes) a decoded frame. All tests are automatically skipped when the sample `.braw` file is not present.

New test fixtures defined within the file:
- `clip_attrs` — queries `IBlackmagicRawClipProcessingAttributes` from the test clip
- `frame_attrs` — reads frame 0 and queries `IBlackmagicRawFrameProcessingAttributes`

### `tests/pybraw_ext/test_IBlackmagicRawClipResolutions.py`

`test_GetClosestScaleForResolution` was updated to remove the `flipped` boolean parameter and the `Full_Flipped` parametrize case — both removed in SDK 5.1.

### `tests/test_constants.py`

`TestResolutionScale.test_factor` was updated to test `Eighth` instead of `Eighth_Flipped`.

### `tests/pybraw_ext/test_IBlackmagicRawPipelineDevice.py`

`test_GetIndex` previously asserted `device_index == 0`. In SDK 5.1 the CPU pipeline device may be assigned a higher index when other pipeline devices (e.g. GPU) are present. The assertion was changed to:

```python
assert isinstance(device_index, int) and device_index >= 0
```

---

## Build and Runtime Instructions

### Prerequisites

```bash
# System packages
sudo apt-get install build-essential python3-dev

# Python environment (uv)
uv venv
source .venv/bin/activate
uv pip install setuptools pybind11 numpy pillow
```

### Build

```bash
source .venv/bin/activate
uv pip install --no-build-isolation -e .
```

### Runtime

The extension needs `libBlackmagicRawAPI.so` to be visible at runtime. Either set `LD_LIBRARY_PATH`:

```bash
export LD_LIBRARY_PATH=/path/to/pybraw/BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI
```

Or install the `.so` system-wide (which allows the `$ORIGIN` rpath to take over for installed packages):

```bash
sudo cp BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI/libBlackmagicRawAPI.so /usr/local/lib/
sudo ldconfig
```

### Smoke test

```bash
source .venv/bin/activate
LD_LIBRARY_PATH=BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI \
python -c "
from pybraw import _pybraw
factory = _pybraw.CreateBlackmagicRawFactoryInstance()
assert factory is not None
codec = factory.CreateCodec()[1]
config = codec.as_IBlackmagicRawConfiguration()[1]
print('SDK version:', config.GetVersion()[1])
print('SizeLimit enum:', list(_pybraw._BlackmagicRawSizeLimit))
print('OK')
"
```

### Run tests

```bash
source .venv/bin/activate
uv pip install pytest pytest-lazyfixture
LD_LIBRARY_PATH=BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI \
python -m pytest tests/ --ignore=tests/test_torch.py -v
```

Tests that require a sample `.braw` file are automatically skipped when none is present. Place the `.braw` file directly at `tests/data/Filmplusgear-skiers-Samnaun-2019-dci-Q5.braw` — it must be a **file**, not a directory (the ZIP download creates a nested folder; move the file up one level).

---

## Validation Results

All validation was performed on Linux (Ubuntu 24, kernel 6.17.0) with SDK 5.1 runtime, CPU-only pipeline.

### Test Suite: 85/85 passed

```
$ python -m pytest tests/ --ignore=tests/test_torch.py -v
======================== 85 passed in 0.36s ========================
```

Tests exercised with the sample clip `Filmplusgear-skiers-Samnaun-2019-dci-Q5.braw` (491 MB, BMPCC 4K, 4096x2160 DCI, 24fps):

- Clip open, metadata read (width, height, frame rate, frame count, timecode, camera type)
- Clip processing attributes (get/set/clone, attribute range, attribute list, ISO list)
- Frame processing attributes (attribute range, attribute list, ISO list)
- Frame read, decode, and process pipeline (RGBA U8, RGB U16, RGB U16 Planar)
- Resolution queries (count, resolution at index, closest scale for resolution)
- Audio queries (format, bit depth, channel count, sample rate, sample count, samples)
- Sidecar file detection
- Job user data (set, get, pop)
- 3D LUT access
- Pipeline device queries (index, name, interop, pipeline name, OpenGL helper)
- Tone curve (get, evaluate)
- SafeArray and Variant round-trips
- Resource manager subclass proxy

### Frame Extraction: Working

```bash
$ python examples/extract_frame.py \
    --input tests/data/Filmplusgear-skiers-Samnaun-2019-dci-Q5.braw \
    --frame 0 --output /tmp/frame0.png
```

- Output: 4096x2160 RGB PNG (6.6 MB)
- Visual inspection: correct image content (skiers at Samnaun gondola station), proper exposure and colour, no corruption or artifacts

### Clip Metadata Verification

```python
from pybraw import _pybraw, verify
factory = _pybraw.CreateBlackmagicRawFactoryInstance()
codec = verify(factory.CreateCodec())
clip = verify(codec.OpenClip('tests/data/Filmplusgear-skiers-Samnaun-2019-dci-Q5.braw'))
print('Width:', verify(clip.GetWidth()))       # 4096
print('Height:', verify(clip.GetHeight()))      # 2160
print('Frames:', verify(clip.GetFrameCount()))  # 720
print('FPS:', verify(clip.GetFrameRate()))       # 24.0
print('Camera:', verify(clip.GetCameraType()))   # Blackmagic Pocket Cinema Camera 4K
```

### New SDK 5.1 APIs Verified

```python
# SDK version
config = verify(codec.as_IBlackmagicRawConfiguration())
print(verify(config.GetVersion()))              # "5.1"

# New enums accessible
print(list(_pybraw._BlackmagicRawSizeLimit))    # [None, Scale, Crop]
print(list(_pybraw._BlackmagicRawRotation))     # [FromMetadata, Disabled, ...]

# Clip attribute range (moved from IBlackmagicRawConstants)
clip_attrs = verify(clip.as_IBlackmagicRawClipProcessingAttributes())
r, vmin, vmax, ro = clip_attrs.GetClipAttributeRange(
    _pybraw.blackmagicRawClipProcessingAttributeToneCurveWhiteLevel)
# vmin=0.0, vmax=2.0, ro=False

# Frame attribute range (new in SDK 5.1)
# Requires frame decode first — verified in test_GetFrameAttributeRange
```

### Note on DaVinci Resolve Comparison

DaVinci Resolve is **not** a good pixel-level reference for validating pybraw output. Resolve applies its own internal colour pipeline (tone mapping, colour management, display transform) on top of the raw decode. The pybraw decode produces the raw debayered output with the clip's embedded processing attributes applied — this matches the SDK's own sample applications, not Resolve's viewer.

For pixel-exact validation, compare against Blackmagic's own CLI tools or the SDK sample code output.
