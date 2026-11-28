import { num } from "@/lib/format";
import type { GridFile } from "@/lib/types";

export function Pitch({ grid }: { grid: GridFile }) {
  const max = Math.max(...grid.cells.map((cell) => cell.xt), 0.000001);
  const cellWidth = 36;
  const cellHeight = 28;
  const width = grid.grid_x * cellWidth;
  const height = grid.grid_y * cellHeight;

  return (
    <figure className="figure">
      <svg className="chart pitch" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Expected threat by pitch cell, attack to the right">
        {grid.cells.map((cell) => {
          const shade = Math.round(Math.sqrt(Math.max(cell.xt, 0) / max) * 100);
          return (
            <rect
              key={`${cell.x}-${cell.y}`}
              x={cell.x * cellWidth}
              y={(grid.grid_y - 1 - cell.y) * cellHeight}
              width={cellWidth}
              height={cellHeight}
              fill={`color-mix(in srgb, var(--rule) ${shade}%, transparent)`}
              stroke="var(--bg)"
            >
              <title>{`${num(cell.xt, 3)} from ${cell.actions} actions`}</title>
            </rect>
          );
        })}
      </svg>
      <figcaption>
        Attack moves left to right. Darker cells are more valuable. The scale is the square root of
        the cell value, so the middle of the pitch stays visible.
        {grid.surface ? (
          <>
            {" "}
            Weighted by the actions in each cell, the thirds are {num(grid.surface.defensive, 3)},{" "}
            {num(grid.surface.middle, 3)}, and {num(grid.surface.final, 3)}. In front of the box the
            centre is {num(grid.surface.centre, 3)} and the wings are {num(grid.surface.wings, 3)}.{" "}
            {grid.surface.cells_over_ten_percent} of {grid.surface.cells_compared} cells with enough
            actions differ from a half-season grid by more than 10%.
          </>
        ) : null}
      </figcaption>
    </figure>
  );
}
