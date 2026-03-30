# CLAUDE.md — Adapt pybraw to Blackmagic RAW SDK 5.1

## Project Overview

Fork and update the archived Python library [pybraw](https://github.com/anibali/pybraw) (Python bindings for the Blackmagic RAW SDK) from SDK 2.1 to SDK 5.1. The library provides pybind11-based C++ bindings that wrap Blackmagic's COM-style C++ interfaces into Python. The goal is CPU-only batch frame extraction from `.braw` video files for a facial dataset processing pipeline.

**Target platform:** Linux (Ubuntu 24 on Proxmox VM), CPU-only decoding (no GPU).

## Repository Structure

```
pybraw/
├── ext/pybraw_ext.cpp              # THE MAIN FILE — 1,977 lines of pybind11 C++ bindings
├── vendor/linux/include/
│   ├── BlackmagicRawAPI.h          # SDK 2.1 header (712 lines) — MUST BE REPLACED with SDK 5.1
│   ├── BlackmagicRawAPIDispatch.cpp
│   └── LinuxCOM.h                  # Linux COM shim (unchanged between versions)
├── src/pybraw/
│   ├── __init__.py
│   ├── constants.py                # Python enum constants
│   ├── logger.py
│   ├── task_manager.py             # High-level async task management
│   └── torch/                      # PyTorch integration (optional, lower priority)
├── examples/
│   ├── extract_frame.py            # Simple frame extraction — KEY REFERENCE
│   ├── extract_audio.py
│   ├── manual_flow_cpu.py          # Manual CPU decode flow — KEY REFERENCE
│   ├── manual_flow_gpu.py          # GPU flow (not needed for our use case)
│   └── read_cropped_torch.py
├── setup.py                        # Build config: links against libBlackmagicRawAPI.so
├── environment.yml
└── pyproject.toml
```

## How the Bindings Work

The binding architecture is mechanical and pattern-based:

1. **`ext/pybraw_ext.cpp`** wraps each COM interface class using pybind11's `py::class_<>`.
2. Each SDK method becomes a `.def()` call. Output parameters (pointers) are returned as Python tuples `(HRESULT, value)`.
3. Two "trampoline" classes (`BlackmagicRawCallback`, `BlackmagicRawResourceManager`) enable Python subclassing of callback/resource interfaces via `py::get_override`.
4. The `DEF_QUERY_INTERFACE` macro generates `as_XXX()` methods for COM `QueryInterface` calls.
5. At runtime, it links dynamically against `libBlackmagicRawAPI.so` from the installed SDK.

### Binding Pattern Example

For an interface like:
```cpp
class IBlackmagicRawClip : public IUnknown {
    virtual HRESULT GetWidth(uint32_t* width) = 0;
    virtual HRESULT GetFrameCount(uint64_t* frameCount) = 0;
};
```

The binding looks like:
```cpp
py::class_<IBlackmagicRawClip, IUnknown, std::unique_ptr<IBlackmagicRawClip, Releaser>>(m, "IBlackmagicRawClip")
    .def("GetWidth", [](IBlackmagicRawClip& self) {
        uint32_t width;
        HRESULT result = self.GetWidth(&width);
        return std::make_tuple(result, width);
    })
    .def("GetFrameCount", [](IBlackmagicRawClip& self) {
        uint64_t frameCount;
        HRESULT result = self.GetFrameCount(&frameCount);
        return std::make_tuple(result, frameCount);
    })
    DEF_QUERY_INTERFACE(IBlackmagicRawClip, IBlackmagicRawClipEx)
    // ... more query interfaces
;
```

**Follow this exact pattern for ALL new methods and interfaces.**

## What Changed: SDK 2.1 → SDK 5.1

This is a **vtable-breaking change**. The header MUST match the runtime `.so` library. You cannot mix versions.

### Step 1: Replace the SDK Header

Replace `vendor/linux/include/BlackmagicRawAPI.h` with the one from SDK 5.1.

Download SDK 5.1 for Linux from: https://www.blackmagicdesign.com/developer/products/braw/sdk-and-software

After installing, the header is typically at:
```
/usr/lib/blackmagic/BlackmagicRawAPI/include/BlackmagicRawAPI.h
```
or inside the downloaded SDK package under `Linux/include/`.

Also replace `BlackmagicRawAPIDispatch.cpp` if updated. `LinuxCOM.h` likely unchanged — verify and replace if needed.

### Step 2: New Interfaces to Bind (~8 new classes)

Add `py::class_<>` blocks and `IID` entries for these new interfaces. They are all additive and follow the same pattern as existing interfaces:

| New Interface | Purpose | Priority |
|---|---|---|
| `IBlackmagicRawClipGeometry` | Anamorphic ratio, rotation, flip | Low (not needed for facial dataset) |
| `IBlackmagicRawReadJobHints` | Reader resolution scale hints | Medium |
| `IBlackmagicRawClipAccelerometerMotion` | Camera motion sensor data | Low |
| `IBlackmagicRawClipGyroscopeMotion` | Camera gyroscope data | Low |
| `IBlackmagicRawClipPDAFData` | Phase detection autofocus data | Low |
| `IBlackmagicRawFrameMultiVideo` | Multi-video track frame info | Low |
| `IBlackmagicRawClipMultiVideo` | Multi-video track clip info | Low |
| `IBlackmagicRawClipImmersiveVideo` | Immersive/VR video support | Low |

For each new interface:
1. Add a `BMD_CONST REFIID IID_XXX` declaration (copy from the new header).
2. Add a `py::class_<XXX, IUnknown, std::unique_ptr<XXX, Releaser>>` block.
3. Bind all methods following the existing pattern.
4. Add `DEF_QUERY_INTERFACE` entries on related parent interfaces (e.g., `IBlackmagicRawClip` should get `DEF_QUERY_INTERFACE` for `IBlackmagicRawClipMultiVideo`, `IBlackmagicRawClipImmersiveVideo`).

### Step 3: New Methods on Existing Interfaces (~12 new methods)

Add `.def()` calls to existing `py::class_<>` blocks:

| Interface | New Method | Signature Notes |
|---|---|---|
| `IBlackmagicRaw` | `OpenClipWithGeometry` | Takes filename + IBlackmagicRawClipGeometry, returns clip |
| `IBlackmagicRawFactory` | `CreateClipGeometry` | Returns IBlackmagicRawClipGeometry |
| `IBlackmagicRawConfiguration` | `GetVersion` | Returns const char* |
| `IBlackmagicRawConfiguration` | `GetCameraSupportVersion` | Returns const char* |
| `IBlackmagicRawConfigurationEx` | `GetSizeLimit` | Returns BlackmagicRawSizeLimit enum |
| `IBlackmagicRawConfigurationEx` | `SetSizeLimit` | Takes BlackmagicRawSizeLimit enum |
| `IBlackmagicRawPipelineDevice` | `GetSupportedResourceFormats` | Returns array of formats |
| `IBlackmagicRawPipelineDevice` | `GetMaximumTextureSize` | Returns uint32_t |
| `IBlackmagicRawClipProcessingAttributes` | `GetClipAttributeRange` | Moved from IBlackmagicRawConstants |
| `IBlackmagicRawClipProcessingAttributes` | `GetClipAttributeList` | Moved from IBlackmagicRawConstants |
| `IBlackmagicRawClipProcessingAttributes` | `GetISOList` | Moved from IBlackmagicRawConstants |
| `IBlackmagicRawFrameProcessingAttributes` | `GetFrameAttributeRange` | New |
| `IBlackmagicRawFrameProcessingAttributes` | `GetFrameAttributeList` | New |
| `IBlackmagicRawFrameProcessingAttributes` | `GetISOList` | New |
| `IBlackmagicRawPost3DLUT` | `WriteCubeFile` | Takes filename string |
| `IBlackmagicRawFrame` | `GetSensorRate` | Returns float |
| `IBlackmagicRawClip` | `CloneWithGeometry` | Takes geometry, returns clip |
| `IBlackmagicRawClipResolutions` | `GetRecordedResolution` | Returns width, height |

**IMPORTANT:** Check the new header carefully — some existing interfaces may have new methods appended. Since these are virtual method tables, the ORDER of methods matters. The new methods must be bound in the same order they appear in the header's class definition.

### Step 4: New Enums (~6)

Add `py::enum_<>` blocks for:

| Enum | Values |
|---|---|
| `BlackmagicRawImmersiveAttribute` | Check header for values |
| `BlackmagicRawAnamorphicRatio` | Check header for values |
| `BlackmagicRawRotation` | Check header for values |
| `BlackmagicRawFlip` | Check header for values |
| `BlackmagicRawSizeLimit` | Check header for values |
| `BlackmagicRawImmersiveVideoTrack` | Check header for values |

Follow the existing enum pattern:
```cpp
py::enum_<_BlackmagicRawSizeLimit>(m, "_BlackmagicRawSizeLimit")
    .value("blackmagicRawSizeLimitNone", blackmagicRawSizeLimitNone)
    // ... all values
;
```

### Step 5: Update Python Constants

Update `src/pybraw/constants.py` to export any new enum values that users might need. Check the existing file's pattern — it re-exports selected constants from `_pybraw`.

### Step 6: Update `DEF_QUERY_INTERFACE` Calls

Existing interfaces that can now be queried for new sub-interfaces need additional `DEF_QUERY_INTERFACE` entries. Specifically:

- `IBlackmagicRawClip` → add `DEF_QUERY_INTERFACE` for `IBlackmagicRawClipMultiVideo`, `IBlackmagicRawClipImmersiveVideo`
- `IBlackmagicRawFrame` → add `DEF_QUERY_INTERFACE` for `IBlackmagicRawFrameMultiVideo`
- `IBlackmagicRawJob` → add `DEF_QUERY_INTERFACE` for `IBlackmagicRawReadJobHints`

Check the SDK 5.1 documentation PDF for the full QueryInterface graph:
https://documents.blackmagicdesign.com/DeveloperManuals/BlackmagicRAW-SDK.pdf

### Step 7: IBlackmagicRawCallback — Verify Unchanged

The `IBlackmagicRawCallback` interface and its trampoline class `BlackmagicRawCallback` in pybraw_ext.cpp should be **unchanged** between SDK 2.1 and 5.1. The same 8 virtual methods exist. **Verify this against the new header**, and only modify if Blackmagic added new callback methods.

### Step 8: Build Configuration

Update `setup.py`:
- Change `version` from `'2.1.0'` to `'5.1.0'`
- The `include_dirs` and `libraries` should remain the same
- Ensure `libBlackmagicRawAPI.so` from SDK 5.1 is in the library path

## Testing

### Test BRAW File

The original pybraw test expects a file at `tests/data/Filmplusgear-skiers-Samnaun-2019-dci-Q5.braw`.

Download a test file from filmplusgear (the Q5 4K DCI file, ~500MB):
https://filmplusgear.com/blackmagic-raw-braw-testfile-for-download/

Alternative smaller test files from Blackmagic directly:
- BMPCC 6K Documentary: `https://downloads.blackmagicdesign.com/videos/products/blackmagicpocketcinemacamera/workflow/raw/documentary/98270bd/BMPCC6K-Documentary-BRAW.zip`
- BMPCC 6K Indie Film: `https://downloads.blackmagicdesign.com/videos/products/blackmagicpocketcinemacamera/workflow/raw/indie-film/fed86dd0/BMPCC6K-Indie-Film-BRAW.zip`

### Validation Steps

1. **Build test:**
   ```bash
   conda env create -f environment.yml
   conda activate pybraw
   # Copy libBlackmagicRawAPI.so from SDK 5.1 install to $CONDA_PREFIX/lib/
   pip install --no-build-isolation -U .
   ```

2. **Import test:**
   ```python
   from pybraw import _pybraw
   factory = _pybraw.CreateBlackmagicRawFactoryInstance()
   print(factory)  # Should not be None
   ```

3. **Frame extraction test:**
   ```bash
   python examples/extract_frame.py --input tests/data/test.braw --frame 0 --output test_output.png
   ```

4. **Run existing tests:**
   ```bash
   pytest tests/
   ```

5. **Verify new interfaces are accessible:**
   ```python
   from pybraw import _pybraw
   # Check new enum exists
   print(_pybraw._BlackmagicRawSizeLimit)
   # Check new method exists on Configuration
   factory = _pybraw.CreateBlackmagicRawFactoryInstance()
   codec = factory.CreateCodec()
   # result, config = codec[1].as_IBlackmagicRawConfiguration() ...
   ```

## Build Dependencies

```bash
# System packages (Ubuntu 24)
sudo apt-get install build-essential python3-dev

# Conda environment
conda install -c conda-forge pybind11 numpy pillow

# SDK 5.1 shared library
# After installing Blackmagic RAW SDK 5.1 for Linux:
sudo cp /path/to/sdk/libBlackmagicRawAPI.so "$CONDA_PREFIX/lib/"
```

## Constraints & Notes

- **CPU-only:** We do NOT need GPU pipeline support (no CUDA/Metal/OpenCL). The CPU pipeline is the default when no GPU is configured. All GPU-related bindings should still be compiled (they're just wrappers), but we won't test them.
- **Linux-only:** This fork targets Linux. The `LinuxCOM.h` shim handles COM emulation. No Windows support needed.
- **No new trampoline classes needed:** The `BlackmagicRawCallback` and `BlackmagicRawResourceManager` trampolines should work as-is since those interfaces are unchanged.
- **Mechanical changes only:** Every change follows the existing patterns in the codebase. No new architecture or design patterns needed.
- **Order matters:** pybind11 class definitions must appear BEFORE any class that references them. If a new method returns a pointer to a new interface type, that interface's `py::class_<>` must be defined first.
- **Read the new header carefully:** The SDK 5.1 header is the source of truth. The tables above are based on the SDK documentation PDF, but the header may have additional changes. Diff the old and new headers systematically.

## Workflow Suggestion

1. First, diff the old header (`vendor/linux/include/BlackmagicRawAPI.h`) against the new SDK 5.1 header to get the exact list of changes.
2. Add new enums (they have no dependencies).
3. Add new interface class bindings (in dependency order).
4. Add new methods to existing interfaces.
5. Add new `DEF_QUERY_INTERFACE` entries.
6. Update `constants.py`.
7. Build and test.

## End Goal

After this adaptation, the following Python script should work with SDK 5.1:

```python
"""Extract all frames at 1fps from a BRAW file and save as JPEGs."""
import sys
from PIL import Image
from pybraw import _pybraw, verify

class FrameCallback(_pybraw.BlackmagicRawCallback):
    def __init__(self):
        super().__init__()
        self.processed_image = None

    def ReadComplete(self, job, result, frame):
        frame.SetResourceFormat(_pybraw.blackmagicRawResourceFormatRGBAU8)
        process_job = verify(frame.CreateJobDecodeAndProcessFrame())
        verify(process_job.Submit())
        process_job.Release()

    def ProcessComplete(self, job, result, processed_image):
        self.processed_image = processed_image

factory = _pybraw.CreateBlackmagicRawFactoryInstance()
codec = verify(factory.CreateCodec())
callback = FrameCallback()
verify(codec.SetCallback(callback))

clip = verify(codec.OpenClip(sys.argv[1]))
frame_count = verify(clip.GetFrameCount())
frame_rate = verify(clip.GetFrameRate())
width = verify(clip.GetWidth())
height = verify(clip.GetHeight())

print(f"Clip: {frame_count} frames, {frame_rate}fps, {width}x{height}")

# Extract 1 frame per second
step = max(1, int(frame_rate))
for i in range(0, frame_count, step):
    read_job = verify(clip.CreateJobReadFrame(i))
    verify(read_job.Submit())
    read_job.Release()
    verify(codec.FlushJobs())

    np_image = callback.processed_image.to_py()
    pil_image = Image.fromarray(np_image[..., :3])
    pil_image.save(f"frame_{i:06d}.jpg", quality=95)
    del callback.processed_image
    callback.processed_image = None

print(f"Extracted {frame_count // step} frames.")
```
