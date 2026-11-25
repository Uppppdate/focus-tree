"""Original high-resolution botanical illustrations for Focus Tree.

The trees are drawn as narrow branching silhouettes with individual oval leaves
and visible fruit, rather than overlapping circular canopy blobs.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw


SPECIES = {"oak", "pine", "spruce", "apple", "pear", "cherry"}


def render_tree_stage(
    width: int,
    height: int,
    stage: str,
    *,
    species: str = "oak",
    golden: bool = False,
    fruit_count: int = 0,
    scale: int = 4,
) -> Image.Image:
    """Render a transparent, anti-aliased tree illustration at the requested size."""
    width, height = max(1, int(width)), max(1, int(height))
    scale = max(2, int(scale))
    species = species if species in SPECIES else "oak"
    stage = stage if stage in {"sprout", "young", "mature"} else "sprout"

    image = Image.new(
        "RGBA", (width * scale, height * scale), (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(image)

    def point(x: float, y: float) -> tuple[int, int]:
        return round(x * scale), round(y * scale)

    def line(
        points: list[tuple[float, float]],
        color: str,
        thickness: float,
    ) -> None:
        coords = [point(x, y) for x, y in points]
        stroke = max(1, round(thickness * scale))
        draw.line(coords, fill=color, width=stroke, joint="curve")
        radius = stroke / 2
        for x, y in (coords[0], coords[-1]):
            draw.ellipse(
                (round(x-radius), round(y-radius),
                 round(x+radius), round(y+radius)),
                fill=color,
            )

    def ellipse(
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        color: str,
        outline: str | None = None,
        thickness: float = 0.8,
    ) -> None:
        box = (
            round((cx-rx) * scale), round((cy-ry) * scale),
            round((cx+rx) * scale), round((cy+ry) * scale),
        )
        draw.ellipse(
            box,
            fill=color,
            outline=outline,
            width=max(1, round(thickness * scale)) if outline else 1,
        )

    def polygon(points: list[tuple[float, float]], color: str) -> None:
        draw.polygon([point(x, y) for x, y in points], fill=color)

    def leaf(
        x: float,
        y: float,
        angle: float,
        length: float,
        leaf_width: float,
        color: str,
        vein: str,
    ) -> None:
        """Draw a pointed, gently oval leaf with a fine central vein."""
        radians = math.radians(angle)
        dx, dy = math.cos(radians), math.sin(radians)
        px, py = -dy, dx
        tip_x, tip_y = x + dx * length, y + dy * length
        points = [
            (x, y),
            (x + dx*length*.27 + px*leaf_width*.36,
             y + dy*length*.27 + py*leaf_width*.36),
            (x + dx*length*.51 + px*leaf_width*.49,
             y + dy*length*.51 + py*leaf_width*.49),
            (x + dx*length*.76 + px*leaf_width*.34,
             y + dy*length*.76 + py*leaf_width*.34),
            (tip_x, tip_y),
            (x + dx*length*.76 - px*leaf_width*.34,
             y + dy*length*.76 - py*leaf_width*.34),
            (x + dx*length*.51 - px*leaf_width*.49,
             y + dy*length*.51 - py*leaf_width*.49),
            (x + dx*length*.27 - px*leaf_width*.36,
             y + dy*length*.27 - py*leaf_width*.36),
        ]
        polygon(points, color)
        line([(x, y), (tip_x, tip_y)], vein, 0.48)

    def fruit(
        x: float,
        y: float,
        radius: float,
        color: str,
        *,
        pear_shape: bool = False,
        cap: bool = False,
    ) -> None:
        if pear_shape:
            polygon([
                (x, y-radius*1.55),
                (x+radius*.52, y-radius*.55),
                (x+radius*.68, y+radius*.46),
                (x+radius*.34, y+radius*1.12),
                (x-radius*.34, y+radius*1.12),
                (x-radius*.68, y+radius*.46),
                (x-radius*.52, y-radius*.55),
            ], color)
        else:
            ellipse(x, y, radius, radius*1.04, color)
        line(
            [(x, y-radius*.78), (x+radius*.13, y-radius*1.35)],
            "#6F7750", 0.75,
        )
        if cap:
            ellipse(x, y-radius*.78, radius*.72, radius*.28, "#9A7952")
        ellipse(
            x-radius*.28, y-radius*.30,
            max(.7, radius*.20), max(.8, radius*.22),
            "#F7E8C7",
        )

    def soil(cx: float, ground: float) -> None:
        ellipse(cx, ground+2.6, width*.13, 2.8, "#E3EADF")
        ellipse(cx, ground+1.2, width*.17, 4.3, "#C9AE89", "#B3926E", .65)
        line(
            [(cx-width*.14, ground), (cx+width*.14, ground)],
            "#B18E68", .9,
        )
        line(
            [(cx-width*.10, ground-1.2), (cx-width*.06, ground-2.7)],
            "#E8D7B9", .7,
        )
        for side in (-1, 1):
            sx = cx + side*width*.14
            line([(sx, ground), (sx+side*2.0, ground-4.1)],
                 "#7D9C72", .9)
            line([(sx+side*.5, ground-.3), (sx+side*3.5, ground-2.5)],
                 "#91AA80", .7)

    cx = width * .5
    ground = height * .835
    soil(cx, ground)

    if stage == "sprout":
        stem_top = ground - height*.34
        line([(cx, ground), (cx+.3, stem_top)], "#658B5F", 2.5)
        leaf(cx, ground-height*.18, -143, height*.13, height*.055,
             "#6F9A69", "#C6D9B8")
        leaf(cx+.2, ground-height*.24, -36, height*.15, height*.06,
             "#82A978", "#D5E2C5")
        leaf(cx, ground-height*.26, -91, height*.11, height*.048,
             "#719B69", "#C8DBB8")
        ellipse(cx+.3, stem_top, 1.6, 1.6, "#91B67D")
    elif species in {"pine", "spruce"}:
        _draw_conifer(
            line=line,
            ellipse=ellipse,
            fruit=fruit,
            cx=cx,
            ground=ground,
            width=width,
            height=height,
            species=species,
            stage=stage,
            fruit_count=max(0, int(fruit_count)),
        )
    else:
        _draw_broadleaf(
            line=line,
            leaf=leaf,
            fruit=fruit,
            polygon=polygon,
            ellipse=ellipse,
            cx=cx,
            ground=ground,
            width=width,
            height=height,
            species=species,
            stage=stage,
            fruit_count=max(0, int(fruit_count)),
        )

    if golden:
        gold = Image.new("RGBA", image.size, (213, 169, 73, 0))
        gold.putalpha(image.getchannel("A"))
        image = Image.blend(image, gold, 0.50)

    return image.resize((width, height), Image.Resampling.LANCZOS)


def _draw_conifer(
    *,
    line,
    ellipse,
    fruit,
    cx: float,
    ground: float,
    width: int,
    height: int,
    species: str,
    stage: str,
    fruit_count: int,
) -> None:
    young = stage == "young"
    top = ground - height*(.59 if young else .70)
    crown_height = ground-top
    trunk = 3.6 if young else 5.0
    line([(cx, ground), (cx+.2, top)], "#88684B", trunk)

    tiers = 5 if young else (7 if species == "pine" else 9)
    widest = width*(.205 if species == "spruce" else .235)
    if young:
        widest *= .77

    for index in range(tiers):
        t = index/(tiers-1)
        y = top + crown_height*(.20 + t*.71)
        span = widest*(.17 + t*.83)
        if species == "spruce":
            span *= .90
        branch_y = y + crown_height*.045
        for side in (-1, 1):
            outer = cx + side*span
            mid = cx + side*span*.56
            line(
                [(cx, y), (mid, y+crown_height*.035), (outer, branch_y)],
                "#6F8E62" if index % 2 else "#5D8058",
                1.25 if young else 1.65,
            )
            # Distinct short needles grow upward and downward from each arm.
            for needle_index in range(7):
                fraction = .18 + needle_index*.105
                nx = cx + side*span*fraction
                ny = y + crown_height*.035*fraction
                needle_length = (2.1 if species == "spruce" else 2.8)
                line(
                    [(nx, ny), (nx-side*needle_length*.28,
                                ny-needle_length)],
                    "#B5C99A" if needle_index % 2 else "#90AC7E",
                    .72,
                )
                line(
                    [(nx, ny), (nx+side*needle_length*.35,
                                ny+needle_length*.68)],
                    "#77986D", .62,
                )
        if species == "pine" and index in (2, 4, 6):
            cone_x = cx + (1 if index % 2 else -1)*span*.68
            fruit(cone_x, y+crown_height*.06, 2.4, "#96714C", cap=True)

    if not young and fruit_count > 0:
        cone_positions = [
            (-.62, .44), (.56, .58), (-.38, .72), (.30, .80),
            (.08, .38), (-.12, .62), (.68, .69), (-.72, .77),
        ]
        for x_ratio, y_ratio in cone_positions[:min(fruit_count, len(cone_positions))]:
            cone_x = cx + widest*x_ratio
            cone_y = top + crown_height*y_ratio
            fruit(cone_x, cone_y, height*.032, "#A87547", cap=True)


def _draw_broadleaf(
    *,
    line,
    leaf,
    fruit,
    polygon,
    ellipse,
    cx: float,
    ground: float,
    width: int,
    height: int,
    species: str,
    stage: str,
    fruit_count: int,
) -> None:
    young = stage == "young"
    tree_height = height*(.49 if young else .68)
    top = ground-tree_height
    spread = width*(.185 if species == "pear" else .225)
    if species == "cherry":
        spread *= .91
    if young:
        spread *= .72
        tree_height *= .91
        top = ground-tree_height

    trunk_color = "#8B684A"
    trunk_width = 4.5 if young else 6.2
    polygon([
        (cx-trunk_width*.45, ground),
        (cx-trunk_width*.27, top+tree_height*.30),
        (cx-1.1, top+tree_height*.09),
        (cx+.8, top),
        (cx+trunk_width*.52, ground),
    ], trunk_color)
    line(
        [(cx, top+tree_height*.27), (cx-spread*.64, top+tree_height*.08)],
        trunk_color, 2.7 if young else 3.6,
    )
    line(
        [(cx+.2, top+tree_height*.35), (cx+spread*.72, top+tree_height*.10)],
        trunk_color, 2.5 if young else 3.4,
    )
    line(
        [(cx, top+tree_height*.48), (cx-spread, top+tree_height*.31)],
        "#987350", 2.0,
    )
    line(
        [(cx+.3, top+tree_height*.50), (cx+spread*.96, top+tree_height*.34)],
        "#987350", 2.0,
    )

    # Thin twig structure, visible between separate leaves.
    branches = [
        (-.86, .30, -.62, .16), (-.58, .18, -.28, .08),
        (-.28, .08, -.07, .025), (.0, .02, .22, .10),
        (.26, .10, .55, .17), (.60, .19, .89, .31),
        (-.70, .37, -.43, .23), (-.40, .26, -.12, .18),
        (.08, .19, .38, .25), (.45, .25, .76, .40),
    ]
    for x1, y1, x2, y2 in branches:
        line(
            [(cx+spread*x1, top+tree_height*y1),
             (cx+spread*x2, top+tree_height*y2)],
            "#95704F", .9,
        )

    leaf_colors = {
        "oak": ("#5F8759", "#71996A", "#83A978", "#A4BF8B"),
        "apple": ("#547F52", "#6C965F", "#7EA56C", "#A9C58D"),
        "pear": ("#688C55", "#7E9F61", "#93AE70", "#B7C98A"),
        "cherry": ("#426D4D", "#55835A", "#6D9865", "#90B17B"),
    }[species]
    vein = "#C5D8AE" if species != "cherry" else "#B0CBA0"

    # A narrow, layered crown of individual leaves — never circular blobs.
    leaf_layout = [
        (-.05, .02, -105), (-.28, .09, -152), (.24, .08, -30),
        (-.66, .18, -150), (-.47, .15, -120), (-.23, .18, -157),
        (.12, .16, -25), (.42, .17, -55), (.70, .23, -34),
        (-.88, .31, -164), (-.62, .29, -140), (-.38, .31, -155),
        (-.12, .29, -125), (.15, .28, -49), (.39, .31, -36),
        (.64, .34, -22), (.88, .39, -18),
        (-.71, .43, -148), (-.48, .42, -134), (-.25, .45, -160),
        (.02, .42, -72), (.28, .43, -40), (.52, .46, -25),
        (.74, .48, -18),
    ]
    if young:
        leaf_layout = leaf_layout[::2]
    length = height*(.073 if young else .088)
    leaf_width = height*(.034 if young else .039)
    for index, (xr, yr, angle) in enumerate(leaf_layout):
        palette = leaf_colors[(index*3 + index//4) % len(leaf_colors)]
        leaf(
            cx+spread*xr,
            top+tree_height*yr,
            angle,
            length*(.92 + (index % 3)*.08),
            leaf_width,
            palette,
            vein,
        )

    # Several leaves point upward to define a tapered top rather than a sphere.
    for index, (xr, yr, angle) in enumerate([
        (-.34, .12, -112), (-.14, .09, -96), (.08, .08, -76),
        (.31, .13, -48), (-.18, .34, -112), (.18, .36, -72),
    ]):
        if young and index % 2:
            continue
        leaf(
            cx+spread*xr, top+tree_height*yr,
            angle, length*.88, leaf_width*.90,
            leaf_colors[(index+1) % len(leaf_colors)], vein,
        )

    if not young and fruit_count > 0:
        if species == "oak":
            acorn_positions = [
                (-.56,.28), (-.18,.42), (.31,.32), (.67,.45),
                (-.38,.52), (.12,.52), (.82,.30), (-.78,.40),
            ]
            for xr, yr in acorn_positions[:min(fruit_count, len(acorn_positions))]:
                x, y = cx+spread*xr, top+tree_height*yr+height*.055
                fruit(x, y, height*.035, "#A97843", cap=True)
        elif species == "apple":
            fruit_positions = [
                (-.63,.27), (-.27,.38), (.10,.25), (.49,.33),
                (.74,.44), (-.05,.50), (-.78,.42), (.30,.50),
            ]
            for xr, yr in fruit_positions[:min(fruit_count, len(fruit_positions))]:
                x, y = cx+spread*xr, top+tree_height*yr+height*.045
                fruit(x, y, height*.040, "#C94F49")
        elif species == "pear":
            fruit_positions = [
                (-.53,.27), (-.12,.36), (.31,.26), (.65,.42),
                (-.73,.45), (.05,.51), (.80,.33),
            ]
            for xr, yr in fruit_positions[:min(fruit_count, len(fruit_positions))]:
                x, y = cx+spread*xr, top+tree_height*yr+height*.048
                fruit(x, y, height*.035, "#D5B953", pear_shape=True)
        elif species == "cherry":
            berry_positions = [
                (-.56,.29), (-.19,.39), (.24,.27), (.59,.40),
                (-.72,.46), (.04,.50), (.78,.31), (-.34,.52),
                (.42,.51), (-.02,.20), (.68,.22), (-.86,.32),
                (.18,.40),
            ]
            for xr, yr in berry_positions[:min(fruit_count, len(berry_positions))]:
                x, y = cx+spread*xr, top+tree_height*yr+height*.03
                fruit(x, y+height*.025, height*.033, "#A92F45")

The trees are drawn as narrow branching silhouettes with individual oval leaves
and visible fruit, rather than overlapping circular canopy blobs.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw


SPECIES = {"oak", "pine", "spruce", "apple", "pear", "cherry"}


def render_tree_stage(
    width: int,
    height: int,
    stage: str,
    *,
    species: str = "oak",
    golden: bool = False,
    fruit_count: int = 0,
    scale: int = 4,
) -> Image.Image:
    """Render a transparent, anti-aliased tree illustration at the requested size."""
    width, height = max(1, int(width)), max(1, int(height))
    scale = max(2, int(scale))
    species = species if species in SPECIES else "oak"
    stage = stage if stage in {"sprout", "young", "mature"} else "sprout"

    image = Image.new(
        "RGBA", (width * scale, height * scale), (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(image)

    def point(x: float, y: float) -> tuple[int, int]:
        return round(x * scale), round(y * scale)

    def line(
        points: list[tuple[float, float]],
        color: str,
        thickness: float,
    ) -> None:
        coords = [point(x, y) for x, y in points]
        stroke = max(1, round(thickness * scale))
        draw.line(coords, fill=color, width=stroke, joint="curve")
        radius = stroke / 2
        for x, y in (coords[0], coords[-1]):
            draw.ellipse(
                (round(x-radius), round(y-radius),
                 round(x+radius), round(y+radius)),
                fill=color,
            )

    def ellipse(
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        color: str,
        outline: str | None = None,
        thickness: float = 0.8,
    ) -> None:
        box = (
            round((cx-rx) * scale), round((cy-ry) * scale),
            round((cx+rx) * scale), round((cy+ry) * scale),
        )
        draw.ellipse(
            box,
            fill=color,
            outline=outline,
            width=max(1, round(thickness * scale)) if outline else 1,
        )

    def polygon(points: list[tuple[float, float]], color: str) -> None:
        draw.polygon([point(x, y) for x, y in points], fill=color)

    def leaf(
        x: float,
        y: float,
        angle: float,
        length: float,
        leaf_width: float,
        color: str,
        vein: str,
    ) -> None:
        """Draw a pointed, gently oval leaf with a fine central vein."""
        radians = math.radians(angle)
        dx, dy = math.cos(radians), math.sin(radians)
        px, py = -dy, dx
        tip_x, tip_y = x + dx * length, y + dy * length
        points = [
            (x, y),
            (x + dx*length*.27 + px*leaf_width*.36,
             y + dy*length*.27 + py*leaf_width*.36),
            (x + dx*length*.51 + px*leaf_width*.49,
             y + dy*length*.51 + py*leaf_width*.49),
            (x + dx*length*.76 + px*leaf_width*.34,
             y + dy*length*.76 + py*leaf_width*.34),
            (tip_x, tip_y),
            (x + dx*length*.76 - px*leaf_width*.34,
             y + dy*length*.76 - py*leaf_width*.34),
            (x + dx*length*.51 - px*leaf_width*.49,
             y + dy*length*.51 - py*leaf_width*.49),
            (x + dx*length*.27 - px*leaf_width*.36,
             y + dy*length*.27 - py*leaf_width*.36),
        ]
        polygon(points, color)
        line([(x, y), (tip_x, tip_y)], vein, 0.48)

    def fruit(
        x: float,
        y: float,
        radius: float,
        color: str,
        *,
        pear_shape: bool = False,
        cap: bool = False,
    ) -> None:
        if pear_shape:
            polygon([
                (x, y-radius*1.55),
                (x+radius*.52, y-radius*.55),
                (x+radius*.68, y+radius*.46),
                (x+radius*.34, y+radius*1.12),
                (x-radius*.34, y+radius*1.12),
                (x-radius*.68, y+radius*.46),
                (x-radius*.52, y-radius*.55),
            ], color)
        else:
            ellipse(x, y, radius, radius*1.04, color)
        line(
            [(x, y-radius*.78), (x+radius*.13, y-radius*1.35)],
            "#6F7750", 0.75,
        )
        if cap:
            ellipse(x, y-radius*.78, radius*.72, radius*.28, "#9A7952")
        ellipse(
            x-radius*.28, y-radius*.30,
            max(.7, radius*.20), max(.8, radius*.22),
            "#F7E8C7",
        )

    def soil(cx: float, ground: float) -> None:
        ellipse(cx, ground+2.6, width*.13, 2.8, "#E3EADF")
        ellipse(cx, ground+1.2, width*.17, 4.3, "#C9AE89", "#B3926E", .65)
        line(
            [(cx-width*.14, ground), (cx+width*.14, ground)],
            "#B18E68", .9,
        )
        line(
            [(cx-width*.10, ground-1.2), (cx-width*.06, ground-2.7)],
            "#E8D7B9", .7,
        )
        for side in (-1, 1):
            sx = cx + side*width*.14
            line([(sx, ground), (sx+side*2.0, ground-4.1)],
                 "#7D9C72", .9)
            line([(sx+side*.5, ground-.3), (sx+side*3.5, ground-2.5)],
                 "#91AA80", .7)

    cx = width * .5
    ground = height * .835
    soil(cx, ground)

    if stage == "sprout":
        stem_top = ground - height*.34
        line([(cx, ground), (cx+.3, stem_top)], "#658B5F", 2.5)
        leaf(cx, ground-height*.18, -143, height*.13, height*.055,
             "#6F9A69", "#C6D9B8")
        leaf(cx+.2, ground-height*.24, -36, height*.15, height*.06,
             "#82A978", "#D5E2C5")
        leaf(cx, ground-height*.26, -91, height*.11, height*.048,
             "#719B69", "#C8DBB8")
        ellipse(cx+.3, stem_top, 1.6, 1.6, "#91B67D")
    elif species in {"pine", "spruce"}:
        _draw_conifer(
            line=line,
            ellipse=ellipse,
            fruit=fruit,
            cx=cx,
            ground=ground,
            width=width,
            height=height,
            species=species,
            stage=stage,
            fruit_count=max(0, int(fruit_count)),
        )
    else:
        _draw_broadleaf(
            line=line,
            leaf=leaf,
            fruit=fruit,
            polygon=polygon,
            ellipse=ellipse,
            cx=cx,
            ground=ground,
            width=width,
            height=height,
            species=species,
            stage=stage,
            fruit_count=max(0, int(fruit_count)),
        )

    if golden:
        gold = Image.new("RGBA", image.size, (213, 169, 73, 0))
        gold.putalpha(image.getchannel("A"))
        image = Image.blend(image, gold, 0.50)

    return image.resize((width, height), Image.Resampling.LANCZOS)


def _draw_conifer(
    *,
    line,
    ellipse,
    fruit,
    cx: float,
    ground: float,
    width: int,
    height: int,
    species: str,
    stage: str,
    fruit_count: int,
) -> None:
    young = stage == "young"
    top = ground - height*(.59 if young else .70)
    crown_height = ground-top
    trunk = 3.6 if young else 5.0
    line([(cx, ground), (cx+.2, top)], "#88684B", trunk)

    tiers = 5 if young else (7 if species == "pine" else 9)
    widest = width*(.205 if species == "spruce" else .235)
    if young:
        widest *= .77

    for index in range(tiers):
        t = index/(tiers-1)
        y = top + crown_height*(.20 + t*.71)
        span = widest*(.17 + t*.83)
        if species == "spruce":
            span *= .90
        branch_y = y + crown_height*.045
        for side in (-1, 1):
            outer = cx + side*span
            mid = cx + side*span*.56
            line(
                [(cx, y), (mid, y+crown_height*.035), (outer, branch_y)],
                "#6F8E62" if index % 2 else "#5D8058",
                1.25 if young else 1.65,
            )
            # Distinct short needles grow upward and downward from each arm.
            for needle_index in range(7):
                fraction = .18 + needle_index*.105
                nx = cx + side*span*fraction
                ny = y + crown_height*.035*fraction
                needle_length = (2.1 if species == "spruce" else 2.8)
                line(
                    [(nx, ny), (nx-side*needle_length*.28,
                                ny-needle_length)],
                    "#B5C99A" if needle_index % 2 else "#90AC7E",
                    .72,
                )
                line(
                    [(nx, ny), (nx+side*needle_length*.35,
                                ny+needle_length*.68)],
                    "#77986D", .62,
                )
        if species == "pine" and index in (2, 4, 6):
            cone_x = cx + (1 if index % 2 else -1)*span*.68
            fruit(cone_x, y+crown_height*.06, 2.4, "#96714C", cap=True)

    if not young and fruit_count > 0:
        cone_positions = [
            (-.62, .44), (.56, .58), (-.38, .72), (.30, .80),
            (.08, .38), (-.12, .62), (.68, .69), (-.72, .77),
        ]
        for x_ratio, y_ratio in cone_positions[:min(fruit_count, len(cone_positions))]:
            cone_x = cx + widest*x_ratio
            cone_y = top + crown_height*y_ratio
            fruit(cone_x, cone_y, height*.032, "#A87547", cap=True)


def _draw_broadleaf(
    *,
    line,
    leaf,
    fruit,
    polygon,
    ellipse,
    cx: float,
    ground: float,
    width: int,
    height: int,
    species: str,
    stage: str,
    fruit_count: int,
) -> None:
    young = stage == "young"
    tree_height = height*(.49 if young else .68)
    top = ground-tree_height
    spread = width*(.185 if species == "pear" else .225)
    if species == "cherry":
        spread *= .91
    if young:
        spread *= .72
        tree_height *= .91
        top = ground-tree_height

    trunk_color = "#8B684A"
    trunk_width = 4.5 if young else 6.2
    polygon([
        (cx-trunk_width*.45, ground),
        (cx-trunk_width*.27, top+tree_height*.30),
        (cx-1.1, top+tree_height*.09),
        (cx+.8, top),
        (cx+trunk_width*.52, ground),
    ], trunk_color)
    line(
        [(cx, top+tree_height*.27), (cx-spread*.64, top+tree_height*.08)],
        trunk_color, 2.7 if young else 3.6,
    )
    line(
        [(cx+.2, top+tree_height*.35), (cx+spread*.72, top+tree_height*.10)],
        trunk_color, 2.5 if young else 3.4,
    )
    line(
        [(cx, top+tree_height*.48), (cx-spread, top+tree_height*.31)],
        "#987350", 2.0,
    )
    line(
        [(cx+.3, top+tree_height*.50), (cx+spread*.96, top+tree_height*.34)],
        "#987350", 2.0,
    )

    # Thin twig structure, visible between separate leaves.
    branches = [
        (-.86, .30, -.62, .16), (-.58, .18, -.28, .08),
        (-.28, .08, -.07, .025), (.0, .02, .22, .10),
        (.26, .10, .55, .17), (.60, .19, .89, .31),
        (-.70, .37, -.43, .23), (-.40, .26, -.12, .18),
        (.08, .19, .38, .25), (.45, .25, .76, .40),
    ]
    for x1, y1, x2, y2 in branches:
        line(
            [(cx+spread*x1, top+tree_height*y1),
             (cx+spread*x2, top+tree_height*y2)],
            "#95704F", .9,
        )

    leaf_colors = {
        "oak": ("#5F8759", "#71996A", "#83A978", "#A4BF8B"),
        "apple": ("#547F52", "#6C965F", "#7EA56C", "#A9C58D"),
        "pear": ("#688C55", "#7E9F61", "#93AE70", "#B7C98A"),
        "cherry": ("#426D4D", "#55835A", "#6D9865", "#90B17B"),
    }[species]
    vein = "#C5D8AE" if species != "cherry" else "#B0CBA0"

    # A narrow, layered crown of individual leaves — never circular blobs.
    leaf_layout = [
        (-.05, .02, -105), (-.28, .09, -152), (.24, .08, -30),
        (-.66, .18, -150), (-.47, .15, -120), (-.23, .18, -157),
        (.12, .16, -25), (.42, .17, -55), (.70, .23, -34),
        (-.88, .31, -164), (-.62, .29, -140), (-.38, .31, -155),
        (-.12, .29, -125), (.15, .28, -49), (.39, .31, -36),
        (.64, .34, -22), (.88, .39, -18),
        (-.71, .43, -148), (-.48, .42, -134), (-.25, .45, -160),
        (.02, .42, -72), (.28, .43, -40), (.52, .46, -25),
        (.74, .48, -18),
    ]
    if young:
        leaf_layout = leaf_layout[::2]
    length = height*(.073 if young else .088)
    leaf_width = height*(.034 if young else .039)
    for index, (xr, yr, angle) in enumerate(leaf_layout):
        palette = leaf_colors[(index*3 + index//4) % len(leaf_colors)]
        leaf(
            cx+spread*xr,
            top+tree_height*yr,
            angle,
            length*(.92 + (index % 3)*.08),
            leaf_width,
            palette,
            vein,
        )

    # Several leaves point upward to define a tapered top rather than a sphere.
    for index, (xr, yr, angle) in enumerate([
        (-.34, .12, -112), (-.14, .09, -96), (.08, .08, -76),
        (.31, .13, -48), (-.18, .34, -112), (.18, .36, -72),
    ]):
        if young and index % 2:
            continue
        leaf(
            cx+spread*xr, top+tree_height*yr,
            angle, length*.88, leaf_width*.90,
            leaf_colors[(index+1) % len(leaf_colors)], vein,
        )

    if species == "oak":
        # Acorns are distinct, larger hanging fruits with visible caps.
        for xr, yr in [(-.56,.28),(-.18,.42),(.31,.32),(.67,.45)]:
            x, y = cx+spread*xr, top+tree_height*yr+height*.055
            fruit(x, y, height*.021, "#A97843", cap=True)
    elif species == "apple":
        for xr, yr in [(-.63,.27),(-.27,.38),(.10,.25),(.49,.33),(.74,.44),(-.05,.50)]:
            x, y = cx+spread*xr, top+tree_height*yr+height*.045
            fruit(x, y, height*.030, "#C94F49")
    elif species == "pear":
        for xr, yr in [(-.53,.27),(-.12,.36),(.31,.26),(.65,.42)]:
            x, y = cx+spread*xr, top+tree_height*yr+height*.048
            fruit(x, y, height*.025, "#D5B953", pear_shape=True)
    elif species == "cherry":
        clusters = [(-.56,.29),(-.19,.39),(.24,.27),(.59,.40)]
        for xr, yr in clusters:
            x, y = cx+spread*xr, top+tree_height*yr+height*.03
            line([(x, y-height*.02), (x+height*.018, y+height*.035)],
                 "#728957", .9)
            fruit(x, y+height*.055, height*.024, "#A92F45")
            fruit(x+height*.035, y+height*.075, height*.023, "#C13A50")
