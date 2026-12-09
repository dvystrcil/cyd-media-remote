// Host-side tests for src/saver.h (pure logic, no Arduino).
//   g++ -std=c++17 -Isrc test/test_saver.cpp -o /tmp/test_saver && /tmp/test_saver
#include <cassert>
#include <cstdio>
#include <cstring>
#include "saver.h"

static void bounces_off_every_edge() {
  saver::Bouncer b{0, 0, 1, 1};
  bool hitRight = false, hitBottom = false, hitLeft = false, hitTop = false;
  for (int i = 0; i < 5000; i++) {
    int ox = b.dx, oy = b.dy;
    b.step(100, 40, 320, 240);
    assert(b.x >= 0 && b.x + 100 <= 320);
    assert(b.y >= 0 && b.y + 40 <= 240);
    if (ox > 0 && b.dx < 0) hitRight = true;
    if (ox < 0 && b.dx > 0) hitLeft = true;
    if (oy > 0 && b.dy < 0) hitBottom = true;
    if (oy < 0 && b.dy > 0) hitTop = true;
  }
  assert(hitRight && hitBottom && hitLeft && hitTop);
}

static void step_reports_a_bounce() {
  saver::Bouncer b{219, 50, 1, 1};  // one step from the right edge for w=100
  assert(!b.step(100, 40, 320, 240));  // reaches x=220, the edge
  assert(b.step(100, 40, 320, 240));   // would pass it: turns around
  assert(b.dx == -1 && b.x == 219);
}

static void clamps_when_the_box_grows() {
  saver::Bouncer b{300, 230, 1, 1};  // "9:59" -> "10:00" makes the box wider
  b.step(120, 40, 320, 240);
  assert(b.x + 120 <= 320 && b.y + 40 <= 240);
}

static void formats_12_hour_time() {
  char buf[12];
  saver::formatClock(0, buf, sizeof buf);  // 1970-01-01 00:00 local
  assert(strcmp(buf, "12:00 AM") == 0);
  saver::formatClock(13 * 3600 + 7 * 60 + 59, buf, sizeof buf);
  assert(strcmp(buf, "1:07 PM") == 0);
  saver::formatClock(86400 * 20000 + 12 * 3600 + 30 * 60, buf, sizeof buf);
  assert(strcmp(buf, "12:30 PM") == 0);
  saver::formatClock(-1, buf, sizeof buf);  // no time from the host yet
  assert(strcmp(buf, "--:--") == 0);
}

int main() {
  bounces_off_every_edge();
  step_reports_a_bounce();
  clamps_when_the_box_grows();
  formats_12_hour_time();
  puts("saver tests: ok");
}
