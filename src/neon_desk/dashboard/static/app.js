const app = document.getElementById("app");
let lastPayload = "";
let logScroll = 0;

function h(tag, props, kids) {
  const node = document.createElement(tag);
  Object.entries(props || {}).forEach(([key, value]) => {
    if (value == null) return;
    if (key === "class") node.className = value;
    else node.setAttribute(key, String(value));
  });
  (kids || []).forEach((kid) => node.append(kid));
  return node;
}

function text(tag, value, props) {
  return h(tag, props, [value == null ? "" : String(value)]);
}

function finite(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function num(value, digits) {
  const number = finite(value);
  return number == null ? "—" : number.toFixed(digits);
}

function signedPct(value) {
  const number = finite(value);
  if (number == null) return "—";
  const pct = number * 100;
  return (pct > 0 ? "+" : "") + pct.toFixed(2) + "%";
}

function plainPct(value, digits) {
  const number = finite(value);
  const places = digits == null ? 1 : digits;
  return number == null ? "—" : (number * 100).toFixed(places) + "%";
}

function spark(values) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 140 36");
  svg.setAttribute("class", "spark");
  svg.setAttribute("aria-hidden", "true");
  if (!values || values.length < 2) return svg;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const d = values.map((value, index) => {
    const x = (index / (values.length - 1)) * 136 + 2;
    const y = 34 - ((value - min) / span) * 30;
    return (index === 0 ? "M" : "L") + x.toFixed(1) + " " + y.toFixed(1);
  }).join(" ");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", d);
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", "currentColor");
  path.setAttribute("stroke-width", "1.5");
  svg.append(path);
  return svg;
}

function originName(origin) {
  if (origin === "evolver") return "进化";
  if (origin === "model") return "模型";
  return "网格";
}

function header(data) {
  const meta = data.empty
    ? [text("span", "尚未运行", { class: "pill" })]
    : [
        text("span", data.label || "研究", { class: "pill demo" }),
        text("span", "种子 " + (data.seed ?? "—"), { class: "pill" }),
        text("span", "N=" + (data.n_trials ?? 0), { class: "pill" }),
        text("span", data.model && data.model.enabled ? "模型 " + data.model.name : "内置网格", { class: "pill" }),
      ];
  const button = h("button", { type: "button" }, ["刷新"]);
  button.addEventListener("click", () => tick(true));
  return h("header", { class: "top" }, [
    h("div", { class: "brand" }, [
      text("div", "ND", { class: "mark" }),
      h("div", {}, [
        text("h1", "Neon Strategy Desk"),
        text("p", "七个研究智能体 · 带回测成本 · 七道关卡都过才交给人", { class: "sub" }),
      ]),
    ]),
    h("div", { class: "actions" }, [...meta, button]),
  ]);
}

function markets(data) {
  const cards = (data.universe || []).map((market) => {
    const change = finite(market.change) || 0;
    const tone = change > 0 ? "up" : change < 0 ? "down" : "flat";
    return h("article", { class: "card" }, [
      h("div", { class: "stage-head" }, [
        text("span", market.symbol, { class: "symbol" }),
        text("span", market.source_label || "研究", { class: "pill" }),
      ]),
      text("div", market.title || "", { class: "note" }),
      text("div", num(market.last, 2), { class: "price" }),
      text("div", "最近一根 " + signedPct(market.change), { class: tone }),
      spark(market.spark || []),
      text("p", market.note || "", { class: "note" }),
    ]);
  });
  return h("section", { class: "markets" }, cards);
}

function agents(data) {
  const cards = (data.agents || []).map((agent) =>
    h("article", { class: "card agent" }, [
      text("strong", agent.name || ""),
      text("div", agent.english || agent.id || "", { class: "english" }),
      text("p", agent.blurb || "", { class: "blurb" }),
      text("div", "提出 " + (agent.proposed ?? 0) + " · 通过 " + (agent.passed ?? 0), { class: "counts" }),
      text("div", agent.status === "completed" ? "本轮已完成" : "等待运行", { class: "note" }),
    ])
  );
  return h("section", { class: "agents" }, cards);
}

function funnel(data) {
  const start = data.n_trials || 0;
  const rows = (data.funnel || []).map((stage) => {
    const width = start === 0 ? 0 : Math.max(0, Math.min(100, (stage.remaining / start) * 100));
    const bar = h("div", { class: "bar" }, [h("span", { style: "width:" + width.toFixed(1) + "%" })]);
    return h("div", { class: "stage" }, [
      h("div", { class: "stage-head" }, [
        text("span", stage.name || ""),
        text("span", String(stage.remaining ?? 0), { class: "mono" }),
      ]),
      bar,
      text("p", stage.rule || "", { class: "rule" }),
    ]);
  });
  return h("section", { class: "panel" }, [
    text("h2", "稳健性关卡"),
    text("p", start ? "从 " + start + " 组试验往下筛。数字是这一关之后还剩下的组数。" : "还没有试验。", { class: "note" }),
    ...rows,
  ]);
}

