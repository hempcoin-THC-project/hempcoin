#!/bin/sh
# Checks HempCoin's ML-DSA-44 and SLH-DSA-SHA2-128s code against the official NIST ACVP verification vectors
# (usnistgov/ACVP-Server, gen-val/json-files ML-DSA-sigVer-FIPS204 and SLH-DSA-sigVer-FIPS205; valid and invalid cases).
# Usage: test/thc/crypto_kat/run.sh [compiler]   (default cc). Prints PASS or FAIL; exit code 0 only on PASS.
# On Windows (mingw) or macOS the same code must give the same answers, or the chain would split.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); SRC="$HERE/../../../src/crypto"; CC=${1:-cc}; OUT=${KAT_BIN:-/tmp/thc_kat}
M="$SRC/mldsa44"; S="$SRC/slhdsa"
$CC -O2 ${KAT_CFLAGS:-} -I"$M" -I"$S" "$HERE/kat.c" "$M"/sign.c "$M"/packing.c "$M"/poly.c "$M"/polyvec.c "$M"/ntt.c "$M"/reduce.c "$M"/rounding.c "$M"/fips202.c "$M"/symmetric-shake.c "$S"/slh_dsa.c "$S"/slh_sha2.c "$S"/sha2_256.c "$S"/sha2_512.c -o "$OUT"
[ "${KAT_COMPILE_ONLY:-0}" = 1 ] && { echo "built $OUT"; exit 0; }
RUN=${KAT_RUN:-}
cut -d' ' -f1-5 "$HERE/vectors.txt" | $RUN "$OUT" | tr -d '\r' > /tmp/thc_kat_got.txt
cut -d' ' -f6 "$HERE/vectors.txt" > /tmp/thc_kat_want.txt
N=$(wc -l < /tmp/thc_kat_want.txt)
if cmp -s /tmp/thc_kat_got.txt /tmp/thc_kat_want.txt; then echo "PASS all $N NIST vectors"; else echo "FAIL: results differ from NIST"; diff /tmp/thc_kat_got.txt /tmp/thc_kat_want.txt | head; exit 1; fi
