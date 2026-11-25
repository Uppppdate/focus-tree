"""Original procedural botanical illustrations used by Focus Tree."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw


def render_tree_stage(
    width: int,
    height: int,
    stage: str,
    *,
    species: str = "oak",
    golden: bool = False,
    scale: int = 4,
) -> Image.Image:
    """Draw an original botanical illustration for the selected tree species."""
    width, height = max(1, int(width)), max(1, int(height))
    species = species if species in {
        "oak", "pine", "spruce", "apple", "pear", "cherry"
    } else "oak"
    image = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    painter = ImageDraw.Draw(image)

    def xy(point: tuple[float, float]) -> tuple[int, int]:
        return int(round(point[0] * scale)), int(round(point[1] * scale))

    def polygon(points, fill: str, outline: str | None = None) -> None:
        scaled = [xy(point) for point in points]
        painter.polygon(scaled, fill=fill, outline=outline)

    def line(points, color: str, thickness: float, joint: str = "curve") -> None:
        scaled = [xy(point) for point in points]
        stroke = max(1, int(round(thickness * scale)))
        painter.line(scaled, fill=color, width=stroke, joint=joint)
        radius = stroke / 2
        for px, py in (scaled[0], scaled[-1]):
            painter.ellipse((px-radius, py-radius, px+radius, py+radius), fill=color)

    def ellipse(cx: float, cy: float, rx: float, ry: float, fill: str,
                outline: str | None = None, stroke: float = 1) -> None:
        bounds = (
            int(round((cx-rx)*scale)), int(round((cy-ry)*scale)),
            int(round((cx+rx)*scale)), int(round((cy+ry)*scale)),
        )
        painter.ellipse(
            bounds, fill=fill, outline=outline,
            width=max(1, int(round(stroke*scale))) if outline else 1,
        )

    def leaf(start, end, leaf_width: float, color: str,
             vein: str = "#C2D8B8") -> None:
        dx, dy = end[0]-start[0], end[1]-start[1]
        length = max(1.0, math.hypot(dx, dy))
        perpendicular = (-dy/length*leaf_width/2, dx/length*leaf_width/2)
        middle = ((start[0]+end[0])/2, (start[1]+end[1])/2)
        polygon([
            start,
            (middle[0]+perpendicular[0], middle[1]+perpendicular[1]),
            end,
            (middle[0]-perpendicular[0], middle[1]-perpendicular[1]),
        ], color)
        line([start, end], vein, max(0.55, leaf_width*0.045))

    def canopy(cx: float, cy: float, rx: float, ry: float,
               color: str, highlight: str = "#A4C49A") -> None:
        ellipse(cx, cy, rx, ry, color)
        ellipse(cx-rx*0.23, cy-ry*0.28, rx*0.55, ry*0.48, highlight)
        ellipse(cx+rx*0.43, cy+ry*0.18, rx*0.35, ry*0.28, color)

    cx = width / 2
    ground = height * 0.82
    ellipse(cx, ground+2, width*0.19, 4, "#E4ECE1")
    ellipse(cx, ground+1, width*0.25, 6.5, "#C9AE86", "#B4936D", 0.9)
    line([(cx-width*0.20, ground), (cx+width*0.20, ground)], "#B18E65", 1.3)
    line([(cx-width*0.16, ground-2), (cx-width*0.11, ground-4)], "#E4D2B1", 1.1)
    for side in (-1, 1):
        gx = cx + side*width*0.22
        line([(gx, ground), (gx+side*3, ground-7)], "#779B70", 1.4)
        line([(gx+side*1, ground-1), (gx+side*5, ground-5)], "#8DAD7E", 1.0)

    if stage == "sprout":
        stem_top = ground-height*0.38
        line([(cx, ground), (cx+0.5, stem_top)], "#648D61", 3.2)
        leaf((cx, ground-height*0.15), (cx-width*0.15, ground-height*0.31),
             height*0.11, "#6F9C70")
        leaf((cx, ground-height*0.23), (cx+width*0.15, ground-height*0.41),
             height*0.12, "#82AA78")
        ellipse(cx+0.5, stem_top, 2.7, 2.7, "#8EB47F")
    elif species in {"pine", "spruce"}:
        tree_top = ground-height*(0.70 if stage == "mature" else 0.61)
        trunk_color = "#8E694B"
        trunk_width = 5 if stage == "mature" else 3.5
        polygon([
            (cx-trunk_width/2, ground), (cx-1.2, tree_top+8),
            (cx+1.2, tree_top+8), (cx+trunk_width/2, ground)
        ], trunk_color)
        tiers = 7 if stage == "mature" else 5
        base_span = width*(0.34 if species == "pine" else 0.29)
        for index in range(tiers):
            fraction = index/(tiers-1)
            y = tree_top + height*(0.13 + fraction*0.46)
            span = base_span*(0.23 + fraction*0.78)
            if species == "spruce":
                span *= 0.86
            branch_color = ["#527B57", "#628B60", "#72976A"][index % 3]
            polygon([
                (cx, y-height*0.16),
                (cx-span*0.27, y-height*0.015),
                (cx-span, y+height*0.035),
                (cx-span*0.78, y+height*0.055),
                (cx, y+height*0.018),
                (cx+span*0.78, y+height*0.055),
                (cx+span, y+height*0.035),
                (cx+span*0.27, y-height*0.015),
            ], branch_color)
            line([(cx-span*0.78, y+height*0.048),
                  (cx-span*0.46, y+height*0.005),
                  (cx, y+height*0.02),
                  (cx+span*0.46, y+height*0.005),
                  (cx+span*0.78, y+height*0.048)],
                 "#A4BE8E", 0.85)
            for needle in range(4):
                nx = cx-span*(0.58 + needle*0.11)
                line([(nx, y+height*0.025), (nx-2, y+height*0.005)],
                     "#A8C18E", 0.65)
                line([(2*cx-nx, y+height*0.025), (2*cx-nx+2, y+height*0.005)],
                     "#A8C18E", 0.65)
        if species == "pine":
            for side in (-1, 1):
                for level in range(3):
                    y = tree_top+height*(0.27+level*0.12)
                    x = cx+side*width*(0.11+level*0.045)
                    ellipse(x, y, 1.2, 1.2, "#AFC58E")
    else:
        tree_top = ground-height*(0.60 if stage == "mature" else 0.51)
        trunk_width = 12 if stage == "mature" else 8
        polygon([
            (cx-trunk_width*0.55, ground), (cx-trunk_width*0.34, tree_top+height*0.20),
            (cx-1, tree_top), (cx+2, tree_top+2),
            (cx+trunk_width*0.58, ground)
        ], "#8E694B")
        line([(cx, tree_top+height*0.42), (cx-width*0.25, tree_top+height*0.16)],
             "#8E694B", 5 if stage == "mature" else 3.7)
        line([(cx+1, tree_top+height*0.34), (cx+width*0.25, tree_top+height*0.13)],
             "#8E694B", 5 if stage == "mature" else 3.7)
        line([(cx, tree_top+height*0.52), (cx-width*0.29, tree_top+height*0.37)],
             "#98714F", 3.0)
        line([(cx+2, tree_top+height*0.48), (cx+width*0.29, tree_top+height*0.34)],
             "#98714F", 3.0)

        if species == "oak":
            canopy(cx, tree_top+height*0.03, width*0.18, height*0.17, "#648B62")
            canopy(cx-width*0.20, tree_top+height*0.19, width*0.17, height*0.17, "#71986B")
            canopy(cx+width*0.20, tree_top+height*0.17, width*0.17, height*0.17, "#71966B")
            canopy(cx-width*0.29, tree_top+height*0.36, width*0.14, height*0.13, "#82A879")
            canopy(cx+width*0.29, tree_top+height*0.34, width*0.14, height*0.13, "#7FA576")
            canopy(cx-width*0.08, tree_top+height*0.32, width*0.19, height*0.16, "#78A071")
            canopy(cx+width*0.09, tree_top+height*0.31, width*0.19, height*0.16, "#6C9367")
        else:
            crown_color = {
                "apple": "#6F9866", "pear": "#729B68", "cherry": "#668B61"
            }[species]
            canopy(cx, tree_top+height*0.11, width*0.20, height*0.19, crown_color, "#A6C18D")
            canopy(cx-width*0.20, tree_top+height*0.24, width*0.17, height*0.16, "#7AA16F")
            canopy(cx+width*0.20, tree_top+height*0.23, width*0.17, height*0.16, "#779D6C")
            canopy(cx-width*0.07, tree_top+height*0.37, width*0.18, height*0.13, "#719768")
            canopy(cx+width*0.12, tree_top+height*0.36, width*0.17, height*0.13, "#6B9163")
            fruit_color = {
                "apple": "#CF6655", "pear": "#D5B95C", "cherry": "#9F4250"
            }[species]
            fruit_spots = [
                (-0.23, .23), (-.12, .12), (.05, .19), (.22, .25),
                (-.29, .37), (-.04, .34), (.17, .39), (.29, .36),
                (-.13, .49), (.09, .49),
            ]
            for fx, fy in fruit_spots:
                if species == "pear":
                    ellipse(cx+width*fx, tree_top+height*fy, 2.1, 3.0, fruit_color)
                else:
                    ellipse(cx+width*fx, tree_top+height*fy, 2.5, 2.7, fruit_color)
                line([(cx+width*fx, tree_top+height*fy-2.4),
                      (cx+width*fx+0.6, tree_top+height*fy-4)],
                     "#6F7950", 0.7)
                ellipse(cx+width*fx-0.7, tree_top+height*fy-0.7, 0.65, 0.8, "#F0D8B9")
            if species == "cherry":
                for fx, fy in [(-.19,.30),(.13,.26),(.27,.40)]:
                    line([(cx+width*fx, tree_top+height*fy-2),
                          (cx+width*fx+3, tree_top+height*fy+3)],
                         "#6D8158", 0.8)
                    ellipse(cx+width*fx+3, tree_top+height*fy+4, 2, 2.3, "#8C3547")

    if golden:
        tint = Image.new("RGBA", image.size, (213, 169, 73, 0))
        tint.putalpha(image.getchannel("A"))
        image = Image.blend(image, tint, 0.58)
    return image.resize((width, height), Image.Resampling.LANCZOS)
