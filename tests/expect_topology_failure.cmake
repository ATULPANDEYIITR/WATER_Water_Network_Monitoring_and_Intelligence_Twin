if(NOT DEFINED PROGRAM OR NOT DEFINED NODES OR NOT DEFINED PIPES OR NOT DEFINED EXPECTED_EXIT)
    message(FATAL_ERROR "PROGRAM, NODES, PIPES, and EXPECTED_EXIT are required")
endif()

execute_process(
    COMMAND "${PROGRAM}" "${NODES}" "${PIPES}"
    RESULT_VARIABLE actual_exit
    OUTPUT_VARIABLE stdout
    ERROR_VARIABLE stderr
)
if(NOT actual_exit EQUAL EXPECTED_EXIT)
    message(FATAL_ERROR "Expected exit ${EXPECTED_EXIT}, got ${actual_exit}\\nstdout:\\n${stdout}\\nstderr:\\n${stderr}")
endif()
if(NOT stdout MATCHES "WARNING")
    message(FATAL_ERROR "Expected a WARNING result, got:\\n${stdout}")
endif()
