cmake_minimum_required(VERSION 3.18)
project(cpp_risk_engine LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Standalone unit tests (run with: ctest --output-on-failure)
enable_testing()
add_executable(test_risk_engine tests/test_risk_engine.cpp src/risk_engine.cpp)
target_include_directories(test_risk_engine PRIVATE include)
add_test(NAME risk_engine COMMAND test_risk_engine)

# Python module
find_package(pybind11 CONFIG REQUIRED)
pybind11_add_module(cpp_risk
    src/risk_engine.cpp
    bindings/main_bindings.cpp
)
target_include_directories(cpp_risk PRIVATE include)
