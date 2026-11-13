"""Build script for the C++ risk engine: `python setup.py build_ext --inplace`."""
from setuptools import setup
from pybind11.setup_helpers import Pybind11Extension, build_ext

ext_modules = [
    Pybind11Extension(
        "cpp_risk",
        ["src/risk_engine.cpp", "bindings/main_bindings.cpp"],
        include_dirs=["include"],
        cxx_std=20,
    ),
]

setup(
    name="cpp_risk",
    version="0.2.0",
    description="High-performance C++20 portfolio risk engine",
    ext_modules=ext_modules,
    cmdclass={"build_ext": build_ext},
)
