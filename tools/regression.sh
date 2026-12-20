#!/bin/bash
# SansScript Regression Tests
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
SANS="python3 $ROOT/bootstrap/sans.py"
PASS=0
FAIL=0

check() {
    local name="$1" file="$2" expected="$3"
    actual=$($SANS "$ROOT/$file" 2>&1) || true
    if [ "$actual" = "$expected" ]; then
        echo "  PASS: $name"
        PASS=$((PASS + 1))
    else
        echo "  FAIL: $name"
        echo "    Expected: $(echo "$expected" | head -3)"
        echo "    Got:      $(echo "$actual" | head -3)"
        FAIL=$((FAIL + 1))
    fi
}

check_cmd() {
    local name="$1" cmd="$2"
    if eval "$cmd" >/tmp/sans_regression_cmd.out 2>/tmp/sans_regression_cmd.err; then
        echo "  PASS: $name"
        PASS=$((PASS + 1))
    else
        echo "  FAIL: $name"
        echo "    Command: $cmd"
        echo "    stderr:  $(head -n 3 /tmp/sans_regression_cmd.err)"
        FAIL=$((FAIL + 1))
    fi
}

echo "=== SansScript Regression Tests ==="

check "Hello World" "examples/namaste.sans" "नमस्ते संसार!"
check "Factorial(10)" "examples/kramaguNitam.sans" "3628800"
check "Fibonacci(0..19)" "examples/fibonacci.sans" "$(printf '%s\n' 0 1 1 2 3 5 8 13 21 34 55 89 144 233 377 610 987 1597 2584 4181)"
check "FizzBuzz first line" "examples/fizzbuzz.sans" "$($SANS "$ROOT/examples/fizzbuzz.sans")"
check "String ops" "examples/string_ops.sans" "$(printf '%s\n' 'संस्कृतम्' 9 'संस्' 4 42 'नमस्ते संसार')"
check "List ops" "examples/list_ops.sans" "$(printf '%s\n' '[10, 20, 30]' 3 10 30 '[10, 99, 30]' '[10, 99, 30, 40]' 10 99 30 40)"

if [ -x "$ROOT/vm/sansvm" ]; then
    echo ""
    echo "=== Self-Hosting Checks ==="
    GEN1="/tmp/sans_compiler_gen1.sanb"
    GEN2="/tmp/sans_compiler_gen2.sanb"
    GEN3="/tmp/sans_compiler_gen3.sanb"
    OUT="/tmp/sans_selfhost_namaste.sanb"

    check_cmd "Bootstrap compiler builds compiler.sanb" "python3 $ROOT/bootstrap/sansc.py $ROOT/compiler/compiler.sans -o $GEN1"
    check_cmd "Gen1 compiler builds Gen2 compiler" "$ROOT/vm/sansvm $GEN1 $ROOT/compiler/compiler.sans $GEN2"
    check_cmd "Gen2 compiler builds namaste" "$ROOT/vm/sansvm $GEN2 $ROOT/examples/namaste.sans $OUT"

    actual=$("$ROOT/vm/sansvm" "$OUT" 2>&1) || true
    if [ "$actual" = "नमस्ते संसार!" ]; then
        echo "  PASS: Gen2 compiled namaste output"
        PASS=$((PASS + 1))
    else
        echo "  FAIL: Gen2 compiled namaste output"
        echo "    Expected: नमस्ते संसार!"
        echo "    Got:      $actual"
        FAIL=$((FAIL + 1))
    fi

    check_cmd "Gen2 compiler builds Gen3 compiler" "$ROOT/vm/sansvm $GEN2 $ROOT/compiler/compiler.sans $GEN3"
    check_cmd "Gen2 and Gen3 compiler bytecode is identical" "cmp -s $GEN2 $GEN3"

    echo ""
    echo "=== Interpreter / VM Parity ==="
    for src in "$ROOT"/examples/*.sans; do
        base="$(basename "$src" .sans)"
        check_cmd "$base" "diff <($SANS $src 2>&1) <(python3 $ROOT/bootstrap/sansc.py $src -o /tmp/sans_parity_$base.sanb >/dev/null && $ROOT/vm/sansvm /tmp/sans_parity_$base.sanb 2>&1)"
    done
fi

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ] || exit 1
