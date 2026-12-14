#----------------------------------------------------------------
# Generated CMake target import file for configuration "Release".
#----------------------------------------------------------------

# Commands may need to know the format version.
set(CMAKE_IMPORT_FILE_VERSION 1)

# Import target "Jolt::Jolt" for configuration "Release"
set_property(TARGET Jolt::Jolt APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(Jolt::Jolt PROPERTIES
  IMPORTED_IMPLIB_RELEASE "${_IMPORT_PREFIX}/lib/ProphecyJolt_5_6_Development.lib"
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/bin/ProphecyJolt_5_6_Development.dll"
  )

list(APPEND _cmake_import_check_targets Jolt::Jolt )
list(APPEND _cmake_import_check_files_for_Jolt::Jolt "${_IMPORT_PREFIX}/lib/ProphecyJolt_5_6_Development.lib" "${_IMPORT_PREFIX}/bin/ProphecyJolt_5_6_Development.dll" )

# Commands beyond this point should not need to know the version.
set(CMAKE_IMPORT_FILE_VERSION)
