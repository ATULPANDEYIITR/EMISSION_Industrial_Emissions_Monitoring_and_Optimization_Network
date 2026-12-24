cmake_minimum_required(VERSION 3.20)

project(EMISSION VERSION 1.0.0 LANGUAGES CXX)

include(CTest)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(emission_engine cpp/src/engine.cpp)
target_include_directories(emission_engine PUBLIC cpp/include)
target_compile_options(emission_engine PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang>:-Wall;-Wextra;-Wpedantic;-Wconversion>
)

add_executable(emission-calculator main.cpp)
target_link_libraries(emission-calculator PRIVATE emission_engine)

if(BUILD_TESTING)
    add_executable(emission-engine-tests cpp/tests/test_engine.cpp)
    target_link_libraries(emission-engine-tests PRIVATE emission_engine)
    add_test(NAME emission-engine-tests COMMAND emission-engine-tests)
endif()
