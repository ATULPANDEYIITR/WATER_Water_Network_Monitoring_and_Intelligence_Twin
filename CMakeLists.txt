cmake_minimum_required(VERSION 3.20)
project(WATER_Water_Network_Monitoring_and_Intelligence_Twin VERSION 1.0.0 LANGUAGES CXX)

add_executable(water_topology_check main.cpp)
target_compile_features(water_topology_check PRIVATE cxx_std_17)
if(MSVC)
    target_compile_options(water_topology_check PRIVATE /W4 /permissive-)
else()
    target_compile_options(water_topology_check PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
endif()

enable_testing()
add_test(
    NAME sample_topology_is_connected
    COMMAND water_topology_check
        ${CMAKE_SOURCE_DIR}/data/topology_nodes.csv
        ${CMAKE_SOURCE_DIR}/data/topology_pipes.csv
)
