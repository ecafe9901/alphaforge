import Plot from "react-plotly.js";

interface EquityCurveProps {
  returns: Array<{ date: string; value: number }>;
}

export default function EquityCurve({ returns }: EquityCurveProps) {
  if (!returns || returns.length === 0) {
    return (
      <div style={{ textAlign: "center", padding: 48, color: "#999" }}>
        运行回测后将在此显示净值曲线
      </div>
    );
  }

  // Compute cumulative equity curve from returns
  let cum = 1;
  const dates: string[] = [];
  const equity: number[] = [];
  for (const r of returns) {
    cum *= 1 + r.value;
    dates.push(r.date);
    equity.push(cum);
  }

  return (
    <Plot
      data={[
        {
          x: dates,
          y: equity,
          type: "scatter",
          mode: "lines",
          name: "净值",
          line: { color: "#1677ff", width: 2 },
          fill: "tozeroy",
          fillcolor: "rgba(22, 119, 255, 0.08)",
        },
      ]}
      layout={{
        title: { text: "净值曲线" },
        xaxis: { title: { text: "日期" }, showgrid: true },
        yaxis: { title: { text: "净值" }, tickformat: ".2f" },
        margin: { t: 40, r: 20, b: 40, l: 60 },
        hovermode: "x unified",
        autosize: true,
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
      }}
      config={{ responsive: true, displayModeBar: false }}
      style={{ width: "100%", height: 400 }}
      useResizeHandler
    />
  );
}