function log(data) {
  const trials = data.trials || [];
  const body = h("tbody");
  trials.forEach((trial, index) => {
    const verdict = trial.passed ? "通过" : "未过";
    body.append(
      h("tr", {}, [
        text("td", String(index + 1), { class: "num" }),
        text("td", trial.agent_name || ""),
        h("td", {}, [text("div", trial.name || ""), text("div", trial.params_text || "", { class: "note" })]),
        text("td", trial.symbol || "", { class: "mono" }),
        text("td", verdict, { class: trial.passed ? "pass" : "fail" }),
        text("td", trial.passed ? "七关都过" : (trial.failed_gate_name || "—")),
      ])
    );
  });
  const wrap = h("div", { class: "log-scroll" }, [
    trials.length
      ? h("table", {}, [
          h("thead", {}, [h("tr", {}, ["#", "智能体", "策略", "标的", "结果", "挡在"].map((name) => text("th", name)))]),
          body,
        ])
      : text("p", data.empty ? "运行演示周期后，这里会出现每一组参数的过关记录。" : "这一轮没有试验记录。", { class: "empty-copy" }),
  ]);
  return h("section", { class: "panel" }, [
    text("h2", "研究流水"),
    text("p", "没过关的行只是研究记录，不是建议。", { class: "note" }),
    wrap,
  ]);
}

function survivorTable(rows, caption) {
  const head = ["策略", "智能体", "标的", "样本内夏普", "样本外夏普", "最大回撤", "开仓", "两倍成本夏普", "紧缩夏普", "窗口为正"].map((name, index) =>
    text("th", name, { class: index >= 3 ? "num" : "" })
  );
  const body = h("tbody");
  rows.forEach((row) => {
    body.append(
      h("tr", {}, [
        h("td", {}, [text("div", row.name || ""), spark(row.equity_spark || [])]),
        text("td", row.agent_name || ""),
        text("td", row.symbol || "", { class: "mono" }),
        text("td", num(row.is_sharpe, 2), { class: "num" }),
        text("td", num(row.oos_sharpe, 2), { class: "num" }),
        text("td", plainPct(row.max_drawdown), { class: "num" }),
        text("td", String(row.trades ?? "—"), { class: "num" }),
        text("td", num(row.cost_stress_sharpe, 2), { class: "num" }),
        text("td", plainPct(row.deflated_sharpe, 2), { class: "num" }),
        text("td", plainPct(row.walk_forward), { class: "num" }),
      ])
    );
  });
  return h("div", { class: "log-scroll" }, [
    text("p", caption, { class: "note" }),
    h("table", {}, [h("thead", {}, [h("tr", {}, head)]), body]),
  ]);
}

function survivors(data) {
  const rows = data.survivors || [];
  const children = [text("h2", "交给人工")];
  if (data.empty) {
    children.push(text("p", "还没有运行。在仓库目录执行下面的命令，然后回到这个页面。", { class: "empty-copy" }));
    children.push(text("p", data.how_to || "python -m neon_desk run --demo", { class: "mono" }));
  } else if (!rows.length) {
    children.push(text("p", "这一轮没有策略通过全部七道关卡。这是过滤器的正常结果，不是故障。", { class: "empty-copy" }));
    if (data.near_miss) {
      children.push(text("p", "下面这一条最接近，但仍然不会交给人工。", { class: "note" }));
      children.push(survivorTable([data.near_miss], "未通过 · 仅供核对"));
      children.push(text("p", data.near_miss.handoff || "", { class: "handoff" }));
    }
  } else {
    children.push(text("p", "只有七关都过的策略会出现在这里。指标来自这一次回测。", { class: "note" }));
    children.push(survivorTable(rows, (data.label || "研究") + "回测指标，不是收益承诺"));
    children.push(text("p", rows[0].handoff || "", { class: "handoff" }));
  }
  return h("section", { class: "panel survivors" }, children);
}

function footer(data) {
  const when = data.created_at ? "生成时间 " + data.created_at + " UTC · " : "";
  const elapsed = data.elapsed_sec != null ? "用时 " + data.elapsed_sec + " 秒 · " : "";
  return text("p", when + elapsed + "Neon Strategy Desk · 本地研究工具 · 不下单 · 不承诺收益", { class: "foot" });
}

function render(data) {
  const previous = document.querySelector(".log-scroll");
  logScroll = previous ? previous.scrollTop : 0;
  app.replaceChildren();
  if (!data || data.schema !== 1) {
    app.append(header(data || {}), text("p", "结果格式不是这个版本能读的。请重新运行研究周期。", { class: "banner" }));
    return;
  }
  const blocks = [header(data), text("p", data.banner || data.disclaimer || "", { class: "banner" }), text("p", data.method_note || "", { class: "method" })];
  if ((data.universe || []).length) blocks.push(markets(data));
  blocks.push(agents(data), h("section", { class: "split" }, [funnel(data), log(data)]), survivors(data), footer(data));
  blocks.forEach((node) => app.append(node));
  const scroller = document.querySelector(".log-scroll");
  if (scroller) scroller.scrollTop = logScroll;
}

async function tick(force) {
  try {
    const response = await fetch("/api/snapshot", { cache: "no-store" });
    const payload = await response.text();
    if (!force && payload === lastPayload) return;
    lastPayload = payload;
    render(JSON.parse(payload));
  } catch (error) {
    app.replaceChildren(text("p", "看板暂时读不到研究结果。确认研究台还在本机运行。", { class: "banner" }));
  }
}

tick(true);
setInterval(() => tick(false), 5000);
