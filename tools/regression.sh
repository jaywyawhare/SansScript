#!/usr/bin/env bash
set -u

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
sansc="$repo_root/sansc"
tmp_dir="$(mktemp -d /tmp/sans-reg.XXXXXX)"
failures=0

cleanup() {
  rm -rf "$tmp_dir"
}
trap cleanup EXIT

run_exit_test() {
  local name="$1"
  local expected="$2"
  local source="$3"
  local src="$tmp_dir/$name.san"
  local bin="$tmp_dir/$name.bin"

  cat > "$src" <<EOF
$source
EOF

  if ! "$sansc" "$src" -o "$bin" >/dev/null 2>"$tmp_dir/$name.compile.err"; then
    echo "[FAIL] $name: compile failed"
    sed -n '1,4p' "$tmp_dir/$name.compile.err"
    failures=$((failures + 1))
    return
  fi

  "$bin" >"$tmp_dir/$name.stdout" 2>"$tmp_dir/$name.stderr"
  local rc=$?
  if [[ "$rc" -ne "$expected" ]]; then
    echo "[FAIL] $name: expected exit $expected, got $rc"
    failures=$((failures + 1))
    return
  fi

  echo "[PASS] $name"
}

echo "Running SansScript regression tests..."

run_exit_test "basic_program" 0 "निर्गम(०)"
run_exit_test "nested_call_expr" 16 $'कार्यम् जोड़(अ, ब):\n    प्रतिददाति अ + ब\nनिर्गम(२ + जोड़(३, ४) * २)'
run_exit_test "function_loop" 4 $'कार्यम् क(अ):\n    न = अ\n    यावत् न < ४:\n        न = न + १\n    प्रतिददाति न\nनिर्गम(क(२))'
run_exit_test "standalone_call" 5 $'कार्यम् बढ़ा(अ):\n    प्रतिददाति अ + १\nअ = ४\nबढ़ा(अ)\nनिर्गम(अ + १)'
run_exit_test "logical_and_not" 11 $'अ = २\nयदि अ == २ च न (अ == ३):\n    निर्गम(११)\nअन्यथा:\n    निर्गम(९)'
run_exit_test "logical_or" 12 $'अ = २\nयदि अ == ५ वा अ == २:\n    निर्गम(१२)\nअन्यथा:\n    निर्गम(९)'
run_exit_test "print_numeric" 3 $'मुद्रय(१२३)\nनिर्गम(३)'

string_src="$tmp_dir/print_string.san"
cat > "$string_src" <<'EOF'
मुद्रय("नमस्ते")
निर्गम(३)
EOF
if ! "$sansc" "$string_src" -o "$tmp_dir/print_string.bin" >/dev/null 2>"$tmp_dir/print_string.compile.err"; then
  echo "[FAIL] print_string: compile failed"
  sed -n '1,4p' "$tmp_dir/print_string.compile.err"
  failures=$((failures + 1))
else
  "$tmp_dir/print_string.bin" >"$tmp_dir/print_string.stdout" 2>"$tmp_dir/print_string.stderr"
  rc=$?
  out="$(cat "$tmp_dir/print_string.stdout")"
  if [[ "$rc" -ne 3 ]]; then
    echo "[FAIL] print_string: expected exit 3, got $rc"
    failures=$((failures + 1))
  elif [[ "$out" != "नमस्ते" ]]; then
    echo "[FAIL] print_string: expected stdout नमस्ते, got: $out"
    failures=$((failures + 1))
  else
    echo "[PASS] print_string"
  fi
fi

ascii_src="$tmp_dir/ascii_fail.san"
cat > "$ascii_src" <<'EOF'
exit(1)
EOF
if "$sansc" "$ascii_src" -o "$tmp_dir/ascii_fail.bin" >/dev/null 2>"$tmp_dir/ascii_fail.err"; then
  echo "[FAIL] devanagari_guard: ASCII input unexpectedly compiled"
  failures=$((failures + 1))
else
  echo "[PASS] devanagari_guard"
fi

compile_err_src="$tmp_dir/compile_fail.san"
cat > "$compile_err_src" <<'EOF'
यदि १ == १
    निर्गम(१)
