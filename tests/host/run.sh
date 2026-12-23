#!/bin/sh
# Build and run the host tests. With a private capture pack present, also
# check the encoder against it (local only).
set -e
here=$(cd "$(dirname "$0")" && pwd)
root="$here/../.."
build="$root/.build/host-tests"
mkdir -p "$build"
c++ -std=c++17 -O1 -Wall -Wextra -I"$root/components/proflame2" \
  "$here/test_frame.cpp" "$root/components/proflame2/proflame2_decode.cpp" -o "$build/test_frame"
c++ -std=c++17 -O1 -I"$root/components/proflame2" \
  "$root/components/proflame2/test/test_decode.cpp" "$root/components/proflame2/proflame2_decode.cpp" -o "$build/test_decode"
c++ -std=c++17 -O1 -Wall -Wextra "$here/test_thermostat_rules.cpp" -o "$build/test_thermostat_rules"
c++ -std=c++17 -O1 -Wall -Wextra "$here/test_address_list.cpp" -o "$build/test_address_list"
"$build/test_address_list"
"$build/test_thermostat_rules"
"$build/test_decode"
manifest="$root/private/captures/flipper/Proflame_Full/manifest.json"
secrets="$root/firmware/secrets.yaml"
if [ -f "$manifest" ] && [ -f "$secrets" ]; then
  python3 "$here/private_vectors.py" "$manifest" "$secrets" "$root/private/vectors.txt"
  "$build/test_frame" --vectors "$root/private/vectors.txt"
else
  "$build/test_frame"
fi
