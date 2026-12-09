#pragma once
// Screensaver logic with no Arduino dependency, so test/test_saver.cpp can run it on the PC.
#include <cstdint>
#include <cstdio>

namespace saver {

// A box that moves one step per frame and turns around at the screen edges.
struct Bouncer {
  int x, y, dx, dy;

  static bool axis(int &p, int &d, int size, int limit) {
    const int maxP = limit - size > 0 ? limit - size : 0;
    if (p > maxP) p = maxP;  // the box grew (e.g. "9:59" -> "10:00")
    if (p < 0) p = 0;
    const int n = p + d;
    if (n < 0 || n > maxP) {
      d = -d;
      p += d;
      if (p < 0) p = 0;
      if (p > maxP) p = maxP;
      return true;
    }
    p = n;
    return false;
  }

  // Moves the box (w x h) inside a screen (W x H). Returns true if it bounced off an edge.
  bool step(int w, int h, int W, int H) {
    const bool bx = axis(x, dx, w, W);
    const bool by = axis(y, dy, h, H);
    return bx || by;
  }
};

// Local wall-clock seconds (seconds since 1970-01-01 00:00 in local time) to "h:MM AM".
// A negative value means the host hasn't sent the time yet.
inline void formatClock(int64_t localSecs, char *buf, size_t n) {
  if (localSecs < 0) {
    snprintf(buf, n, "--:--");
    return;
  }
  const int daySecs = (int)(localSecs % 86400);
  const int h24 = daySecs / 3600, m = (daySecs / 60) % 60;
  const int h12 = h24 % 12 == 0 ? 12 : h24 % 12;
  snprintf(buf, n, "%d:%02d %s", h12, m, h24 < 12 ? "AM" : "PM");
}

}  // namespace saver
