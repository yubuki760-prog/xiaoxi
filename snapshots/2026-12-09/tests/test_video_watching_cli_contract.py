"""视频观后感 CLI 的数量与等待时间参数边界。"""
from __future__ import annotations

import pytest

from xiaoxi_video_watching import build_arg_parser


@pytest.mark.parametrize("argv", [
    ["--max-items", "0"],
    ["--max-items", "-3"],
    ["--seconds-per-point", "0"],
    ["--seconds-per-point", "-1"],
])
def test_non_positive_limits_are_rejected(argv):
    with pytest.raises(SystemExit) as exc:
        build_arg_parser().parse_args(argv)
    assert exc.value.code == 2


def test_positive_limits_are_accepted():
    args = build_arg_parser().parse_args(["--max-items", "3", "--seconds-per-point", "5"])
    assert args.max_items == 3
    assert args.seconds_per_point == 5
