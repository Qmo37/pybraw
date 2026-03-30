# PyBraw (SDK 5.1)

Python bindings for the Blackmagic RAW SDK, migrated to **SDK 5.1**. This is a fork of [anibali/pybraw](https://github.com/anibali/pybraw).

## Migration from SDK 2.1 to 5.1
The Blackmagic RAW SDK 5.1 introduces numerous breaking changes to the vtable structure and interfaces. This library has been fully upgraded to support SDK 5.1 CPU image frame extraction.
For a complete and detailed record of the migration, check out the [MIGRATION.md](MIGRATION.md) file, which covers:
- Interface structural changes
- New image format extraction bindings
- Changes in Python constants

## License
This project is licensed under the **MIT License**. For more details, see the [LICENSE](LICENSE) file. It permits forking, modification, and redistribution. 

## Setup

First, create a virtual environment with `uv` (conda is also fully supported, but `uv` is recommended here):

```shell
uv venv
source .venv/bin/activate
uv pip install setuptools pybind11 numpy pillow
```

Download the Blackmagic RAW 5.1 SDK for Linux from the official website and place the `libBlackmagicRawAPI.so` library in a known location (the build setup expects it to be in `BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI/` relative to the repository).

Install the pybraw package:

```shell
uv pip install --no-build-isolation -e .
```

## Low-level bindings

Low-level bindings are available in the `pybraw._pybraw` module. These bindings adhere to the original Blackmagic RAW SDK API closely. Please refer to [the official developer manual](https://documents.blackmagicdesign.com/DeveloperManuals/BlackmagicRAW-SDK.pdf) for more details.

Check out `examples/extract_frame.py` for a basic example showing how to read frames as PIL images, or `examples/manual_flow_cpu.py` for a more complex manual decoder flow example.

## Tests and Validation

This fork includes deeper validation tests to ensure exactness:
1. **Determinism Test:** guarantees that consecutive reads of the same frame yield identical bit patterns.
2. **Multi-Format Consistency Test:** decodes the frame in multiple pixel formats natively supported by the SDK (e.g., `RGBA_U8` and `RGB_U16`) to catch any endianness or stride miscalculations in the pipeline.

To run the test suite, you will need to download the sample BRAW file from [filmplusgear](https://filmplusgear.com/blackmagic-raw-braw-testfile-for-download/) and place it at `tests/data/Filmplusgear-skiers-Samnaun-2019-dci-Q5.braw`.

Run the tests using PyTest (ensure the shared library is in the library path):

```shell
uv pip install pytest pytest-lazyfixture
LD_LIBRARY_PATH=BlackmagicRAW_5.1/BlackmagicRAW/BlackmagicRawAPI python -m pytest tests --ignore=tests/test_torch.py -v
```

## PyTorch integration

*(Note: PyTorch integration remains from the original repo, but has not been specifically re-validated for SDK 5.1)*

The `pybraw.torch` module contains a simple interface for reading image frames directly into PyTorch tensors. Note that PyTorch is _not_ a hard dependency for this project.
