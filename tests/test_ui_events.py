from focus_tree.app import unpack_touchpad_scroll_deltas


def _pack_deltas(delta_x: int, delta_y: int) -> int:
    return ((delta_x & 0xFFFF) << 16) | (delta_y & 0xFFFF)


def test_unpack_touchpad_scroll_deltas_reads_horizontal_and_vertical_values() -> None:
    assert unpack_touchpad_scroll_deltas(_pack_deltas(12, 34)) == (12, 34)


def test_unpack_touchpad_scroll_deltas_restores_negative_signed_values() -> None:
    assert unpack_touchpad_scroll_deltas(_pack_deltas(-120, -7)) == (-120, -7)


def test_unpack_touchpad_scroll_deltas_handles_signed_limits() -> None:
    assert unpack_touchpad_scroll_deltas(_pack_deltas(-32768, 32767)) == (
        -32768,
        32767,
    )
