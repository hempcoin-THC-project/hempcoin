/* THC (Dec 29, 2026): Qt 6.7.3 calls __yield() on Apple Silicon without this header; the Xcode 26 compiler refuses that. */
#if defined(__APPLE__) && defined(__aarch64__)
#include <arm_acle.h>
#endif
