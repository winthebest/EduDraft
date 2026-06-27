// Biểu đồ cột tối giản bằng SVG (không thêm dependency). data: [{date, value}].
export default function BarChart({ data = [], color = "#2563eb", height = 76, fmt = (v) => v }) {
  const max = Math.max(1, ...data.map((d) => Number(d.value) || 0));
  const n = data.length || 1;
  const bw = 100 / n;

  if (data.length === 0) {
    return <p className="muted small">Chưa có dữ liệu trong khoảng này.</p>;
  }

  return (
    <svg
      className="bar-chart"
      viewBox={`0 0 100 ${height}`}
      preserveAspectRatio="none"
      width="100%"
      height={height}
      role="img"
    >
      {data.map((d, i) => {
        const v = Number(d.value) || 0;
        const h = max > 0 ? (v / max) * (height - 4) : 0;
        return (
          <rect
            key={d.date || i}
            x={i * bw + 0.6}
            y={height - h}
            width={Math.max(0.5, bw - 1.2)}
            height={h}
            fill={color}
          >
            <title>{`${d.date}: ${fmt(v)}`}</title>
          </rect>
        );
      })}
    </svg>
  );
}