EOF
if "$sansc" "$compile_err_src" -o "$tmp_dir/compile_fail.bin" >/dev/null 2>"$tmp_dir/compile_fail.err"; then
  echo "[FAIL] diagnostic_line: invalid source unexpectedly compiled"
  failures=$((failures + 1))
else
  if rg -q "संकलक त्रुटि पंक्ति" "$tmp_dir/compile_fail.err" && rg -q "समर्थित:" "$tmp_dir/compile_fail.err"; then
    echo "[PASS] diagnostic_line"
  else
    echo "[FAIL] diagnostic_line: missing line-based or supported-forms diagnostic"
    failures=$((failures + 1))
  fi
fi

run_stdout_test() {
  local name="$1"
  local expected_out="$2"
  local expected_rc="$3"
  local source="$4"
  local src="$tmp_dir/$name.san"
  local bin="$tmp_dir/$name.bin"

  cat > "$src" <<EOF
$source
EOF

  if ! "$sansc" "$src" -o "$bin" >/dev/null 2>"$tmp_dir/$name.compile.err"; then
    echo "[FAIL] $name: compile failed"
    sed -n '1,4p' "$tmp_dir/$name.compile.err"
    failures=$((failures + 1))
    return
  fi

  "$bin" >"$tmp_dir/$name.stdout" 2>"$tmp_dir/$name.stderr"
  local rc=$?
  local out
  out="$(cat "$tmp_dir/$name.stdout")"
  if [[ "$rc" -ne "$expected_rc" ]]; then
    echo "[FAIL] $name: expected exit $expected_rc, got $rc"
    failures=$((failures + 1))
    return
  fi
  if [[ "$out" != "$expected_out" ]]; then
    echo "[FAIL] $name: expected stdout '$expected_out', got '$out'"
    failures=$((failures + 1))
    return
  fi

  echo "[PASS] $name"
}

# --- new feature tests ---

# पाठ्य (int-to-string)
run_stdout_test "int_to_str" $'42' 0 $'मुद्रय(पाठ्य(४२))\nनिर्गम(०)'

# string concatenation
run_stdout_test "str_concat" $'नमस्ते विश्व' 0 $'मुद्रय("नमस्ते " + "विश्व")\nनिर्गम(०)'

# string concat with int
run_stdout_test "str_concat_int" $'मान: 42' 0 $'मुद्रय("मान: " + पाठ्य(४२))\nनिर्गम(०)'

# list creation and append
run_stdout_test "list_ops" $'10\n20\n30' 0 $'सू = []\nयोजय(सू, १०)\nयोजय(सू, २०)\nयोजय(सू, ३०)\nमुद्रय(सू[०])\nमुद्रय(सू[१])\nमुद्रय(सू[२])\nनिर्गम(०)'

# list literal
run_stdout_test "list_literal" $'5\n10\n15' 0 $'सू = [५, १०, १५]\nमुद्रय(सू[०])\nमुद्रय(सू[१])\nमुद्रय(सू[२])\nनिर्गम(०)'

# list set
run_stdout_test "list_set" $'99' 0 $'सू = [१, २, ३]\nसू[१] = ९९\nमुद्रय(सू[१])\nनिर्गम(०)'

# string equality
run_stdout_test "str_eq" $'हाँ' 0 $'यदि "अ" == "अ":\n    मुद्रय("हाँ")\nअन्यथा:\n    मुद्रय("नहीं")\nनिर्गम(०)'

# string inequality
run_stdout_test "str_neq" $'हाँ' 0 $'यदि "अ" != "ब":\n    मुद्रय("हाँ")\nअन्यथा:\n    मुद्रय("नहीं")\nनिर्गम(०)'

# दीर्घता on string (Devanagari "अ" is 3 bytes in UTF-8)
run_stdout_test "str_len" $'3' 0 $'मुद्रय(पाठ्य(दीर्घता("अ")))\nनिर्गम(०)'

# charcode and fromcharcode
run_stdout_test "charcode" $'2309' 0 $'मुद्रय(पाठ्य(वर्णाङ्क("अ")))\nनिर्गम(०)'
run_stdout_test "fromcharcode" $'अ' 0 $'मुद्रय(अंकवर्ण(२३०९))\nनिर्गम(०)'

if [[ "$failures" -ne 0 ]]; then
  echo "Regression failed: $failures test(s)"
  exit 1
fi

echo "Regression passed"
