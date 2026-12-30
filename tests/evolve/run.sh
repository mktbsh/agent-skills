#!/bin/sh
# Every evolve test, each in its own process, six at a time.
cd "$(dirname "$0")" || exit 1
{
  sed -n 's/^    def \(test_[a-z0-9_]*\).*/test_render.RenderTest.\1/p' test_render.py
  sed -n 's/^    def \(test_[a-z0-9_]*\).*/test_history.HistoryTest.\1/p' test_history.py
} | xargs -P 6 -n 4 python3 -B -m unittest
